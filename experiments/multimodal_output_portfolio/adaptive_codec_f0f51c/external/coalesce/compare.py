"""Drop equal proposals before committing a revision and verify original byte digests."""

import argparse
import hashlib
import json
import os
import subprocess
import time
from collections import Counter
from functools import partial
from pathlib import Path

import backward
import fit
import freeze
import learn
import media
import numpy as np
import segments
import source
import torch
from dispatch import FIELDS, deliver, header, ranked
from evidence import METHODS, ce, cluster
from native import from_words, request
from panel import GROUPS
from portfolio import FEE, MENU, SEEDS, read
from score import scoring_target
from settle import Settle
from transfer import strategies
from verify import Account, finish

from qualify_canonical import Normalize

BASE = Path(__file__).resolve().parents[1]
SHARED = BASE.parent / "content/shared"
LOCATION = {(v.mask, v.source): i for i, v in enumerate(MENU)}


def read_json(p):
    return json.loads(p.read_bytes())


class DropEqual:
    def __init__(self, normalize):
        self.normalize = normalize
        self.calls = 0
        self.edits = Counter()
        self.before = None

    def __call__(self, old, obs, letter, heads):
        self.before = old
        plan = MENU[old]
        source = list(plan.source)
        if not any(source):
            return int(old)
        root = from_words(obs[0], letter, heads[0])
        counter = {}
        for i, (s, name) in enumerate(zip(plan.source, FIELDS, strict=True)):
            if not s:
                continue
            if s not in counter:
                counter[s] = from_words(obs[s], letter, heads[s])
            new = getattr(counter[s], name)
            base = getattr(root, name)
            equal = int(np.array_equal(base, new))
            result = self.normalize(plan.mask, s, equal)
            self.calls += 1
            if result != (0 if equal else s):
                raise ValueError("HIA source decision")
            if result != s:
                self.edits[name] += 1
            source[i] = result
        return LOCATION[(plan.mask, tuple(source))]


def measure(binary, ledger, normalizer, model, stats, policy, raw, scripts, old):
    n = len(raw["script"])
    if old["n"] != 2 * n:
        raise ValueError("different sample count")
    normalize = DropEqual(normalizer)
    original = []
    current = []
    changes = 0
    cost = 0
    macs = 0
    h = hashlib.sha256()
    elapsed = []
    depth = []
    with subprocess.Popen(
        [binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as proc:
        proc.stdin.write(header(model, 2 * n))
        for i in range(2 * n):
            k = i % n
            row = media.subset(raw, slice(k, k + 1))
            letter = 0 if i < n else int(row["script"][0]) * 2 - 1
            before = time.perf_counter_ns()
            initial, cue = request(row, letter)
            account = Account(row, 6)
            normalize.before = None
            j, path, out, proof, used, _ = deliver(
                proc,
                ledger,
                6,
                initial,
                cue,
                account.read,
                stats,
                policy,
                scripts=scripts,
                normalize=normalize,
            )
            account.settle(path, j, 6)
            elapsed.append(time.perf_counter_ns() - before)
            if normalize.before is None:
                raise ValueError("no canonical offer")
            prev = normalize.before
            score = media.scores(out, scoring_target(row))[0]
            gross = score.sum() / 8 + score.min() / 2
            old_moment = np.exp(-4 * (gross - FEE[prev]))
            new_moment = np.exp(-4 * (gross - FEE[j]))
            if (
                MENU[j].mask != MENU[prev].mask
                or new_moment > old_moment
                or ((j != prev) != (new_moment < old_moment))
            ):
                raise ArithmeticError("monotonicity")
            original.append(old_moment)
            current.append(new_moment)
            depth.append(len(path))
            changes += int(j != prev)
            cost += MENU[j].cost
            macs += used
            h.update(proof)
        finish(proc)
    old_debit = old.get("debit", old.get("total_debit"))
    if (
        old_debit - cost != sum(normalize.edits.values())
        or macs != old.get("dense_mac", old.get("macs"))
        or h.hexdigest() != old.get("sha256", old.get("digest_transcript"))
        or np.bincount(depth, minlength=3).tolist() != old["grants"]
    ):
        raise ValueError("changed delivery, compute or purchase")
    result = {
        "n": 2 * n,
        "changed": changes,
        "dropped": dict(normalize.edits),
        "old_debit": old_debit,
        "debit": cost,
        "dense_mac": macs,
        "grants": sum(depth),
        "hia_normalize": normalize.calls,
        "hia_account": 4 * n + sum(depth),
        "files": 8 * n,
        "sha256": h.hexdigest(),
        "p50_p95_p99_ns": np.percentile(elapsed, [50, 95, 99]).tolist(),
    }
    return result, np.column_stack((original, current)), np.tile(raw["actor"], 2)


def run(study, legacy, build, kernel):
    torch.set_num_threads(1)
    seal = read_json(BASE / "lock_v1.json")
    freeze.verify(study, seal)
    old = read_json(BASE / "transfer_v1.json")
    ref = read_json(SHARED / "ndu_rebuild_v1.json")
    legacy_scores = read_json(BASE.parent / "content/score_v1.json")
    binary = build / "session-owner"
    if (
        not learn.sha(binary) == old["owner"] == ref["owner"]
        or ref["hia"] != old["hia_image"]
    ):
        raise ValueError("wrong native dependencies")
    gate = Settle(build / "settle-v1.so", ref["hia"])
    normalizer = Normalize(
        kernel, read_json(BASE / "coalesce/canonical_v1.json")["shared_sha256"]
    )
    data, screen = segments.load(study / "bins", "final")
    if freeze.canonical(
        read_json(BASE / "final_v1.json")["screen"]
    ) != freeze.canonical(screen):
        raise ValueError("different screen")
    rav = media.load(legacy / "rav", GROUPS["diagnostic"])
    result = {
        "owner": learn.sha(binary),
        "kernel": learn.sha(kernel),
        "account": ref["hia"],
        "runs": {},
        "ce": {},
    }
    expected = {"crema_" + name: old["ce"][name] for name in METHODS}
    expected["rav_feedback"] = ref["pooled_ce"]
    for study_name in ("crema", "rav"):
        source_file = (
            study / "training.npz"
            if study_name == "crema"
            else legacy / "content_panel.npz"
        )
        with np.load(source_file, allow_pickle=False) as f:
            stats = f["mean"], f["sd"]
        batch = {}
        for seed in SEEDS:
            key = f"supervised-{seed}"
            if study_name == "crema":
                _, model = fit.recover(study, "supervised", seed)
                law = freeze.restore_law(study, key, seal["controller"][key])
                static = seal["validation"]["supervised"]["chosen"]
                policies = dict(zip(METHODS, strategies(law, static), strict=True))
                raw, scripts = data, tuple(source.SCRIPTS.values())
                target = old["runs"][key]
            else:
                info = legacy_scores["fits"][key]
                if learn.sha(source_file) != info["panel"]:
                    raise ValueError("legacy panel")
                model = learn.restore(
                    legacy / "content_fits" / (key + ".pt"),
                    "supervised",
                    seed,
                    info["weight"],
                )
                fitdata, _, _ = read(
                    legacy / "shared_bank", "train", key, legacy_scores
                )
                law = backward.learn(fitdata)
                policies = {"feedback": partial(ranked, law)}
                raw, scripts = rav, media.SCRIPTS
                target = {"feedback": ref["models"][key]}
            for method, policy in policies.items():
                tag = study_name + "_" + method
                report, values, groups = measure(
                    binary,
                    gate,
                    normalizer,
                    model,
                    stats,
                    policy,
                    raw,
                    scripts,
                    target[method],
                )
                result["runs"][f"{tag}_{seed}"] = report
                batch.setdefault(tag, []).append((values, groups))
                print(tag, seed, report["n"], report["dropped"], flush=True)
        for tag, parts in batch.items():
            moments, actors = (np.concatenate(col) for col in zip(*parts, strict=True))
            grouped = cluster(moments, actors)
            orig, net = ce(grouped)
            if abs(orig - expected[tag]) > 1e-14 or net < orig:
                raise ValueError("baseline changed")
            result["ce"][tag] = {
                "before": orig,
                "after": net,
                "gain": net - orig,
                "better_actors": int((grouped[:, 1] < grouped[:, 0]).sum()),
                "count": len(grouped),
            }
    result["totals"] = {
        k: sum(row[k] for row in result["runs"].values())
        for k in (
            "n",
            "changed",
            "old_debit",
            "debit",
            "files",
            "hia_normalize",
            "hia_account",
            "dense_mac",
            "grants",
        )
    }
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("study", "legacy", "build", "kernel", "output"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    os.umask(0o077)
    freeze.write(a.output, run(a.study, a.legacy, a.build, a.kernel))
