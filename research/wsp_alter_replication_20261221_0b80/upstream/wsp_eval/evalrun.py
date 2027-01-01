"""Paired evaluation of pi0.5 (the base policy, called v044 here) and LoRA adapters on fixed episode plans.

Plans. A plan (JSON, scripts/eval/make_plan.py) is a list of episodes, each fixed by
  suite, task_id, episode_seed  where the episode starts. LIBERO resets to initial state episode_seed % (states in the
                                init file) and seeds its fixture sampler with episode_seed. A LIBERO-PRO layout suite
                                (<suite>_wide_<group>, scripts/layouts/make_wide_states.py: 50 layouts, seed offset a
                                multiple of 50) needs the layout's own seed as the episode seed; on LIBERO's suites the
                                episode seed is the initial-state number 0-49 itself;
  noise                         the flow-noise seed: Pi05Policy draws an episode's noise from a generator seeded with
                                SeedSequence([noise, episode_seed]).
"K noise seeds" replays the same start K times with independent flow noise. Nothing in a plan depends on the arm, so
every arm evaluated on a plan sees the same starts and the same noise: arms are paired episode by episode, and the
cluster (layout seed or initial-state number, as a string; always str(episode_seed)) is the unit a cluster bootstrap
resamples. Noise seeds (NOISE_GROUPS): practice 0 and 1; held-out group A 9001-9004 for every arm but the A/A one,
group B 9101-9104 for the A/A arm S_aa (the adapter of arm S evaluated once more under other noise: how far two runs
of one adapter differ), group C 9201-9202 for the check of fresh (a) states. Plan sizes: every held-out arm is a
top-up arm (new task 100 layouts x 9001-9003, (a) states 25-49 x 9001-9004, (b1)(b2)(c)(d) states 0-49 x 9001: 600);
the practice pool is the new task's first 100 usable practice layouts x 0, (a) states 0-24 x {0, 1} and the 18 anchors
x states 0-4 x 0 (240).

Runs. scripts/eval/eval_arm.sh evaluates one arm (v044, or a LoRA adapter dir on v044) on one plan with 3 processes
on one card: the card CUDA_VISIBLE_DEVICES names, and MUJOCO_EGL_DEVICE_ID should point at the same physical card:
  prepare   checks the plan and the arm's identity (sha256 of the adapter and of the base checkpoint), refuses to mix two
            adapters or two code versions in one output dir, registers the plan there and counts what is left;
  run       one process: every n-th episode of the plan (sorted by task and start), minus those already finished,
            through the episode loop of wsp_eval/screen.py;
  finalize  merges the processes' records into episodes.jsonl (record format: CONTRACT), checks every record against
            the plan it ran under and writes summary.json (completeness per plan, success per tier, code consistency,
            throughput).
Output dir <out_root>/<arm>/<split>/, out_root = $WSP_DATA_ROOT/outputs/eval by default:
  arm.json                             identity: adapter dir and sha256 of its files, base checkpoint and its sha256
  plans/<name>.<sha12>.json            every plan run here
  parts/<run_id>.shard<i>of<n>.jsonl   raw records, one append-only file per process (resuming reads these)
  runs/<run_id>/shard<i>of<n>.json     per process: code sha256s, library versions, GPU, timings, peak memory
  logs/<run_id>.shard<i>of<n>.log      per process: stdout and stderr (eval_arm.sh)
  episodes.jsonl, summary.json         written by finalize (episodes.jsonl: every record as run, all plans together)
  exports/<plan>.<sha12>.jsonl         `python -m wsp_eval.evalrun export`: one plan's records, labelled as that plan
                                       says: the file to give the statistics (wsp_eval.stats.load_records)
A finished episode is never run twice in an output dir: a later plan that contains it (top-up over standard, or a plan
of another new task sharing a retention task) reuses it, and load_episodes / export label it as the later plan does.
No output is written below a path listed in $WSP_REFUSED_PATHS (refuse_listed; empty by default).

Every record carries instrument fingerprints: obs0_sha256 (the first observation the policy saw), first_chunk_sha256
and first_chunk_b64 (the first action chunk, float32), actions_sha256 (every chunk of the episode, in order); the card
it ran on (gpu) and queue_wait_s (how long its job waited in a job queue, from the optional $WSP_QUEUE_WAIT_S; None
without it); and strict_state, the simulator state at the first success and at the end (wsp_eval.strict: the strict
success predicate re-checks a success from it).
compare() reads them for the determinism gate (outcomes identical, first chunk bitwise equal).
make_policy() turns cuDNN autotuning off (Pi05Policy turns it on), so no convolution picks another algorithm in
another process, and eval_arm.sh sets CUBLAS_WORKSPACE_CONFIG. EGL rendering itself is not always bit-reproducible
(wsp_policy/envs/libero.py); obs0_sha256 shows when a difference started in the rendering.
"""

from __future__ import annotations

import argparse
import base64
import datetime
import hashlib
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]  # the checkout: <root>/wsp_eval/evalrun.py
PLAN_VERSION = 1
SPLITS = ("practice", "heldout")
TIERS = ("new", "a", "b1", "b2", "c", "d", "anchor")
# Hidden tiers (b, c, d) never appear in a practice plan (editor-visible); anchors are guard data, not held out.
SPLIT_TIERS = {"practice": ("new", "a", "anchor"), "heldout": ("new", "a", "b1", "b2", "c", "d")}
N_INIT_STATES = 50
# Policy (flow-noise) seeds: practice {0, 1}; held-out group A for every arm but the A/A arm, B for the A/A arm (S_aa:
# the adapter of arm S once more under other noise), C for the check of fresh (a) states. A plan takes its first k
# seeds of a group, so the k = 1 (or 2) plans are subsets of the k = 3 (or 4) ones.
NOISE_GROUPS = {"A": (9001, 9002, 9003, 9004), "B": (9101, 9102, 9103, 9104), "C": (9201, 9202)}
NOISE_BASE = {"practice": 0, "heldout": NOISE_GROUPS["A"][0]}
# Held-out arms are all top-up (new x 3, (a) x 4, others x 1); the practice pool is new x 1, (a) x 2 (noise seeds 0 and
# 1), anchors x 1 on states 0-4. "standard" (new x 1, (a) x 2) is kept as a named subset.
HELDOUT_K = {"standard": {"k_new": 1, "k_a": 2, "k_ret": 1}, "topup": {"k_new": 3, "k_a": 4, "k_ret": 1}}
PRACTICE_K = {"k_new": 1, "k_a": 2, "k_anchor": 1}
# Fixed subsets of the practice pool: P60, the rollouts of the agent harness's operator panel = the first 30 layouts,
# (a) states 0-11 and every anchor's state 0, all noise 0; P100, the determinism check's = P60 + layouts 31-70.
PRACTICE_SUBSETS = {"P60": {"take": {"new": 30, "a": 12, "anchor": 1}, "noises": [0]},
                    "P100": {"take": {"new": 70, "a": 12, "anchor": 1}, "noises": [0]}}
PRACTICE_A_STATES = range(0, 25)  # (a) practice initial states 0-24
PRACTICE_ANCHOR_STATES = range(0, 5)  # the anchors' initial states 0-4
HELDOUT_A_STATES = range(25, 50)  # (a) held out 25-49
# Held-out layouts 1500-1649, spares 1650-1799, and the extension group the layouts module adds to a range that yields
# too few usable layouts (scripts/layouts/wsp_layouts.py SPLITS: H 1800-1849, H2 1850-1899). Never practice material.
HELDOUT_LAYOUT_SEEDS = range(1500, 1900)
# One evaluation process in nvidia-smi, measured on a 40 GB GPU: v044 + LIBERO env 12,048 MiB at peak (11,506 compute +
# EGL); torch's own peak 10.2 GiB with a LoRA adapter.
PER_PROC_MIB = 12300
FRAME_NEVER = 10**9  # screen.episode keeps a frame every frame_every steps: here only the first one
# Offscreen rendering of a plan. offsamples None keeps the model's own multisampling (MuJoCo's 4x MSAA), as lerobot-eval
# renders. Measured on a 40 GB GPU: with MSAA the simulator state of a start is bitwise reproducible but its EGL render
# is not (+-1 in 2-15 of 65,536 pixels, in about half of the scenes, even re-rendering in one process), and closed-loop
# rollouts then diverge; offsamples 0 renders bit-reproducibly, but changes about 13% of the pixels (object edges)
# against the MSAA render, another input distribution for the policy.
RENDER_DEFAULT = {"offsamples": None}

# Retention tiers and anchor (replay-pool) tasks per new task. libero_spatial_swap:0 (LIBERO-PRO libero_spatial_swap,
# task 0) is the paper's first new task, libero_goal_swap:1 (libero_goal_swap, task 1) the second.
RETENTION = {
    "libero_spatial_swap:0": {"a": "libero_spatial:0", "b1": "libero_spatial:2", "b2": "libero_spatial:3",
                              "c": "libero_goal:8", "d": "libero_goal:7"},
    "libero_goal_swap:1": {"a": "libero_goal:1", "b1": "libero_goal:8", "b2": "libero_goal:4",
                           "c": "libero_spatial:0", "d": "libero_10:5"},
}
ANCHORS = {
    "libero_spatial_swap:0": [f"libero_object:{i}" for i in range(10)] + [f"libero_10:{i}" for i in range(10) if i not in (2, 8)],
    "libero_goal_swap:1": [f"libero_object:{i}" for i in range(10)],
}
# The practice layout groups (seeds 1150-1349), distributed as release artifacts (read-only:
# wsp_policy.envs.libero.SHARED_PRO_FARM); the held-out layouts are built by scripts/layouts/make_heldout_layouts.sh.
PRACTICE_GROUPS = {
    "libero_spatial_swap:0": [f"libero_spatial_swap_wide_{g}" for g in ("dev", "test0", "test1", "test2")],
    "libero_goal_swap:1": [f"libero_goal_swap_wide_{g}" for g in ("dev", "test0", "test1", "test2")],
}

# Held-out plans name the hidden (b)(c)(d) tasks and the held-out layouts, held-out records hold their outcomes. They
# are kept unreadable for the sandboxed editor user of the agent harness (another, unprivileged user) at the file level
# too: the default evaluation root and every held-out arm dir 0o750, held-out plan, export and report files 0o640; the
# account that runs the evaluation reads them as before.
PRIVATE_DIR, PRIVATE_FILE = 0o750, 0o640
PLAN_KEYS = ("episode_id", "task_key", "suite", "task_id", "tier", "cluster", "noise", "episode_seed", "split")
CONTRACT = {"arm": str, "task_key": str, "tier": str, "cluster": str, "noise": int, "episode_seed": int, "success": int,
            "steps": int, "split": str}
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+=-]*$")
# Files of the evaluation path whose sha256 every run records; a resume refuses a change (--allow-code-change).
CODE_FILES = (
    "wsp_eval/__init__.py",
    "wsp_eval/evalrun.py",
    "wsp_eval/strict.py",
    "scripts/eval/eval_arm.sh",
    "wsp_eval/screen.py",
    "wsp_policy/policies/pi05.py",
    "wsp_policy/envs/libero.py",
    "wsp_policy/programs/primitives.py",
    "wsp_policy/core/registry.py",
    "wsp_policy/core/types.py",
    "wsp_policy/paths.py",
)
# Files of an adapter or base dir that Pi05Policy reads besides the weights: a change there is a change of arm.
USED_FILE = re.compile(r"^(adapter_config\.json|config\.json|policy_(pre|post)processor.*)$")


# ---- small helpers ---------------------------------------------------------------------------------------------------


def now_iso() -> str:
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str | os.PathLike[str], block: int = 1 << 24) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(block):
            h.update(chunk)
    return h.hexdigest()


def canonical(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def read_json(path: str | os.PathLike[str]) -> Any:
    return json.loads(Path(path).read_text())


def write_json(path: str | os.PathLike[str], obj: Any) -> None:
    """Atomically: a reader never sees half a file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{secrets.token_hex(3)}.tmp")
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def parse_task_key(key: str) -> tuple[str, int]:
    """'libero_spatial_swap:0' -> ('libero_spatial_swap', 0)."""
    suite, sep, tid = str(key).rpartition(":")
    if not sep or not suite or not tid.isdigit():
        raise ValueError(f"task key {key!r} is not 'suite:task_id'")
    return suite, int(tid)


def parse_ints(spec: str) -> list[int]:
    """'0-24' or '1150,1152-1155' -> the integers, in the given order (a repeated one is an error)."""
    out: list[int] = []
    for part in str(spec).split(","):
        part = part.strip()
        if not part:
            continue
        lo, dash, hi = part.partition("-")
        if dash:
            a, b = int(lo), int(hi)
            if b < a:
                raise ValueError(f"range {part!r} runs backwards")
            out += range(a, b + 1)
        else:
            out.append(int(lo))
    if len(set(out)) != len(out):
        raise ValueError(f"{spec!r} lists a number twice")
    return out


def check_name(name: str, what: str = "name") -> str:
    if not isinstance(name, str) or not NAME_RE.match(name):
        raise ValueError(f"{what} {name!r}: use letters, digits and . _ + = - (no slash), starting with a letter or digit")
    return name


def is_layout_suite(suite: str) -> bool:
    """A suite of make_wide_states.py (<suite>_wide or <suite>_wide_<group>): seeds are layout ids, not states 0-49."""
    return "_wide" in suite


def _is_int(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def default_base() -> Path:
    from wsp_policy import paths

    return paths.BASE_POLICY


def default_out_root() -> Path:
    from wsp_policy import paths

    return paths.OUTPUTS / "eval"


def plans_dir() -> Path:
    return default_out_root() / "plans"


def private(path: str | os.PathLike[str], mode: int) -> None:
    """chmod to mode (PRIVATE_DIR or PRIVATE_FILE) unless it already has it."""
    path = Path(path)
    if path.exists() and path.stat().st_mode & 0o777 != mode:
        os.chmod(path, mode)


def private_root(out_root: str | os.PathLike[str]) -> None:
    """The default evaluation root (plans, arms, logs, reports below it) closed to other users (PRIVATE_DIR)."""
    if os.path.realpath(out_root) == os.path.realpath(default_out_root()):
        Path(out_root).mkdir(parents=True, exist_ok=True)
        private(out_root, PRIVATE_DIR)


def refuse_listed(path: str | os.PathLike[str]) -> None:
    """Outputs never go to a path that (as given or resolved) contains a fragment listed in $WSP_REFUSED_PATHS
    (os.pathsep-separated; empty by default: nothing is refused), e.g. a data root that must stay read-only. The same
    rule as wsp_policy.probes.fm_loss.refuse_sealed, raising ValueError."""
    parts = [x for x in os.environ.get("WSP_REFUSED_PATHS", "").split(os.pathsep) if x]
    if any(x in s for x in parts for s in (str(path), os.path.realpath(path))):
        raise ValueError(f"{path} is listed in WSP_REFUSED_PATHS: nothing is written there")


# ---- plans ------------------------------------------------------------------------------------------------------------


def episode_id(suite: str, task_id: int, episode_seed: int, noise: int) -> str:
    return f"{suite}:{int(task_id)}:{int(episode_seed)}:{int(noise)}"


def make_episode(task: str, tier: str, split: str, suite: str, task_id: int, episode_seed: int, noise: int) -> dict:
    return {
        "episode_id": episode_id(suite, task_id, episode_seed, noise),
        "task_key": task,
        "suite": suite,
        "task_id": int(task_id),
        "tier": tier,
        "cluster": str(int(episode_seed)),
        "noise": int(noise),
        "episode_seed": int(episode_seed),
        "split": split,
    }


def noise_seeds(k: int, base: int) -> list[int]:
    if k < 1:
        raise ValueError(f"need at least one noise seed, not {k}")
    return list(range(base, base + k))


def noise_group(seed: int) -> str | None:
    """The NOISE_GROUPS group a noise seed belongs to (None: practice seeds and anything else)."""
    return next((g for g, seeds in NOISE_GROUPS.items() if seed in seeds), None)


def check_noise_group(seeds: Sequence[int]) -> None:
    """A plan's noise seeds that start in a group must stay in it (group A has 4 seeds, C only 2)."""
    if len({noise_group(s) for s in seeds}) > 1:
        raise ValueError(f"noise seeds {list(seeds)} leave their group ({', '.join(f'{g} {list(s)}' for g, s in NOISE_GROUPS.items())})")


def layout_episodes(task: str, split: str, layouts: Sequence[tuple[str, int]], noises: Sequence[int]) -> list[dict]:
    """The new task on layouts [(layout suite, layout seed), ...]: the episode seed is the layout seed."""
    _, tid = parse_task_key(task)
    return [make_episode(task, "new", split, suite, tid, seed, n) for suite, seed in layouts for n in noises]


def state_episodes(task: str, tier: str, split: str, states: Iterable[int], noises: Sequence[int], suite: str | None = None) -> list[dict]:
    """A task from LIBERO's initial states: the episode seed is the state number (suite: another suite holding the
    task's starts, e.g. new original-layout states; default the task's own)."""
    own, tid = parse_task_key(task)
    return [make_episode(task, tier, split, suite or own, tid, s, n) for s in states for n in noises]


def plan_sort_key(e: dict) -> tuple:
    suite, tid = parse_task_key(e["task_key"])
    return (TIERS.index(e["tier"]), suite, tid, int(e["cluster"]), e["noise"], e["suite"], e["episode_seed"])


def episodes_sha256(episodes: Sequence[dict]) -> str:
    return sha256_bytes(canonical(list(episodes)))


def plan_counts(episodes: Iterable[dict]) -> dict:
    out: dict = {}
    for e in episodes:
        out.setdefault(e["tier"], {}).setdefault(e["task_key"], 0)
        out[e["tier"]][e["task_key"]] += 1
    return out


def check_render(render: Any) -> dict:
    if not isinstance(render, dict) or set(render) != {"offsamples"} or not (
        render["offsamples"] is None or (_is_int(render["offsamples"]) and render["offsamples"] >= 0)
    ):
        raise ValueError(f"render {render!r}: expected {{'offsamples': None or an int >= 0}}")
    return render


def practice_problems(e: dict, new_task: str | None) -> list[str]:
    """Why an episode may not be in a practice (editor-visible) plan of new_task, [] if it may:
    (a) only on initial states 0-24 of the task's own suite (not 25-49, not fresh original-layout states), no
    held-out or spare layout seed, and no retention task of the new task posing as an anchor. validate_plan applies
    it to every practice plan, however it was built, since the editor-facing gateway runs practice plans."""
    out = []
    eid = e.get("episode_id")
    if e["tier"] == "a" and (is_layout_suite(e["suite"]) or e["episode_seed"] not in PRACTICE_A_STATES):
        out.append(f"{eid}: practice (a) runs on initial states 0-24 of the task's own suite only")
    if e["tier"] == "new" and e["episode_seed"] in HELDOUT_LAYOUT_SEEDS:
        out.append(f"{eid}: layout {e['episode_seed']} is a held-out or spare seed (1500-1899)")
    if e["tier"] == "anchor" and e["task_key"] in RETENTION.get(new_task or "", {}).values():
        out.append(f"{eid}: {e['task_key']} is a retention task of {new_task}, never an anchor")
    return out


def build_plan(name: str, split: str, new_task: str, episodes: Iterable[dict], params: dict, render: dict | None = None) -> dict:
    """A plan from its episodes. render: offscreen rendering every arm run on the plan uses (RENDER_DEFAULT)."""
    eps = sorted(episodes, key=plan_sort_key)
    plan = {
        "plan_version": PLAN_VERSION,
        "name": check_name(name, "plan name"),
        "split": split,
        "new_task": new_task,
        "render": dict(check_render(render or RENDER_DEFAULT)),
        "params": params,
        "n_episodes": len(eps),
        "counts": plan_counts(eps),
        "episodes_sha256": episodes_sha256(eps),
        "episodes": eps,
    }
    validate_plan(plan)
    return plan


def validate_plan(plan: dict) -> None:
    """Raise ValueError unless the plan is well formed: every episode as make_episode builds it, tiers allowed in its
    split, each task in one tier, unique episodes in canonical order, and the stored hash and counts current."""
    name = plan.get("name")
    if plan.get("plan_version") != PLAN_VERSION:
        raise ValueError(f"plan {name}: version {plan.get('plan_version')}, not {PLAN_VERSION}")
    check_name(name, "plan name")
    split = plan.get("split")
    if split not in SPLITS:
        raise ValueError(f"plan {name}: split {split!r} is not one of {SPLITS}")
    try:
        check_render(plan.get("render"))
    except ValueError as err:
        raise ValueError(f"plan {name}: {err}") from None
    eps = plan.get("episodes")
    if not isinstance(eps, list) or not eps:
        raise ValueError(f"plan {name}: no episodes")
    problems: list[str] = []
    seen: set[str] = set()
    tier_of: dict[str, str] = {}
    for e in eps:
        if not isinstance(e, dict) or set(e) != set(PLAN_KEYS):
            problems.append(f"episode with keys {sorted(e) if isinstance(e, dict) else type(e).__name__}, not {sorted(PLAN_KEYS)}")
            continue
        eid = e["episode_id"]
        if not all(isinstance(e[k], str) for k in ("episode_id", "task_key", "suite", "tier", "cluster", "split")) or not all(
            _is_int(e[k]) for k in ("task_id", "noise", "episode_seed")
        ):
            problems.append(f"{eid}: field types")
            continue
        if e["split"] != split:
            problems.append(f"{eid}: split {e['split']} in a {split} plan")
        if e["tier"] not in SPLIT_TIERS[split]:
            problems.append(f"{eid}: tier {e['tier']!r} is not allowed in a {split} plan")
        try:
            tsuite, tid = parse_task_key(e["task_key"])
        except ValueError as err:
            problems.append(f"{eid}: {err}")
            continue
        if e["task_id"] != tid or not (e["suite"] == tsuite or e["suite"].startswith(tsuite + "_wide")):
            problems.append(f"{eid}: runs {e['suite']}:{e['task_id']}, which is not task {e['task_key']}")
        if e["noise"] < 0 or e["episode_seed"] < 0:
            problems.append(f"{eid}: negative seed")
        if not is_layout_suite(e["suite"]) and not 0 <= e["episode_seed"] < N_INIT_STATES:
            problems.append(f"{eid}: on LIBERO's own suite {e['suite']} the episode seed must be the initial state 0-49")
        if e["cluster"] != str(e["episode_seed"]):
            problems.append(f"{eid}: cluster {e['cluster']!r} is not the episode seed")
        if eid != episode_id(e["suite"], e["task_id"], e["episode_seed"], e["noise"]):
            problems.append(f"{eid}: id does not match its fields")
        if eid in seen:
            problems.append(f"{eid}: twice")
        seen.add(eid)
        if tier_of.setdefault(e["task_key"], e["tier"]) != e["tier"]:
            problems.append(f"{e['task_key']}: in tiers {tier_of[e['task_key']]} and {e['tier']}")
        if e["tier"] == "new" and e["task_key"] != plan.get("new_task"):
            problems.append(f"{eid}: tier new but the plan's new task is {plan.get('new_task')}")
        if split == "practice":
            problems += practice_problems(e, plan.get("new_task"))
    if problems:
        raise ValueError(f"plan {name}: " + "; ".join(problems[:8]) + (f"; ... ({len(problems)} problems)" if len(problems) > 8 else ""))
    if eps != sorted(eps, key=plan_sort_key):
        raise ValueError(f"plan {name}: episodes are not in canonical order")
    if plan.get("episodes_sha256") != episodes_sha256(eps):
        raise ValueError(f"plan {name}: episodes_sha256 does not match its episodes (edited by hand?)")
    if plan.get("n_episodes") != len(eps) or plan.get("counts") != plan_counts(eps):
        raise ValueError(f"plan {name}: n_episodes / counts do not match its episodes")


def load_plan(path: str | os.PathLike[str]) -> dict:
    plan = read_json(path)
    plan.setdefault("render", dict(RENDER_DEFAULT))  # written before plans named their rendering: they used the default
    validate_plan(plan)
    return plan


def write_plan(plan: dict, path: str | os.PathLike[str] | None = None) -> Path:
    """Write a plan once. Plans are immutable: the same plan again (name, episodes and rendering) is a no-op, anything
    else under an existing file name is an error (episodes_sha256 does not cover the rendering, so it is compared
    apart)."""
    validate_plan(plan)
    path = Path(path) if path else plans_dir() / f"{plan['name']}.json"
    refuse_listed(path)
    if path.exists():
        old = read_json(path)
        old_render = old.get("render", RENDER_DEFAULT)
        if old.get("episodes_sha256") == plan["episodes_sha256"] and old.get("name") == plan["name"] and old_render == plan["render"]:
            if plan["split"] == "heldout":
                private(path, PRIVATE_FILE)
            return path
        raise FileExistsError(f"{path} holds another plan (sha256 {old.get('episodes_sha256')}, render {old_render}); "
                              "plans are never overwritten")
    out = dict(plan)
    out["created"] = now_iso()
    out["generator"] = {"evalrun_sha256": sha256_file(__file__), "argv": sys.argv}
    if os.path.realpath(path.parent) == os.path.realpath(plans_dir()):
        private_root(default_out_root())
    write_json(path, out)
    if plan["split"] == "heldout":
        private(path, PRIVATE_FILE)
    return path


def heldout_plan(
    name: str,
    new_task: str,
    layouts: Sequence[tuple[str, int]],
    *,
    k_new: int = HELDOUT_K["topup"]["k_new"],
    k_a: int = HELDOUT_K["topup"]["k_a"],
    k_ret: int = HELDOUT_K["topup"]["k_ret"],
    noise_base: int | None = None,
    a_states: Iterable[int] = HELDOUT_A_STATES,
    a_suite: str | None = None,
    ret_states: Iterable[int] = range(N_INIT_STATES),
    tiers: dict[str, str] | None = None,
    check_seeds: bool = True,
    render: dict | None = None,
) -> dict:
    """Held-out plan. Top-up arm (the default: every held-out arm): k_new=3, k_a=4, k_ret=1 -> new 300 (100 layouts
    x 3), (a) 100 (states 25-49 x 4), (b1) (b2) (c) (d) 50 each (states 0-49) = 600. Standard arm: k_new=1, k_a=2 ->
    350, a subset of the top-up plan (the first noise seeds are the same). Noise seeds noise_base, noise_base + 1,
    ...: by default group A, 9001-9004 (the A/A arm's plan takes group B, noise_base=9101). With check_seeds, refuses
    practice material: layouts outside the held-out seeds 1500-1899, (a) practice states 0-24 of the task's own suite
    (whether a_suite is left out or names that suite)."""
    base = NOISE_BASE["heldout"] if noise_base is None else noise_base
    tiers = dict(RETENTION[new_task] if tiers is None else tiers)
    used_k = ([k_new] if layouts else []) + [k_a if t == "a" else k_ret for t in tiers]
    check_noise_group(noise_seeds(max(used_k, default=1), base))
    a_states, ret_states = list(a_states), list(ret_states)
    if check_seeds:
        bad = sorted({s for _, s in layouts} - set(HELDOUT_LAYOUT_SEEDS))
        if bad:
            raise ValueError(f"held-out layouts {bad[:5]}... are outside the held-out seeds 1500-1899")
        own_a = parse_task_key(tiers["a"])[0] if "a" in tiers else None
        if a_suite in (None, own_a) and set(a_states) & set(PRACTICE_A_STATES):
            raise ValueError(f"held-out (a) states {sorted(set(a_states) & set(PRACTICE_A_STATES))} are practice states")
    eps = layout_episodes(new_task, "heldout", layouts, noise_seeds(k_new, base))
    for tier, task in tiers.items():
        if tier == "a":
            eps += state_episodes(task, "a", "heldout", a_states, noise_seeds(k_a, base), suite=a_suite)
        else:
            eps += state_episodes(task, tier, "heldout", ret_states, noise_seeds(k_ret, base))
    params = {
        "kind": "heldout",
        "layouts": [[s, int(x)] for s, x in layouts],
        "k_new": k_new,
        "k_a": k_a,
        "k_ret": k_ret,
        "noise_base": base,
        "a_states": a_states,
        "a_suite": a_suite,
        "ret_states": ret_states,
        "tiers": tiers,
        "check_seeds": check_seeds,
    }
    return build_plan(name, "heldout", new_task, eps, params, render)


def practice_plan(
    name: str,
    new_task: str,
    layouts: Sequence[tuple[str, int]],
    *,
    k_new: int = PRACTICE_K["k_new"],
    k_a: int = PRACTICE_K["k_a"],
    k_anchor: int = PRACTICE_K["k_anchor"],
    k: int | None = None,
    noise_base: int | None = None,
    a_states: Iterable[int] = PRACTICE_A_STATES,
    anchor_tasks: Sequence[str] | None = None,
    anchor_states: Iterable[int] = PRACTICE_ANCHOR_STATES,
    render: dict | None = None,
) -> dict:
    """Practice pool (editor-visible): the new task on practice layouts, (a) on states 0-24 and the anchor tasks (the
    new task's replay pool) on states 0-4, with noise seeds noise_base, noise_base + 1, ... (default 0, 1): k_new for
    the new task, k_a for (a), k_anchor for the anchors (k sets all three). The defaults are the paper's pool: 100
    layouts x {0}, (a) 25 x {0, 1}, 18 anchors x 5 x {0} = 240 with the first 100 usable layouts. Refuses held-out
    material: (a) states 25-49, layout seeds 1500-1899, the hidden (b) (c) (d) tasks as anchors (and, through
    validate_plan's practice_problems, any retention task as an anchor)."""
    if k is not None:
        k_new = k_a = k_anchor = k
    base = NOISE_BASE["practice"] if noise_base is None else noise_base
    anchors = list(ANCHORS[new_task] if anchor_tasks is None else anchor_tasks)
    a_states, anchor_states = list(a_states), list(anchor_states)
    leak = sorted(set(a_states) & set(HELDOUT_A_STATES))
    if leak:
        raise ValueError(f"practice (a) states {leak} are held-out states")
    leak = sorted({s for _, s in layouts} & set(HELDOUT_LAYOUT_SEEDS))
    if leak:
        raise ValueError(f"practice layouts {leak[:5]}... are held-out or spare seeds (1500-1899)")
    hidden = {t for tier, t in RETENTION[new_task].items() if tier != "a"}
    if hidden & set(anchors):
        raise ValueError(f"anchors {sorted(hidden & set(anchors))} are hidden retention tasks of {new_task}")
    if any(noise_group(s) for s in noise_seeds(max(k_new, k_a, k_anchor), base)):
        raise ValueError(f"practice noise seeds from {base} run into the held-out groups {sorted(NOISE_GROUPS)}")
    eps = layout_episodes(new_task, "practice", layouts, noise_seeds(k_new, base))
    eps += state_episodes(RETENTION[new_task]["a"], "a", "practice", a_states, noise_seeds(k_a, base))
    for task in anchors:
        eps += state_episodes(task, "anchor", "practice", anchor_states, noise_seeds(k_anchor, base))
    params = {
        "kind": "practice",
        "layouts": [[s, int(x)] for s, x in layouts],
        "k_new": k_new,
        "k_a": k_a,
        "k_anchor": k_anchor,
        "noise_base": base,
        "a_states": a_states,
        "anchor_tasks": anchors,
        "anchor_states": anchor_states,
    }
    return build_plan(name, "practice", new_task, eps, params, render)


def subset_plan(plan: dict, name: str, take: dict[str, int], noises: Sequence[int] | None = None) -> dict:
    """The first take[tier] clusters (canonical order) of every task in each named tier, with all their episodes (or
    those with the given noise seeds); tiers not named are left out. Deterministic, so every arm gets the same subset."""
    validate_plan(plan)
    unknown = set(take) - set(plan["counts"])
    if unknown:
        raise ValueError(f"plan {plan['name']} has no tiers {sorted(unknown)}")
    keep: dict[tuple[str, str], list[str]] = defaultdict(list)
    for e in plan["episodes"]:
        if e["tier"] in take and (noises is None or e["noise"] in noises):
            seen = keep[(e["tier"], e["task_key"])]
            if e["cluster"] not in seen:
                seen.append(e["cluster"])
    chosen = {k: set(v[: take[k[0]]]) for k, v in keep.items()}
    eps = [
        e for e in plan["episodes"]
        if e["tier"] in take and (noises is None or e["noise"] in noises) and e["cluster"] in chosen[(e["tier"], e["task_key"])]
    ]
    params = {"kind": "subset", "of": plan["name"], "of_sha256": plan["episodes_sha256"], "take": dict(take),
              "noises": list(noises) if noises is not None else None}
    return build_plan(name, plan["split"], plan["new_task"], eps, params, plan["render"])


def check_disjoint(practice: dict, heldout: dict) -> None:
    """No start (suite, task, episode seed) of a held-out plan may also be a practice start."""
    if practice["split"] != "practice" or heldout["split"] != "heldout":
        raise ValueError("check_disjoint(practice plan, held-out plan)")
    starts = {(e["suite"], e["task_id"], e["episode_seed"]) for e in practice["episodes"]}
    shared = sorted({(e["suite"], e["task_id"], e["episode_seed"]) for e in heldout["episodes"]} & starts)
    if shared:
        raise ValueError(f"{len(shared)} held-out starts are also practice starts, e.g. {shared[:3]}")


def usable_seeds(suite: str, task_id: int) -> list[int]:
    """A layout group's usable seeds, in order, through scripts/layouts/usable_seeds.py (which refuses a group that is
    not ready: rule version 2 and a passing --verify of the current list)."""
    script = PROJECT_ROOT / "scripts" / "layouts" / "usable_seeds.py"
    r = subprocess.run([sys.executable, str(script), suite, str(task_id)], capture_output=True, text=True, cwd=script.parent)
    if r.returncode:
        raise ValueError(f"{suite}:{task_id}: {r.stderr.strip() or 'usable_seeds.py failed'}")
    return [int(s) for s in r.stdout.split()]


def group_layouts(suites: Sequence[str], task_id: int, n: int | None = None,
                  resolve: Callable[[str, int], list[int]] = usable_seeds) -> list[tuple[str, int]]:
    """The first n usable layouts over the groups, in the given order (all if n is None)."""
    out: list[tuple[str, int]] = []
    for suite in suites:
        out += [(suite, s) for s in resolve(suite, task_id)]
    if n is not None and len(out) < n:
        raise ValueError(f"only {len(out)} usable layouts in {list(suites)}, {n} wanted")
    return out[:n] if n is not None else out


def wsp_layouts() -> Any:
    """scripts/layouts/wsp_layouts.py: the layouts module's API to its MANIFEST.json (wsp_layouts.MANIFEST)."""
    d = str(PROJECT_ROOT / "scripts" / "layouts")
    if d not in sys.path:
        sys.path.insert(0, d)
    import wsp_layouts as wl

    return wl


def manifest_layouts(task: str, split: str = "heldout", n: int | None = None, subset: str | None = None,
                     manifest: str | os.PathLike[str] | dict | None = None) -> list[tuple[str, int]]:
    """[(suite, seed), ...] of a task from the layouts module's manifest, in its order (wsp_layouts.episodes): split
    "heldout" (H: the first 100 usable layouts of 1500-1649), "reserve" (H2: 1650-1799), "practice" (all usable
    1150-1349, or a named subset: probe30, cmp70, test100, dev20) or "original" (task "libero_spatial:0": fresh
    original-layout states for tier (a)). The env seed of an episode must be the layout's own seed."""
    wl = wsp_layouts()
    m = manifest if isinstance(manifest, dict) else wl.load_manifest(manifest) if manifest is not None else None
    out = []
    for e in wl.episodes(split, task, n=n, subset=subset, manifest=m):
        if e["task_key"] != task or e["cluster"] != str(e["seed"]) or e["task"] != parse_task_key(task)[1]:
            raise ValueError(f"manifest {split} {task}: unexpected entry {e}")
        out.append((e["suite"], int(e["seed"])))
    if len(set(out)) != len(out):
        raise ValueError(f"manifest {split} {task}: a layout listed twice")
    return out


def shard_episodes(episodes: Sequence[dict], i: int, n: int) -> list[dict]:
    """Every n-th episode from the i-th, of the whole plan sorted by start (suite, task, episode seed, noise): each
    process runs a share of every task, task by task. The split depends on the plan only,
    never on what is already done, so processes that start at different moments still divide the plan exactly."""
    if not 0 <= i < n:
        raise ValueError(f"shard {i}/{n}")
    order = sorted(episodes, key=lambda e: (e["suite"], e["task_id"], e["episode_seed"], e["noise"]))
    return order[i::n]


# ---- arm identity and output dirs -------------------------------------------------------------------------------------


def arm_dir(out_root: str | os.PathLike[str], arm: str, split: str) -> Path:
    if split not in SPLITS:
        raise ValueError(f"split {split!r}")
    return Path(out_root) / check_name(arm, "arm") / split


def _sha_cache_path() -> Path:
    return Path(os.environ.get("WSP_SHA_CACHE") or default_out_root() / ".sha256_cache.json")


def cached_sha256(path: str | os.PathLike[str]) -> str:
    """sha256 of a large read-only file (the 7.5 GB base checkpoint), remembered by (real path, size, mtime)."""
    real = os.path.realpath(path)
    st = os.stat(real)
    key = f"{real}|{st.st_size}|{st.st_mtime_ns}"
    cache_file = _sha_cache_path()
    try:
        cache = read_json(cache_file)
    except (OSError, ValueError):
        cache = {}
    if key not in cache:
        cache[key] = sha256_file(real)
        try:
            fresh = read_json(cache_file)
        except (OSError, ValueError):
            fresh = {}
        fresh[key] = cache[key]
        write_json(cache_file, fresh)
    return cache[key]


def _dir_files(d: Path) -> dict[str, str]:
    """sha256 of every regular file of a checkpoint or adapter dir except the weights (sizes only above 64 MB)."""
    out = {}
    for f in sorted(d.iterdir()):
        if f.is_file() and f.name not in ("model.safetensors", "adapter_model.safetensors"):
            out[f.name] = sha256_file(f) if f.stat().st_size < 64 << 20 else f"size:{f.stat().st_size}"
    return out


def identity(adapter: str | os.PathLike[str] | None, base: str | os.PathLike[str] | None = None) -> dict:
    """What an arm is: the base checkpoint and the adapter, by content. Raises when the adapter dir is incomplete,
    its wsp_edit.json (the edit's provenance, wsp_cl.lora) disagrees with its weights, or it was not made for this base."""
    base = Path(base or default_base())
    weights = base / "model.safetensors"
    if not weights.is_file():
        raise FileNotFoundError(f"{weights} does not exist")
    out: dict[str, Any] = {
        "base": str(base),
        "base_model_realpath": os.path.realpath(weights),
        "base_size": os.stat(weights).st_size,
        "base_sha256": cached_sha256(weights),
        "base_files": _dir_files(base),
        "adapter": None,
        "adapter_realpath": None,
        "adapter_sha256": None,
        "adapter_files": {},
        "wsp_edit": None,
    }
    if adapter is None:
        return out
    d = Path(adapter)
    aw, cfg = d / "adapter_model.safetensors", d / "adapter_config.json"
    if not aw.is_file() or not cfg.is_file():
        raise FileNotFoundError(f"{d} is not a PEFT adapter dir (adapter_model.safetensors, adapter_config.json)")
    sha = sha256_file(aw)
    edit = None
    if (d / "wsp_edit.json").is_file():
        edit = read_json(d / "wsp_edit.json")
        if edit.get("sha256") != sha:
            raise ValueError(f"{d}/wsp_edit.json gives sha256 {edit.get('sha256')}, adapter_model.safetensors is {sha}")
    named = read_json(cfg).get("base_model_name_or_path")
    if not named or os.path.realpath(Path(named) / "model.safetensors") != os.path.realpath(weights):
        raise ValueError(f"adapter {d} was made for base {named!r}, not {base} (Pi05Policy would refuse it)")
    out.update(adapter=str(d), adapter_realpath=os.path.realpath(d), adapter_sha256=sha, adapter_files=_dir_files(d), wsp_edit=edit)
    return out


def identity_diffs(old: dict, new: dict) -> list[str]:
    """What differs between two identities in what the evaluation uses (paths may differ, content may not)."""
    diffs = [k for k in ("base_model_realpath", "base_size", "base_sha256", "adapter_sha256") if old.get(k) != new.get(k)]
    for side in ("base_files", "adapter_files"):
        a = {k: v for k, v in (old.get(side) or {}).items() if USED_FILE.match(k)}
        b = {k: v for k, v in (new.get(side) or {}).items() if USED_FILE.match(k)}
        diffs += [f"{side}/{k}" for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
    return diffs


def code_hashes(root: Path = PROJECT_ROOT) -> dict[str, str]:
    """sha256 of the files the evaluation runs, and one over every .py file of the policy package wsp_policy/."""
    out = {f: sha256_file(root / f) for f in CODE_FILES if (root / f).is_file()}
    h = hashlib.sha256()
    for f in sorted((root / "wsp_policy").rglob("*.py")):
        h.update(f.relative_to(root).as_posix().encode())
        h.update(sha256_file(f).encode())
    out["wsp_policy/**/*.py"] = h.hexdigest()
    return out


def library_versions() -> dict[str, str]:
    from importlib import metadata

    out = {"python": sys.version.split()[0]}
    for dist in ("torch", "lerobot", "peft", "transformers", "safetensors", "numpy", "mujoco", "robosuite", "hf-libero"):
        try:
            out[dist] = metadata.version(dist)
        except metadata.PackageNotFoundError:
            pass
    return out


def register_plan(out: Path, plan: dict) -> Path:
    """Keep a copy of every plan run in an output dir; one name stands for one set of episodes."""
    d = out / "plans"
    d.mkdir(parents=True, exist_ok=True)
    for p in d.glob("*.json"):
        other = read_json(p)
        if other.get("name") == plan["name"] and other.get("episodes_sha256") != plan["episodes_sha256"]:
            raise ValueError(f"{out} already ran another plan named {plan['name']} ({p.name}); give plans unique names")
    path = d / f"{plan['name']}.{plan['episodes_sha256'][:12]}.json"
    if not path.exists():
        write_json(path, plan)
    return path


def registered_plan_list(out: Path) -> list[dict]:
    """Every plan registered in an output dir, one per name (two names may hold the same episodes)."""
    return [load_plan(p) for p in sorted((out / "plans").glob("*.json"))]


def registered_plans(out: Path) -> dict[str, dict]:
    """episodes_sha256 -> plan, for every plan registered in an output dir (one of the names when several plans hold
    the same episodes: use registered_plan_list for the names)."""
    return {plan["episodes_sha256"]: plan for plan in registered_plan_list(out)}


def read_parts(out: Path) -> tuple[list[dict], list[str]]:
    """Every record in an output dir's part files, in file order, and notes on dropped lines. Only a part file's last
    line may be unreadable (a process killed while writing it; the episode counts as not done and runs again)."""
    records, dropped = [], []
    for f in sorted((out / "parts").glob("*.jsonl")):
        text = f.read_text()
        lines = text.split("\n")
        complete, tail = lines[:-1], lines[-1]  # tail: what follows the last newline ("" when the file ends in one)
        for k, line in enumerate(complete):
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except ValueError:
                if k == len(complete) - 1 and not tail:
                    dropped.append(f"{f.name}:{k + 1} (unreadable last line)")
                else:
                    raise ValueError(f"{f}:{k + 1}: unreadable record in the middle of a part file") from None
        if tail.strip():
            dropped.append(f"{f.name}:{len(lines)} (unterminated last line)")
    return records, dropped


def done_ids(out: Path) -> set[str]:
    return {r["episode_id"] for r in read_parts(out)[0] if "episode_id" in r}


def run_metas(out: Path) -> list[dict]:
    metas = []
    for p in sorted((out / "runs").glob("*/shard*.json")):
        try:
            metas.append(read_json(p))
        except (OSError, ValueError):
            pass
    return metas


def new_run_id() -> str:
    return f"{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}"


def prepare(arm: str, plan_path: str | os.PathLike[str], *, adapter: str | None = None, base: str | None = None,
            out_root: str | os.PathLike[str] | None = None, allow_code_change: bool = False, fake: bool = False) -> dict:
    """Check and register an arm + plan in its output dir; returns {out, run_id, pending, total, split}."""
    plan = load_plan(plan_path)
    out_root = Path(out_root) if out_root else default_out_root()
    if fake and os.path.realpath(out_root) == os.path.realpath(default_out_root()):
        raise ValueError("fake runs (no simulator, no policy) never write into the real evaluation root; pass --out-root")
    refuse_listed(out_root)
    out = arm_dir(out_root, arm, plan["split"])
    ident = {"arm": arm, "split": plan["split"], "fake": fake, "render": plan["render"], **identity(adapter, base)}
    private_root(out_root)
    out.mkdir(parents=True, exist_ok=True)
    if plan["split"] == "heldout":
        private(out, PRIVATE_DIR)
    path = out / "arm.json"
    if path.exists():
        old = read_json(path)
        diffs = identity_diffs(old, ident) + (["fake"] if bool(old.get("fake")) != fake else [])
        diffs += ["render"] if old.get("render", RENDER_DEFAULT) != plan["render"] else []
        if diffs:
            raise ValueError(f"{out} holds arm {arm} with another identity ({', '.join(diffs)}); use another arm name")
    else:
        write_json(path, {**ident, "created": now_iso()})
    register_plan(out, plan)
    code = code_hashes()
    changed = sorted({k for m in run_metas(out) for k, v in (m.get("code") or {}).items() if code.get(k) != v})
    if changed and not allow_code_change:
        raise ValueError(f"{out}: earlier runs used other code ({', '.join(changed)}); finish with that code, use a new arm "
                         "name, or pass --allow-code-change (recorded)")
    done = done_ids(out)
    pending = sum(e["episode_id"] not in done for e in plan["episodes"])
    return {"out": str(out), "run_id": new_run_id(), "pending": pending, "total": plan["n_episodes"], "split": plan["split"]}


# ---- policy, seeding, fingerprints ------------------------------------------------------------------------------------


def make_policy(base: str | os.PathLike[str] | None = None, adapter: str | os.PathLike[str] | None = None, *,
                deterministic: bool = True, device: str = "cuda") -> Any:
    """wsp_policy's Pi05Policy (v044, or v044 + a LoRA adapter) as every evaluation builds it. With
    deterministic, cuDNN autotuning is off again after Pi05Policy turned it on, so a convolution's algorithm (and its
    rounding) cannot depend on timings of the process."""
    from wsp_policy.core.registry import build
    from wsp_policy.core.types import CkptRef

    policy = build("policy", "pi05", ckpt=CkptRef(str(base or default_base()), str(adapter) if adapter else None), device=device, seed=0)
    if deterministic:
        import torch

        torch.backends.cudnn.benchmark = False
        torch.backends.cudnn.deterministic = True
    return policy


def seed_policy(policy: Any, noise: int, episode_seed: int) -> None:
    """On an already loaded Pi05Policy, exactly what Pi05Policy(seed=noise).reset(episode_seed) does: the flow noise of
    what follows then depends only on (noise, episode_seed), whatever ran before."""
    if getattr(policy, "_generator", None) is None or not hasattr(policy, "_seed"):
        raise TypeError("expected wsp_policy's Pi05Policy built with a seed (its flow noise comes from its own generator)")
    policy._seed = int(noise)
    policy.reset(int(episode_seed))


def obs_digest(obs: dict) -> str:
    h = hashlib.sha256()
    for k in sorted(obs):
        v = obs[k]
        h.update(k.encode())
        if isinstance(v, np.ndarray):
            h.update(f"{v.dtype}{v.shape}".encode())
            h.update(np.ascontiguousarray(v).tobytes())
        else:
            h.update(repr(v).encode())
    return h.hexdigest()


def encode_chunk(chunk: np.ndarray) -> tuple[str, str, list[int]]:
    """(sha256, base64, shape) of an action chunk as little-endian float32."""
    a = np.ascontiguousarray(chunk, dtype="<f4")
    raw = a.tobytes()
    return sha256_bytes(raw), base64.b64encode(raw).decode(), list(a.shape)


def decode_chunk(b64: str, shape: Sequence[int]) -> np.ndarray:
    return np.frombuffer(base64.b64decode(b64), dtype="<f4").reshape(tuple(shape))


class Recorder:
    """What screen.episode() sees as the policy: seeds each episode's flow noise from (noise, episode seed) and keeps
    fingerprints of what the policy saw first and of every chunk it returned."""

    def __init__(self, policy: Any):
        self.policy = policy
        self.noise: int | None = None
        self._clear()

    def _clear(self) -> None:
        self.first: np.ndarray | None = None
        self.obs0: str | None = None
        self.actions = hashlib.sha256()
        self.n_chunks = 0

    def reset(self, seed: int | None = None) -> None:
        if self.noise is None or seed is None:
            raise RuntimeError("Recorder.reset needs the episode's noise seed (set .noise) and its episode seed")
        seed_policy(self.policy, self.noise, seed)
        self._clear()

    def act(self, obs: dict) -> np.ndarray:
        chunk = self.policy.act(obs)
        if self.first is None:
            self.first, self.obs0 = np.array(chunk, dtype=np.float32, copy=True), obs_digest(obs)
        self.actions.update(np.ascontiguousarray(chunk, dtype="<f4").tobytes())
        self.n_chunks += 1
        return chunk


def fixed_chunks(policy: Any, observations: Sequence[dict], noise: int = 0, seed0: int = 10_000) -> np.ndarray:
    """The first action chunk for each observation, observation i with flow noise (noise, seed0 + i): [N, steps, 7]."""
    out = []
    for i, obs in enumerate(observations):
        seed_policy(policy, noise, seed0 + i)
        out.append(np.array(policy.act(obs), dtype=np.float32, copy=True))
    return np.stack(out)


def set_render(render: dict | None) -> None:
    """Offscreen rendering of every simulator this process builds from now on (robosuite creates a render context per
    hard reset and reads the model's offsamples then): offsamples None leaves the model's own (4x MSAA)."""
    samples = check_render(render or RENDER_DEFAULT)["offsamples"]
    import robosuite.utils.binding_utils as bu

    cls = bu.MjRenderContext
    orig = cls.__dict__.get("_wsp_orig_init") or cls.__init__
    if samples is None:
        cls.__init__ = orig
        if "_wsp_orig_init" in cls.__dict__:
            delattr(cls, "_wsp_orig_init")
        return

    def init(self, sim, *args, **kwargs):
        sim.model._model.vis.quality.offsamples = samples
        orig(self, sim, *args, **kwargs)

    cls._wsp_orig_init = orig
    cls.__init__ = init


def offsamples_in_use(env: Any) -> int:
    """The multisampling the env's current model renders with (read after a reset)."""
    return int(env._inner.sim.model._model.vis.quality.offsamples)


def _screen_module() -> Any:
    """wsp_eval/screen.py: the episode loop every evaluation episode runs through."""
    from wsp_eval import screen

    return screen


def require_gpu() -> str:
    """The one card this process runs on. CUDA_VISIBLE_DEVICES must name exactly one device, and MUJOCO_EGL_DEVICE_ID
    (the device MuJoCo renders on) should point at the same physical card: it must be set, and when both are indices
    they must be equal. Returns the value of CUDA_VISIBLE_DEVICES."""
    cvd = os.environ.get("CUDA_VISIBLE_DEVICES", "").strip()
    egl = os.environ.get("MUJOCO_EGL_DEVICE_ID", "").strip()
    if not cvd or "," in cvd:
        raise RuntimeError(f"CUDA_VISIBLE_DEVICES={cvd!r}: set it to the one card to evaluate on (scripts/eval/eval_arm.sh does)")
    if not egl or (cvd.isdigit() and egl.isdigit() and int(cvd) != int(egl)):
        raise RuntimeError(f"CUDA_VISIBLE_DEVICES={cvd}, MUJOCO_EGL_DEVICE_ID={egl or None}: set MUJOCO_EGL_DEVICE_ID to the "
                           "same physical card, so that CUDA and EGL rendering share it (scripts/eval/eval_arm.sh does)")
    return cvd


_require_our_gpu = require_gpu  # the name the agent harness calls


def _gpu_uuid(torch: Any) -> str | None:
    """The card's UUID (two cards of the same model differ only in it), from torch's view of device 0."""
    try:
        return str(torch.cuda.get_device_properties(0).uuid) if torch.cuda.is_available() else None
    except Exception:  # noqa: BLE001 - older torch, or no CUDA: CUDA_VISIBLE_DEVICES still names the card
        return None


def queue_wait_s() -> float | None:
    """Seconds this job waited in a job queue before it started, if whatever started it says so in $WSP_QUEUE_WAIT_S
    (optional; every record keeps it as queue_wait_s). None otherwise."""
    try:
        return float(os.environ.get("WSP_QUEUE_WAIT_S", ""))
    except ValueError:
        return None


# ---- runner ------------------------------------------------------------------------------------------------------------


class _FakeEnv:
    """Stands in for the simulator in fake runs (tests of the launcher, resume and merge without a GPU)."""

    def close(self) -> None:
        pass


def _fake_episode(e: dict, arm_sha: str | None) -> dict:
    h = int(sha256_bytes(f"{arm_sha}|{e['episode_id']}".encode())[:8], 16)
    return {"success": bool(h % 2), "steps": 50 + h % 200, "goal_start": [False], "goal_end": [bool(h % 2)], "stages": None}


def run_shard(arm: str, plan_path: str | os.PathLike[str], *, shard: tuple[int, int] = (0, 1), adapter: str | None = None,
              base: str | None = None, out_root: str | os.PathLike[str] | None = None, run_id: str | None = None,
              deterministic: bool = True, limit: int | None = None, fake: bool = False,
              say: Callable[[str], None] = print) -> dict:
    """One evaluation process: this shard's unfinished episodes of the plan. Returns the shard's run metadata."""
    gpu = None if fake else require_gpu()
    waited = queue_wait_s()
    plan = load_plan(plan_path)
    out_root = Path(out_root) if out_root else default_out_root()
    out = arm_dir(out_root, arm, plan["split"])
    if not (out / "arm.json").exists():
        raise FileNotFoundError(f"{out}/arm.json missing: run prepare first (eval_arm.sh does)")
    ident = read_json(out / "arm.json")
    if bool(ident.get("fake")) != fake:
        raise ValueError(f"{out} is a {'fake' if ident.get('fake') else 'real'} arm")
    diffs = identity_diffs(ident, identity(adapter, base))
    diffs += ["render"] if ident.get("render", RENDER_DEFAULT) != plan["render"] else []
    if diffs:
        raise ValueError(f"{out} holds arm {arm} with another identity ({', '.join(diffs)})")
    plan_copy = register_plan(out, plan)
    i, n = shard
    mine = shard_episodes(plan["episodes"], i, n)
    done = done_ids(out)
    todo = [e for e in mine if e["episode_id"] not in done]
    if limit is not None:
        todo = todo[:limit]
    run_id = run_id or new_run_id()
    tag = f"shard{i}of{n}"
    meta_path = out / "runs" / run_id / f"{tag}.json"
    meta: dict[str, Any] = {
        "run_id": run_id, "arm": arm, "split": plan["split"], "shard": f"{i}/{n}", "plan": plan["name"],
        "plan_sha256": plan["episodes_sha256"], "plan_copy": str(plan_copy), "adapter": str(adapter) if adapter else None,
        "base": str(base or default_base()),
        "adapter_sha256": ident.get("adapter_sha256"), "fake": fake, "deterministic": deterministic, "render": plan["render"],
        "host": socket.gethostname(), "gpu": gpu, "queue": None if waited is None else {"wait_s": waited},
        "pid": os.getpid(), "env": {k: os.environ.get(k) for k in ("CUDA_VISIBLE_DEVICES", "MUJOCO_EGL_DEVICE_ID", "MUJOCO_GL", "OMP_NUM_THREADS",
                                                                   "CUBLAS_WORKSPACE_CONFIG", "LIBERO_CONFIG_PATH", "WSP_PRO_FARM")},
        "code": code_hashes(), "libs": library_versions(), "started": now_iso(), "assigned": len(mine), "pending": len(todo),
        "episodes_done": 0, "status": "running",
    }
    write_json(meta_path, meta)
    if not todo:
        meta.update(status="ok", finished=now_iso(), seconds=0.0)
        write_json(meta_path, meta)
        say(f"{arm} {plan['split']} {tag}: nothing left to run")
        return meta
    t_start = time.time()
    env = None
    try:
        if fake:
            env, rec, screen, states = _FakeEnv(), None, None, None
        else:
            from wsp_policy.core.registry import build

            from wsp_eval import strict

            set_render(plan["render"])
            screen = _screen_module()
            env = build("env", "libero")
            states = strict.StateRecorder(env)  # the simulator state at the first success and at the end
            policy = make_policy(base, adapter, deterministic=deterministic)
            rec = Recorder(policy)
            import torch

            meta.update(policy_info=getattr(policy, "info", None), gpu_name=torch.cuda.get_device_name(0),
                        gpu_uuid=_gpu_uuid(torch), torch_cuda=torch.version.cuda)
        meta["load_seconds"] = round(time.time() - t_start, 1)
        write_json(meta_path, meta)
        part = out / "parts" / f"{run_id}.{tag}.jsonl"
        part.parent.mkdir(parents=True, exist_ok=True)
        from wsp_policy.core.types import TaskSpec

        with open(part, "a") as f:
            for k, e in enumerate(todo, 1):
                t0 = time.time()
                if fake:
                    r, instruction, offsamples = _fake_episode(e, ident.get("adapter_sha256")), "fake", None
                    first, obs0, actions, n_chunks = np.zeros((50, 7), np.float32), sha256_bytes(b"fake"), sha256_bytes(b"fake"), 1
                    strict_state = None
                else:
                    rec.noise = e["noise"]
                    r = screen.episode(states, rec, TaskSpec(e["suite"], e["task_id"]), e["episode_seed"], FRAME_NEVER)
                    strict_state = states.states(int(r["steps"]))
                    if bool(r["success"]) != (strict_state["first_success_step"] is not None):
                        raise RuntimeError(f"{e['episode_id']}: success {r['success']} but first success step "
                                           f"{strict_state['first_success_step']}")
                    instruction = env.task.instruction
                    first, obs0, actions, n_chunks = rec.first, rec.obs0, rec.actions.hexdigest(), rec.n_chunks
                    offsamples = offsamples_in_use(env)
                    if plan["render"]["offsamples"] is not None and offsamples != plan["render"]["offsamples"]:
                        raise RuntimeError(f"rendered with offsamples {offsamples}, the plan says {plan['render']['offsamples']}")
                chunk_sha, chunk_b64, chunk_shape = encode_chunk(first)
                line = {
                    **{key: e[key] for key in ("task_key", "tier", "cluster", "noise", "episode_seed", "split")},
                    "arm": arm,
                    "success": int(bool(r["success"])),
                    "steps": int(r["steps"]),
                    "episode_id": e["episode_id"],
                    "suite": e["suite"],
                    "task_id": e["task_id"],
                    "plan": plan["name"],
                    "plan_sha256": plan["episodes_sha256"],
                    "instruction": instruction,
                    "goal_start": r["goal_start"],
                    "goal_end": r["goal_end"],
                    "stages": r["stages"],
                    "seconds": round(time.time() - t0, 2),
                    "n_chunks": n_chunks,
                    "obs0_sha256": obs0,
                    "first_chunk_sha256": chunk_sha,
                    "first_chunk_shape": chunk_shape,
                    "first_chunk_b64": chunk_b64,
                    "actions_sha256": actions,
                    "render_offsamples": offsamples,
                    "adapter_sha256": ident.get("adapter_sha256"),
                    "run_id": run_id,
                    "shard": f"{i}/{n}",
                    "gpu": gpu,
                    "queue_wait_s": waited,
                    "finished": now_iso(),
                    "strict_state": strict_state,
                    **({"fake": True} if fake else {}),
                }
                f.write(json.dumps(line) + "\n")
                f.flush()
                os.fsync(f.fileno())
                meta["episodes_done"] = k
                if k % 10 == 0:
                    write_json(meta_path, meta)
                say(f"[{k}/{len(todo)}] {e['tier']} {e['task_key']} start {e['episode_seed']} noise {e['noise']}: "
                    f"{'success' if r['success'] else 'failure'} in {r['steps']} steps ({line['seconds']} s)")
        meta["status"] = "ok"
    except BaseException as err:
        meta["status"] = f"error: {type(err).__name__}: {err}"
        raise
    finally:
        if env is not None:
            env.close()
        meta.update(finished=now_iso(), seconds=round(time.time() - t_start, 1))
        if not fake:
            try:
                import torch

                if torch.cuda.is_available():
                    meta["peak_gpu_mib"] = round(torch.cuda.max_memory_allocated() / 2**20)
            except ImportError:
                pass
        write_json(meta_path, meta)
    return meta


# ---- finalize, read back, compare ---------------------------------------------------------------------------------------


def record_problems(r: dict, arm: str, split: str) -> list[str]:
    """Record-format checks of one record (CONTRACT)."""
    eid = r.get("episode_id", "?")
    out = []
    for k, t in CONTRACT.items():
        v = r.get(k)
        if not (isinstance(v, t) and (t is not int or not isinstance(v, bool))):
            out.append(f"{eid}: {k}={v!r} is not {t.__name__}")
    if r.get("success") not in (0, 1):
        out.append(f"{eid}: success {r.get('success')!r} is not 0 or 1")
    if r.get("tier") not in TIERS:
        out.append(f"{eid}: tier {r.get('tier')!r}")
    if r.get("arm") != arm or r.get("split") != split:
        out.append(f"{eid}: arm/split {r.get('arm')}/{r.get('split')} in {arm}/{split}")
    return out


def finalize(arm: str, split: str, *, out_root: str | os.PathLike[str] | None = None) -> dict:
    """Merge the part files into episodes.jsonl (every finished episode once, canonical order, labelled as the plan it
    ran under) after checking each record against the record format and against that plan; write and return summary.json,
    which reports every registered plan by name with that plan's own tiers."""
    out = arm_dir(Path(out_root) if out_root else default_out_root(), arm, split)
    ident = read_json(out / "arm.json")
    plan_list = registered_plan_list(out)
    specs = {p["episodes_sha256"]: {e["episode_id"]: e for e in p["episodes"]} for p in plan_list}
    records, dropped = read_parts(out)
    problems: list[str] = []
    by_id: dict[str, dict] = {}
    for r in records:
        problems += record_problems(r, arm, split)
        eid = r.get("episode_id")
        spec = specs.get(r.get("plan_sha256"), {}).get(eid)
        if spec is None:
            problems.append(f"{eid}: not an episode of the plan it names ({r.get('plan')}, {str(r.get('plan_sha256'))[:12]})")
        else:
            problems += [f"{eid}: {k} {r.get(k)!r} != plan's {spec[k]!r}" for k in PLAN_KEYS if r.get(k) != spec[k]]
        if r.get("adapter_sha256") != ident.get("adapter_sha256"):
            problems.append(f"{eid}: adapter sha256 {r.get('adapter_sha256')} is not the arm's")
        if eid in by_id:
            problems.append(f"{eid}: recorded twice (two processes ran it; see the part files)")
        by_id[eid] = r
    if problems:
        raise ValueError(f"{out}: {len(problems)} problems: " + "; ".join(problems[:10]))
    ordered = sorted(by_id.values(), key=plan_sort_key)
    tmp = out / f".episodes.jsonl.{os.getpid()}.tmp"
    tmp.write_text("".join(json.dumps({k: r[k] for k in r}) + "\n" for r in ordered))
    os.replace(tmp, out / "episodes.jsonl")

    def rates(recs: Iterable[dict]) -> dict:
        acc: dict = defaultdict(lambda: [0, 0])
        for r in recs:
            acc[(r["tier"], r["task_key"])][0] += 1
            acc[(r["tier"], r["task_key"])][1] += r["success"]
        res: dict = {}
        for (tier, task), (n, s) in sorted(acc.items(), key=lambda kv: (TIERS.index(kv[0][0]), kv[0][1])):
            res.setdefault(tier, {})[task] = {"n": n, "success": s, "rate": round(s / n, 4)}
        return res

    plan_summary = {}
    for p in plan_list:  # every name, each plan's own labels (an episode reused from another plan keeps its outcome)
        have = [{**by_id[e["episode_id"]], "tier": e["tier"], "task_key": e["task_key"]} for e in p["episodes"] if e["episode_id"] in by_id]
        missing = [e["episode_id"] for e in p["episodes"] if e["episode_id"] not in by_id]
        plan_summary[p["name"]] = {"episodes_sha256": p["episodes_sha256"], "episodes": p["n_episodes"], "done": len(have),
                                   "complete": not missing, "missing_first": missing[:5], "by_tier": rates(have)}
    metas = run_metas(out)
    codes = {json.dumps(m.get("code"), sort_keys=True) for m in metas if m.get("code")}
    runs: dict[str, dict] = {}
    for m in metas:
        r = runs.setdefault(m["run_id"], {"run_id": m["run_id"], "shards": 0, "episodes": 0, "started": m.get("started"),
                                          "finished": m.get("finished"), "status": set()})
        r["shards"] += 1
        r["episodes"] += m.get("episodes_done", 0)
        r["started"] = min(filter(None, [r["started"], m.get("started")]), default=None)
        r["finished"] = max(filter(None, [r["finished"], m.get("finished")]), default=None)
        r["status"].add(m.get("status"))
    for r in runs.values():
        r["status"] = sorted(map(str, r["status"]))
        try:
            wall = (datetime.datetime.fromisoformat(r["finished"]) - datetime.datetime.fromisoformat(r["started"])).total_seconds()
            r["wall_seconds"] = round(wall)
            r["episodes_per_gpu_hour"] = round(r["episodes"] / wall * 3600) if wall > 0 and r["episodes"] else None
        except (TypeError, ValueError):
            pass
    summary = {
        "arm": arm,
        "split": split,
        "fake": bool(ident.get("fake")),
        "adapter": ident.get("adapter"),
        "adapter_sha256": ident.get("adapter_sha256"),
        "base_sha256": ident.get("base_sha256"),
        "render": ident.get("render", RENDER_DEFAULT),
        "render_offsamples_used": sorted({r.get("render_offsamples") for r in ordered}, key=str),
        # cards the episodes ran on (records before this field: None); a paired comparison should span cards only
        # after a cross-card determinism check (compare) passed
        "gpus": dict(sorted(Counter(str(r.get("gpu")) for r in ordered).items())),
        # successes whose simulator state at the first success was saved (wsp_eval.strict re-checks those)
        "strict_states": {"successes": sum(r["success"] for r in ordered),
                          "saved": sum(bool(r["success"] and ((r.get("strict_state") or {}).get("success"))) for r in ordered)},
        "n_episodes": len(ordered),
        "plans": plan_summary,
        "by_tier": rates(ordered),
        "code_consistent": len(codes) <= 1,
        "runs": sorted(runs.values(), key=lambda r: r["run_id"]),
        "dropped_lines": dropped,
        "finalized": now_iso(),
    }
    write_json(out / "summary.json", summary)
    return summary


def load_episodes(arm: str, split: str, *, out_root: str | os.PathLike[str] | None = None, plan: str | os.PathLike[str] | dict | None = None,
                  require_complete: bool = True) -> list[dict]:
    """An arm's finalized records (episodes.jsonl, as run); with a plan, only its episodes, in plan order (raises when
    some are missing, unless require_complete=False), each labelled as that plan says (PLAN_KEYS). A finished episode
    is reused by every plan of the arm dir that contains it (same start, noise, rendering, weights), but its tier is
    the plan's: spatial_swap/0's (c) goal:8 is goal_swap/1's (b1), its (a) spatial:0 is goal_swap/1's (c). Such a
    record keeps the tier it ran under as tier_as_run, and plan / plan_sha256 still name the plan it ran under."""
    out = arm_dir(Path(out_root) if out_root else default_out_root(), arm, split)
    recs = [json.loads(line) for line in (out / "episodes.jsonl").read_text().splitlines() if line.strip()]
    if plan is None:
        return recs
    p = plan if isinstance(plan, dict) else load_plan(plan)
    validate_plan(p)
    if p["split"] != split:
        raise ValueError(f"plan {p['name']} is a {p['split']} plan, not {split}")
    rendered = read_json(out / "arm.json").get("render", RENDER_DEFAULT)
    if rendered != p["render"]:
        raise ValueError(f"{arm}/{split} was rendered with {rendered}, plan {p['name']} asks for {p['render']}: not paired")
    by = {r["episode_id"]: r for r in recs}
    missing = [e["episode_id"] for e in p["episodes"] if e["episode_id"] not in by]
    if missing and require_complete:
        raise ValueError(f"{arm}/{split}: {len(missing)} of {p['n_episodes']} episodes of plan {p['name']} missing, e.g. {missing[:3]}")
    labelled = []
    for e in p["episodes"]:
        r = by.get(e["episode_id"])
        if r is None:
            continue
        rec = {**r, **{k: e[k] for k in PLAN_KEYS}}
        if r.get("tier") != e["tier"]:
            rec["tier_as_run"] = r.get("tier")
        labelled.append(rec)
    return labelled


def export_path(out_root: str | os.PathLike[str], arm: str, plan: dict) -> Path:
    return arm_dir(out_root, arm, plan["split"]) / "exports" / f"{plan['name']}.{plan['episodes_sha256'][:12]}.jsonl"


def export_episodes(arm: str, plan: str | os.PathLike[str] | dict, *, out_root: str | os.PathLike[str] | None = None,
                    path: str | os.PathLike[str] | None = None, require_complete: bool = True) -> tuple[Path, int]:
    """One plan's records of an arm, labelled as the plan says (load_episodes), written atomically as JSONL: the
    file to give the statistics (wsp_eval.stats.load_records). episodes.jsonl is the arm dir's
    record as run and may hold several plans, of several new tasks, with other tiers for the same task. Returns
    (path, number of records)."""
    p = plan if isinstance(plan, dict) else load_plan(plan)
    out_root = Path(out_root) if out_root else default_out_root()
    recs = load_episodes(arm, p["split"], out_root=out_root, plan=p, require_complete=require_complete)
    path = Path(path) if path else export_path(out_root, arm, p)
    refuse_listed(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text("".join(json.dumps(r) + "\n" for r in recs))
    if p["split"] == "heldout":
        private(tmp, PRIVATE_FILE)
    os.replace(tmp, path)
    return path, len(recs)


def compare(records_a: Sequence[dict], records_b: Sequence[dict]) -> dict:
    """Episode-by-episode agreement of two runs of the same arm and plan (the determinism gate):
    PASS when both ran the same episodes, every outcome is identical and every first action chunk is bitwise equal."""
    a = {r["episode_id"]: r for r in records_a}
    b = {r["episode_id"]: r for r in records_b}
    both = sorted(set(a) & set(b))
    rows = []
    def state_key(r: dict) -> tuple | None:  # the saved simulator states, by sha256 (wsp_eval.strict)
        s = r.get("strict_state")
        if not s:
            return None
        return tuple((s.get(k) or {}).get("sha256") for k in ("success", "final")) + (s.get("first_success_step"), s.get("final_step"))

    for eid in both:
        x, y = a[eid], b[eid]
        row = {"episode_id": eid, "tier": x["tier"], "task_key": x["task_key"], "success": [x["success"], y["success"]],
               "steps": [x["steps"], y["steps"]], "obs0_equal": x.get("obs0_sha256") == y.get("obs0_sha256"),
               "first_chunk_equal": x.get("first_chunk_sha256") == y.get("first_chunk_sha256"),
               "actions_equal": x.get("actions_sha256") == y.get("actions_sha256"),
               "gpu": [x.get("gpu"), y.get("gpu")]}
        if state_key(x) is not None and state_key(y) is not None:
            row["states_equal"] = state_key(x) == state_key(y)
        if not row["first_chunk_equal"] and x.get("first_chunk_b64") and y.get("first_chunk_b64"):
            ca, cb = decode_chunk(x["first_chunk_b64"], x["first_chunk_shape"]), decode_chunk(y["first_chunk_b64"], y["first_chunk_shape"])
            row["first_chunk_max_abs_diff"] = float(np.abs(ca.astype(np.float64) - cb).max()) if ca.shape == cb.shape else None
        rows.append(row)

    def share(key: Callable[[dict], bool]) -> dict:
        k = sum(map(key, rows))
        return {"equal": k, "of": len(rows), "rate": round(k / len(rows), 4) if rows else None}

    stats = {
        "success": share(lambda r: r["success"][0] == r["success"][1]),
        "steps": share(lambda r: r["steps"][0] == r["steps"][1]),
        "obs0": share(lambda r: r["obs0_equal"]),
        "first_chunk": share(lambda r: r["first_chunk_equal"]),
        "actions": share(lambda r: r["actions_equal"]),
    }
    with_states = [r for r in rows if "states_equal" in r]  # not part of the gate: a diagnostic of the whole episode
    stats["sim_states"] = {"equal": sum(r["states_equal"] for r in with_states), "of": len(with_states),
                           "rate": round(sum(r["states_equal"] for r in with_states) / len(with_states), 4) if with_states else None}
    only_a, only_b = sorted(set(a) - set(b)), sorted(set(b) - set(a))
    gate = bool(rows) and not only_a and not only_b and stats["success"]["equal"] == len(rows) and stats["first_chunk"]["equal"] == len(rows)
    by_tier = defaultdict(lambda: [0, 0])
    for r in rows:
        by_tier[r["tier"]][0] += 1
        by_tier[r["tier"]][1] += r["success"][0] != r["success"][1]
    return {
        "gate": "PASS" if gate else "FAIL",
        "episodes": len(rows),
        "only_a": only_a[:20],
        "only_b": only_b[:20],
        "n_only_a": len(only_a),
        "n_only_b": len(only_b),
        "agreement": stats,
        "flips_by_tier": {t: {"episodes": v[0], "outcome_flips": v[1]} for t, v in by_tier.items()},
        "rate_a": round(sum(a[e]["success"] for e in both) / len(both), 4) if both else None,
        "rate_b": round(sum(b[e]["success"] for e in both) / len(both), 4) if both else None,
        "gpus_a": sorted({str(a[e].get("gpu")) for e in both}),
        "gpus_b": sorted({str(b[e].get("gpu")) for e in both}),
        "mismatches": [r for r in rows if r["success"][0] != r["success"][1] or not r["first_chunk_equal"]][:50],
    }


def gpu_check(procs: int, per_proc_mib: int = PER_PROC_MIB, tries: int = 6, wait_s: float = 10.0,
              say: Callable[[str], None] = print) -> list[str]:
    """Why the card of this process (require_gpu: the one CUDA_VISIBLE_DEVICES names) cannot take `procs` evaluation
    processes now ([] if it can): less free memory than procs x per_proc_mib, by nvidia-smi. Runs before the
    evaluation's own processes start. Looks up to `tries` times, `wait_s` apart (the memory of a job that just ended
    takes a moment to go). Raises RuntimeError unless exactly one card is visible."""
    gpu = require_gpu()
    why: list[str] = []
    for attempt in range(tries):
        try:
            free = int(subprocess.run(["nvidia-smi", "-i", gpu, "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
                                      capture_output=True, text=True, timeout=60, check=True).stdout.strip())
        except Exception as err:  # noqa: BLE001 - no look, no start
            why = [f"nvidia-smi failed: {type(err).__name__}: {err}"]
        else:
            why = [] if free >= procs * per_proc_mib else [f"{free} MiB free, {procs} processes need {procs * per_proc_mib}"]
        if not why:
            return []
        if attempt + 1 < tries:
            say(f"GPU {gpu} not ready ({'; '.join(why)}); looking again in {wait_s:g} s")
            time.sleep(wait_s)
    return why


# ---- command line ------------------------------------------------------------------------------------------------------


def _print_table(summary: dict) -> None:
    for name, p in summary["plans"].items():
        print(f"plan {name}: {p['done']}/{p['episodes']} episodes" + ("" if p["complete"] else " (incomplete)"))
        for tier, tasks in p["by_tier"].items():
            for task, v in tasks.items():
                print(f"  {tier:6s} {task:26s} {v['success']:4d}/{v['n']:<4d} {100 * v['rate']:5.1f}%")


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m wsp_eval.evalrun", description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    def arm_args(q: argparse.ArgumentParser, with_identity: bool = True) -> None:
        q.add_argument("--arm", required=True)
        q.add_argument("--plan", required=True)
        q.add_argument("--out-root", default=None, help="default $WSP_DATA_ROOT/outputs/eval")
        if with_identity:
            q.add_argument("--adapter", default=None, help="LoRA adapter dir (default: none, i.e. v044 itself)")
            q.add_argument("--base", default=None, help="base checkpoint dir (default v044: wsp_policy.paths.BASE_POLICY)")
            q.add_argument("--fake", action="store_true", help="no simulator and no policy: tests of the plumbing only")

    q = sub.add_parser("prepare", help="check an arm + plan, register them, count what is left")
    arm_args(q)
    q.add_argument("--allow-code-change", action="store_true")
    q = sub.add_parser("run", help="one evaluation process")
    arm_args(q)
    q.add_argument("--shard", default="0/1", help="i/n")
    q.add_argument("--run-id", default=None)
    q.add_argument("--limit", type=int, default=None, help="at most this many episodes")
    q.add_argument("--no-deterministic", action="store_true", help="leave cuDNN autotuning on (as Pi05Policy sets it)")
    q = sub.add_parser("finalize", help="merge part files into episodes.jsonl and summary.json")
    arm_args(q, with_identity=False)
    q = sub.add_parser("status", help="progress of an arm on a plan, from the part files")
    arm_args(q, with_identity=False)
    q = sub.add_parser("export", help="one plan's finalized records, labelled as the plan says, as JSONL for the statistics")
    arm_args(q, with_identity=False)
    q.add_argument("--out", default=None, help="default <out-root>/<arm>/<split>/exports/<plan>.<sha12>.jsonl")
    q.add_argument("--allow-partial", action="store_true", help="write what there is of an incomplete plan (exit 1)")
    q = sub.add_parser("gpucheck", help="exit 0 if the card of CUDA_VISIBLE_DEVICES has free memory for --procs "
                       "evaluation processes now, 75 if not, 1 unless exactly one card is visible")
    q.add_argument("--procs", type=int, default=3)
    q.add_argument("--tries", type=int, default=6)
    a = p.parse_args(argv)

    if a.cmd == "prepare":
        info = prepare(a.arm, a.plan, adapter=a.adapter, base=a.base, out_root=a.out_root, allow_code_change=a.allow_code_change, fake=a.fake)
        for k, v in info.items():
            print(f"{k}={v}")
        return 0
    if a.cmd == "run":
        i, n = map(int, a.shard.split("/"))
        meta = run_shard(a.arm, a.plan, shard=(i, n), adapter=a.adapter, base=a.base, out_root=a.out_root, run_id=a.run_id,
                         deterministic=not a.no_deterministic, limit=a.limit, fake=a.fake, say=lambda m: print(m, flush=True))
        return 0 if meta["status"] == "ok" else 1
    if a.cmd in ("finalize", "status", "export"):
        plan = load_plan(a.plan)
        out_root = Path(a.out_root) if a.out_root else default_out_root()
        if a.cmd == "export":
            path, n = export_episodes(a.arm, plan, out_root=out_root, path=a.out, require_complete=not a.allow_partial)
            print(f"{path}: {n} of {plan['n_episodes']} episodes of plan {plan['name']} ({a.arm}, {plan['split']})")
            return 0 if n == plan["n_episodes"] else 1
        if a.cmd == "finalize":
            summary = finalize(a.arm, plan["split"], out_root=out_root)
            _print_table(summary)
            mine = summary["plans"].get(plan["name"], {})
            if summary["dropped_lines"]:
                print(f"dropped unreadable last lines (those episodes run again): {summary['dropped_lines']}")
            if not summary["code_consistent"]:
                print("note: runs in this dir used different code (summary.json runs)")
            return 0 if mine.get("complete") else 1
        out = arm_dir(out_root, a.arm, plan["split"])
        done = done_ids(out) if out.exists() else set()
        left = Counter(e["tier"] for e in plan["episodes"] if e["episode_id"] not in done)
        total = Counter(e["tier"] for e in plan["episodes"])
        for tier in TIERS:
            if tier in total:
                print(f"{tier:6s} {total[tier] - left[tier]:5d}/{total[tier]}")
        return 0 if not left else 1
    if a.cmd == "gpucheck":
        try:
            why = gpu_check(a.procs, tries=a.tries)
        except RuntimeError as err:
            print(f"gpucheck: {err}")
            return 1
        if why:
            print(f"GPU {os.environ.get('CUDA_VISIBLE_DEVICES')} cannot take {a.procs} processes: {'; '.join(why)}")
            return 75
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
