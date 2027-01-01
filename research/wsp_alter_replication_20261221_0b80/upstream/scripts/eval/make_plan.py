#!/usr/bin/env python3
"""Evaluation plans for paired evaluation (wsp_eval/evalrun.py). Run from the repository root.

    # held-out (every held-out arm is a top-up arm): layouts H from the layouts module's manifest, noise group A
    # (9001-9004); the A/A arm S_aa (the adapter of arm S once more) gets the same layouts with noise group B (9101-9104)
    python scripts/eval/make_plan.py heldout --name ss0_heldout --manifest --against <practice plan>
    python scripts/eval/make_plan.py heldout --name ss0_heldout_aa --manifest --noise-group B --against <practice plan>
    # the spare held-out set: layouts H2 (1650-1799) under noise group B
    python scripts/eval/make_plan.py heldout --name ss0_spare --manifest --set reserve --noise-group B --against <practice plan>
    # the second new task (the default --task is libero_spatial_swap:0, "ss0"; "gs1" = libero_goal_swap:1)
    python scripts/eval/make_plan.py heldout --name gs1_heldout --task libero_goal_swap:1 --manifest --against <practice plan>
    # (a) from the manifest's fresh original-layout states instead of states 25-49
    python scripts/eval/make_plan.py heldout --name ss0_heldout_orig --manifest --a-original 25
    # the check of those states: v044 on (a) 25-49 and on the fresh states, nothing else, noise group C (9201-9202)
    python scripts/eval/make_plan.py heldout --name ss0_acheck_old --only-tiers a --k-a 2 --noise-group C
    python scripts/eval/make_plan.py heldout --name ss0_acheck_new --only-tiers a --manifest --a-original 25 --k-a 2 --noise-group C
    # without the manifest: layout groups (their usable seeds, via usable_seeds.py) or explicit seeds
    python scripts/eval/make_plan.py heldout --name ... --groups libero_spatial_swap_wide_heldout0 libero_spatial_swap_wide_heldout1
    python scripts/eval/make_plan.py heldout --name ... --layouts libero_spatial_swap_wide_heldout0:1500-1549
    # practice pool: the first 100 usable practice layouts (seeds 1150-1349) x noise 0, (a) states 0-24 x noise
    # {0, 1}, the 18 anchors x states 0-4 x noise 0 = 240
    python scripts/eval/make_plan.py practice --name ss0_practice --manifest
    # its fixed subsets: P60 (the agent harness's operator panel), P100 (determinism check); or any first-N subset
    python scripts/eval/make_plan.py subset --from $WSP_DATA_ROOT/outputs/eval/plans/ss0_practice.json --name ss0_p100 --preset P100
    python scripts/eval/make_plan.py subset --from <plan> --name <name> --take new=30 a=12 anchor=1 --noise 0
    python scripts/eval/make_plan.py show $WSP_DATA_ROOT/outputs/eval/plans/ss0_heldout.json

Every episode gets a fixed start (suite, task, episode seed) and noise seed, so all arms run on a plan are paired.
Presets: topup (the default) = new task 100 layouts x 3 noise seeds, (a) states 25-49 x 4, (b1)(b2)(c)(d) states 0-49
x 1 = 600; standard = new x 1, (a) x 2 = 350, a subset of topup. Rendering (--msaa) is part of the plan: every arm on
it renders the same way. Plans go to $WSP_DATA_ROOT/outputs/eval/plans/<name>.json (--out to change) and are never
overwritten; the same plan again is a no-op.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # the repository root (scripts/eval/<this file>): wsp_eval, wsp_policy
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wsp_eval import evalrun as ev  # noqa: E402

PRESETS = ev.HELDOUT_K


def parse_layouts(specs: list[str]) -> list[tuple[str, int]]:
    """['suite:1500-1549,1551', ...] -> [(suite, seed), ...] in the given order."""
    out = []
    for spec in specs:
        suite, sep, seeds = spec.rpartition(":")
        if not sep or not suite:
            raise SystemExit(f"--layouts {spec!r}: expected SUITE:SEEDS")
        out += [(suite, s) for s in ev.parse_ints(seeds)]
    if len(set(out)) != len(out):
        raise SystemExit("--layouts lists a layout twice")
    return out


def checked(layouts: list[tuple[str, int]], task_id: int) -> list[tuple[str, int]]:
    """Explicit layouts must be usable layouts of a ready group (usable_seeds.py)."""
    usable: dict[str, set[int]] = {}
    for suite, seed in layouts:
        if suite not in usable:
            usable[suite] = set(ev.usable_seeds(suite, task_id))
        if seed not in usable[suite]:
            raise SystemExit(f"{suite}:{task_id} seed {seed} is not a usable layout (--no-check to skip this check)")
    return layouts


def new_layouts(a: argparse.Namespace, task: str, role: str) -> list[tuple[str, int]]:
    _, tid = ev.parse_task_key(task)
    if a.manifest:
        split = getattr(a, "set", None) or role
        lay = ev.manifest_layouts(task, split, subset=getattr(a, "subset", None), manifest=a.manifest)
        if a.n_new is not None:
            if len(lay) < a.n_new:
                raise SystemExit(f"the manifest lists {len(lay)} {split} layouts of {task}, --n-new {a.n_new}")
            lay = lay[: a.n_new]
        return lay
    if a.groups:
        return ev.group_layouts(a.groups, tid, a.n_new)
    if a.layouts:
        lay = parse_layouts(a.layouts)
        lay = lay if a.no_check else checked(lay, tid)
        if a.n_new is not None:
            if len(lay) < a.n_new:
                raise SystemExit(f"--layouts gives {len(lay)} layouts, --n-new {a.n_new}")
            lay = lay[: a.n_new]
        return lay
    if role == "practice" and task in ev.PRACTICE_GROUPS:
        return ev.group_layouts(ev.PRACTICE_GROUPS[task], tid, a.n_new)
    raise SystemExit("name the layouts: --manifest, --groups or --layouts")


def short_tasks(plan: dict, take: dict[str, int], noises: list[int] | None) -> list[str]:
    """Tasks of the named tiers with fewer starts (with those noise seeds) than a subset takes."""
    have: dict[tuple[str, str], set[str]] = {}
    for e in plan["episodes"]:
        if e["tier"] in take and (noises is None or e["noise"] in noises):
            have.setdefault((e["tier"], e["task_key"]), set()).add(e["cluster"])
    return [f"{t} {k}: {len(c)} < {take[t]}" for (t, k), c in sorted(have.items()) if len(c) < take[t]]


def render(a: argparse.Namespace) -> dict:
    return {"offsamples": 0} if a.msaa == "off" else dict(ev.RENDER_DEFAULT)


def save(plan: dict, out: str | None) -> None:
    path = ev.write_plan(plan, out)
    print(f"{path}: {plan['n_episodes']} episodes, sha256 {plan['episodes_sha256'][:16]}")
    show(plan)


def show(plan: dict, episodes: bool = False) -> None:
    print(f"plan {plan['name']} ({plan['split']}, new task {plan['new_task']}, render {plan['render']}): {plan['n_episodes']} episodes")
    noises: dict = {}
    clusters: dict = {}
    for e in plan["episodes"]:
        noises.setdefault((e["tier"], e["task_key"]), set()).add(e["noise"])
        clusters.setdefault((e["tier"], e["task_key"]), set()).add(int(e["cluster"]))
    for tier, tasks in plan["counts"].items():
        for task, n in tasks.items():
            c, z = sorted(clusters[(tier, task)]), sorted(noises[(tier, task)])
            print(f"  {tier:6s} {task:26s} {n:4d} = {len(c)} starts ({c[0]}..{c[-1]}) x noise {z}")
    if episodes:
        for e in plan["episodes"]:
            print(json.dumps(e))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def source(q: argparse.ArgumentParser) -> None:
        g = q.add_mutually_exclusive_group()
        g.add_argument("--manifest", nargs="?", const=str(ev.wsp_layouts().MANIFEST),
                       help="the layouts module's manifest (default wsp_layouts.MANIFEST), read with wsp_layouts")
        g.add_argument("--groups", nargs="+", help="layout suites, in order: their usable seeds (usable_seeds.py)")
        g.add_argument("--layouts", nargs="+", help="SUITE:SEEDS, e.g. libero_spatial_swap_wide_dev:1150-1160")
        q.add_argument("--no-check", action="store_true", help="--layouts: skip the usable-layout check")
        q.add_argument("--task", default="libero_spatial_swap:0", help="the new task, suite:task_id")
        q.add_argument("--out", default=None, help="plan file (default $WSP_DATA_ROOT/outputs/eval/plans/<name>.json)")
        q.add_argument("--msaa", choices=("on", "off"), default="on",
                       help="offscreen rendering of every arm on the plan: on = the model's 4x MSAA (default, as "
                            "lerobot-eval renders: without MSAA the adapter S lost 11 pp on 100 practice episodes, "
                            "95%% CI [-20, -2]), off = no "
                            "multisampling (bit-reproducible renders, but about 13%% of the pixels differ from MSAA "
                            "renders); see wsp_eval.evalrun.RENDER_DEFAULT")

    q = sub.add_parser("heldout", help="held-out plan")
    q.add_argument("--name", required=True)
    source(q)
    q.add_argument("--n-new", type=int, default=100, help="the first N held-out layouts (default 100)")
    q.add_argument("--set", choices=("heldout", "reserve"), default="heldout", help="--manifest: H (1500-1649) or H2 (1650-1799)")
    q.add_argument("--a-original", type=int, default=None, metavar="N",
                   help="(a) on the first N fresh original-layout states of the manifest instead of --a-states")
    q.add_argument("--only-tiers", nargs="+", choices=ev.SPLIT_TIERS["heldout"], default=None,
                   help="only these tiers (e.g. a: the v044 check of fresh (a) states)")
    q.add_argument("--preset", choices=sorted(PRESETS), default="topup",
                   help="topup (default; every held-out arm) or standard (a subset of topup)")
    q.add_argument("--k-new", type=int)
    q.add_argument("--k-a", type=int)
    q.add_argument("--k-ret", type=int)
    q.add_argument("--noise-group", choices=sorted(ev.NOISE_GROUPS), default="A",
                   help="A (9001-9004): every held-out arm; B (9101-9104): the A/A arm S_aa; C (9201-9202): the fresh "
                        "(a) state check")
    q.add_argument("--noise-base", type=int, default=None, help="first noise seed (default the group's first)")
    q.add_argument("--a-states", default="25-49")
    q.add_argument("--a-suite", default=None, help="suite holding new original-layout (a) states (default the task's own)")
    q.add_argument("--ret-states", default="0-49")
    q.add_argument("--against", default=None, help="a practice plan: refuse if any held-out start is also a practice start")
    q.add_argument("--no-seed-check", action="store_true", help="allow layouts outside 1500-1899 and (a) states 0-24 "
                   "(smoke tests only: such a plan is not a held-out set)")

    q = sub.add_parser("practice", help="practice pool (editor-visible)")
    q.add_argument("--name", required=True)
    source(q)
    q.add_argument("--n-new", type=int, default=None, help="the first N practice layouts in seed order (default: 100 "
                   "of the manifest's or the practice groups' usable layouts; all of --subset, --groups or "
                   "--layouts; 0 = all)")
    q.add_argument("--subset", default=None, help="--manifest: a named practice subset (probe30, cmp70, test100, dev20)")
    q.add_argument("--k-new", type=int, default=ev.PRACTICE_K["k_new"], help="noise seeds per layout (default 1)")
    q.add_argument("--k-a", type=int, default=ev.PRACTICE_K["k_a"], help="noise seeds per (a) state (default 2: 0, 1)")
    q.add_argument("--k-anchor", type=int, default=ev.PRACTICE_K["k_anchor"], help="noise seeds per anchor state (default 1)")
    q.add_argument("--k", type=int, default=None, help="noise seeds for every tier (overrides --k-new/--k-a/--k-anchor)")
    q.add_argument("--noise-base", type=int, default=ev.NOISE_BASE["practice"])
    q.add_argument("--a-states", default="0-24")
    q.add_argument("--anchor-states", default="0-4")
    q.add_argument("--anchors", nargs="*", default=None, help="anchor tasks suite:id (default the new task's replay pool)")
    q.add_argument("--no-anchors", action="store_true")

    q = sub.add_parser("subset", help="the first N starts per task of some tiers of a plan")
    q.add_argument("--from", dest="src", required=True)
    q.add_argument("--name", required=True)
    q.add_argument("--take", nargs="+", default=None, help="tier=N ..., e.g. new=30 a=12 anchor=1")
    q.add_argument("--noise", type=int, nargs="*", default=None, help="keep only these noise seeds")
    q.add_argument("--preset", choices=sorted(ev.PRACTICE_SUBSETS), default=None,
                   help="a fixed practice subset: P60 = new 30, (a) 12, anchors 1 each; P100 = new 70, "
                        "(a) 12, anchors 1 each; noise 0")
    q.add_argument("--out", default=None)

    q = sub.add_parser("show")
    q.add_argument("plan")
    q.add_argument("--episodes", action="store_true")
    a = p.parse_args()

    if a.cmd == "show":
        show(ev.load_plan(a.plan), a.episodes)
        return
    if a.cmd == "subset":
        if (a.preset is None) == (a.take is None):
            raise SystemExit("subset: give --take or --preset")
        if a.preset:
            take, noises = dict(ev.PRACTICE_SUBSETS[a.preset]["take"]), ev.PRACTICE_SUBSETS[a.preset]["noises"]
        else:
            take, noises = {}, a.noise
            for t in a.take:
                tier, _, n = t.partition("=")
                if not n.isdigit():
                    raise SystemExit(f"--take {t!r}: expected tier=N")
                take[tier] = int(n)
        src = ev.load_plan(a.src)
        short = short_tasks(src, take, noises)
        if short and a.preset:
            raise SystemExit(f"{a.preset} needs more starts than plan {src['name']} has: {'; '.join(short)}")
        save(ev.subset_plan(src, a.name, take, noises), a.out)
        return
    if a.cmd == "heldout":
        ks = dict(PRESETS[a.preset])
        ks.update({k: v for k, v in (("k_new", a.k_new), ("k_a", a.k_a), ("k_ret", a.k_ret)) if v is not None})
        tiers = dict(ev.RETENTION[a.task])
        only = set(a.only_tiers or ev.SPLIT_TIERS["heldout"])
        tiers = {t: k for t, k in tiers.items() if t in only}
        a_suite, a_states = a.a_suite, ev.parse_ints(a.a_states)
        if a.a_original is not None:
            if not a.manifest:
                raise SystemExit("--a-original reads the manifest: add --manifest")
            orig = ev.manifest_layouts(ev.RETENTION[a.task]["a"], "original", n=a.a_original, manifest=a.manifest)
            if len({s for s, _ in orig}) != 1:
                raise SystemExit(f"original (a) states in several suites: {sorted({s for s, _ in orig})}")
            a_suite, a_states = orig[0][0], [x for _, x in orig]
        layouts = new_layouts(a, a.task, "heldout") if "new" in only else []
        noise_base = ev.NOISE_GROUPS[a.noise_group][0] if a.noise_base is None else a.noise_base
        plan = ev.heldout_plan(
            a.name, a.task, layouts, noise_base=noise_base, a_states=a_states, a_suite=a_suite,
            ret_states=ev.parse_ints(a.ret_states), tiers=tiers, check_seeds=not a.no_seed_check, render=render(a), **ks,
        )
        plan["params"].update(preset=a.preset, noise_group=ev.noise_group(noise_base), only_tiers=sorted(only), a_original=a.a_original,
                              layout_source={"manifest": a.manifest, "set": a.set, "groups": a.groups, "layouts": a.layouts})
        plan = ev.build_plan(plan["name"], plan["split"], plan["new_task"], plan["episodes"], plan["params"], plan["render"])
        if a.against:
            ev.check_disjoint(ev.load_plan(a.against), plan)
        save(plan, a.out)
        return
    if a.cmd == "practice":
        if a.n_new is None:  # the default pool: the first 100 usable practice layouts, unless the layouts are named
            a.n_new = 100 if not (a.subset or a.groups or a.layouts) else None
        elif a.n_new == 0:
            a.n_new = None
        anchors = [] if a.no_anchors else a.anchors
        plan = ev.practice_plan(
            a.name, a.task, new_layouts(a, a.task, "practice"), k_new=a.k_new, k_a=a.k_a, k_anchor=a.k_anchor, k=a.k,
            noise_base=a.noise_base,
            a_states=ev.parse_ints(a.a_states), anchor_tasks=anchors, anchor_states=ev.parse_ints(a.anchor_states),
            render=render(a),
        )
        save(plan, a.out)
        return


if __name__ == "__main__":
    try:
        main()
    except (ValueError, FileExistsError, FileNotFoundError) as err:
        print(f"make_plan: {err}", file=sys.stderr)
        sys.exit(1)
