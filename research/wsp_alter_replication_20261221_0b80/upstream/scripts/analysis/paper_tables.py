#!/usr/bin/env python3
"""The paper's statistics from per-episode records (numpy / scipy only; no GPU).

Records are the JSONL exports of `python -m wsp_eval.evalrun export` (one line per episode: arm, task_key, tier,
cluster, noise, episode_seed, success, split, ...), one file per arm and plan. Every arm is paired with the reference
arm (the base policy, "v044") on the same episodes; intervals are percentile intervals of a joint cluster bootstrap
(B = 10,000; clusters are layouts for the new task and initial states for the others; one resample for all arms).
The bootstrap's random numbers are seeded by the comparison name (--name) and the task key, so the paper's numbers
need the paper's names: "pilot1/frontier" for the tables of the first new task, "task2/gs1" for the second new task
and "a10/seq" for the two-task sequence (the defaults below).

  arms      success-rate changes per arm (L: new task; R: mean of tiers a, b1, b2, c; each tier), frontier gain
            against --frontier arms (wsp_eval.frontier), and paired differences for --pair A:B
  sequence  the two-task sequence: Keep1 (first new task), Learn2 (second new task), R_orig (8 original tasks) per
            arm, and seed-merged paired differences for --pair X:Y (arms named <X>_s<seed>)

    python scripts/analysis/paper_tables.py arms --records exports/*.jsonl --arms S F0.3 F1 F3 F10 \\
        --frontier paper --pair F0.3:S --out tables/ss0.json
    python scripts/analysis/paper_tables.py sequence --ss0 seq_exports/ss0/*.jsonl --gs1 seq_exports/gs1/*.jsonl \\
        --arms Q1 Q2 Q3 Q4 Q5 --seeds s1000 s2000 --pair Q3:Q1 --pair Q4:Q1 --out tables/sequence.json

--rename OLD=NEW relabels an arm of the records (e.g. when an export was written under another arm name).
--field success_strict uses the strict success predicate when the records carry it.
This script re-implements the analysis of the paper on top of wsp_eval.stats (the statistics module used for the
paper); see the README for what was and was not re-validated against the paper's numbers.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from wsp_eval import frontier as fr  # noqa: E402
from wsp_eval import stats as st  # noqa: E402

LEVELS = (0.95, 0.975)
TIERS = ("new", "a", "b1", "b2", "c", "d")
# the sequence's retention set: 8 original tasks, equal weight (context, task key)
PSEUDO = {"libero_10_late:5": ("libero_10:5", 5)}  # libero_10 task 5 without its practice states 0-4 (45 units)
R_ORIG = {"seen": [("ss0", "libero_spatial:0"), ("gs1", "libero_goal:1"), ("gs1", "libero_10_late:5")],
          "blind": [("ss0", "libero_spatial:2"), ("ss0", "libero_spatial:3"), ("ss0", "libero_goal:7"),
                    ("ss0", "libero_goal:8"), ("gs1", "libero_goal:4")]}
LEARN_FLOOR = -10.0


def summ(pt, reps) -> dict:
    e = st.summarize(float(pt), np.asarray(reps, float), levels=LEVELS)
    (lo, hi), (lo2, hi2) = e.interval(0.95), e.interval(0.975)
    return {"est": e.est, "se": e.se, "lo": lo, "hi": hi, "lo975": lo2, "hi975": hi2}


def pct(pt, reps) -> dict:
    return summ(100.0 * pt, 100.0 * np.asarray(reps, float))


def load(paths, renames, allow_synthetic=False) -> list[dict]:
    ren = dict(x.split("=", 1) for x in renames or [])
    recs = st.load_records([str(p) for p in paths])
    return [{**r, "arm": ren.get(r["arm"], r["arm"])} for r in recs]


def fmt(d: dict) -> str:
    return f"{d['est']:+6.1f} [{d['lo']:+6.1f}, {d['hi']:+6.1f}]"


def pairs_of(specs) -> list[tuple[str, str]]:
    out = []
    for s in specs or []:
        a, _, b = s.partition(":")
        if not a or not b:
            raise SystemExit(f"--pair wants A:B, got {s!r}")
        out.append((a, b))
    return out


def cmd_arms(a) -> dict:
    recs = load(a.records, a.rename)
    frontier = list(fr.PAPER_FRONTIER) if a.frontier == ["paper"] else list(a.frontier or [])
    wanted = list(dict.fromkeys([*a.arms, *[x for x in frontier if x != a.ref], *[x for p in pairs_of(a.pair) for x in p]]))
    wanted = [x for x in wanted if x != a.ref]
    idx = st.EpisodeIndex(recs, split=a.split, field=a.field, allow_synthetic=a.allow_synthetic)
    table = idx.table(wanted, ref=a.ref, require_complete=True)
    if table.unpaired:
        raise SystemExit(f"units without a pair in the reference arm: {dict(table.unpaired)}")
    boot = st.joint_bootstrap(table, a.name, a.B)
    res = {"kind": "arms", "name": a.name, "B": a.B, "field": a.field, "ref": a.ref, "units": "pp relative to the reference arm",
           "arms": {}, "pairs": {}, "frontier_arms": frontier}
    have = {t for t in TIERS if table.tier_tasks(t)}
    for arm in a.arms:
        row = {"L": pct(*boot.learning(arm)), "R": pct(*boot.retention(arm))}
        row.update({t: pct(*boot.tier(arm, t)) for t in TIERS if t in have and t != "new"})
        row["success_rate"] = {table.tier_of[t]: idx.rate(arm, t)[0] * 100.0 for t in table.tasks}
        if frontier:
            g = fr.frontier_gain(boot, arm, frontier, levels=LEVELS)
            (lo, hi), (lo2, hi2) = g["gain"].interval(0.95), g["gain"].interval(0.975)
            row["frontier_gain"] = {"est": g["gain"].est, "se": g["gain"].se, "lo": lo, "hi": hi, "lo975": lo2, "hi975": hi2,
                                    "frontier_at_L": g["frontier_at_L"], "active": g["active"],
                                    "frac_L_above_Lmax": g["frac_L_above_Lmax"]}
        res["arms"][arm] = row
    for x, y in pairs_of(a.pair):
        (lx, rx), (ly, ry) = boot.learning(x), boot.learning(y)
        (px, qx), (py, qy) = boot.retention(x), boot.retention(y)
        res["pairs"][f"{x}-{y}"] = {"L": pct(lx - ly, rx - ry), "R": pct(px - py, qx - qy)}
    res["success_rate_ref"] = {table.tier_of[t]: idx.rate(a.ref, t)[0] * 100.0 for t in table.tasks}
    print(f"{'arm':<22}{'L (new task)':>26}{'R (a, b1, b2, c)':>26}" + (f"{'frontier gain':>26}" if frontier else ""))
    for arm, row in res["arms"].items():
        print(f"{arm:<22}{fmt(row['L']):>26}{fmt(row['R']):>26}" + (f"{fmt(row['frontier_gain']):>26}" if frontier else ""))
    for k, d in res["pairs"].items():
        print(f"{k:<22}{fmt(d['L']):>26}{fmt(d['R']):>26}")
    return res


def cmd_sequence(a) -> dict:
    recs = {"ss0": load(a.ss0, a.rename), "gs1": load(a.gs1, a.rename)}
    for pt, (base, lo) in PSEUDO.items():
        recs["gs1"] += [{**r, "task_key": pt, "tier": "anchor"} for r in list(recs["gs1"])
                        if r["task_key"] == base and int(r["episode_seed"]) >= lo]
    arms = [f"{q}_{s}" for s in a.seeds for q in a.arms]
    boots = {}
    for ctx in recs:
        idx = st.EpisodeIndex(recs[ctx], split=a.split, field=a.field, allow_synthetic=a.allow_synthetic)
        boots[ctx] = st.joint_bootstrap(idx.table(arms, ref=a.ref), a.name, B=a.B)

    def task(ctx, t, arm):
        bt = boots[ctx]
        j = bt.table.col(arm)
        return 100.0 * float(bt.point[t][j]), 100.0 * bt.reps[t][:, j]

    def tier_task(ctx, tier):
        (t,) = [x for x in boots[ctx].table.tasks if boots[ctx].table.tier_of[x] == tier]
        return t

    def mean(items, arm):
        vals = [task(c, t, arm) for c, t in items]
        return float(np.mean([v[0] for v in vals])), np.mean([v[1] for v in vals], axis=0)

    Q = {arm: {"Keep1": task("ss0", tier_task("ss0", "new"), arm), "Learn2": task("gs1", tier_task("gs1", "new"), arm),
               "R_orig": mean(R_ORIG["seen"] + R_ORIG["blind"], arm), "R_seen": mean(R_ORIG["seen"], arm),
               "R_blind": mean(R_ORIG["blind"], arm)} for arm in arms}
    res = {"kind": "sequence", "name": a.name, "B": a.B, "field": a.field, "ref": a.ref, "units": "pp relative to the reference arm",
           "arms": {arm: {k: summ(*v) for k, v in Q[arm].items()} for arm in arms}, "merged_arms": {}, "pairs": {}}
    for q in a.arms:
        res["merged_arms"][q] = {k: summ(np.mean([Q[f"{q}_{s}"][k][0] for s in a.seeds]),
                                         np.mean([Q[f"{q}_{s}"][k][1] for s in a.seeds], axis=0)) for k in Q[arms[0]]}
    for x, y in pairs_of(a.pair):
        d = {k: summ(float(np.mean([Q[f"{x}_{s}"][k][0] - Q[f"{y}_{s}"][k][0] for s in a.seeds])),
                     np.mean([Q[f"{x}_{s}"][k][1] - Q[f"{y}_{s}"][k][1] for s in a.seeds], axis=0)) for k in Q[arms[0]]}
        k_, r_, l_ = (round(d[q]["lo"], 9) for q in ("Keep1", "R_orig", "Learn2"))
        d["better"] = bool(k_ > 0 and r_ > 0 and l_ > LEARN_FLOOR)  # X better than Y: Keep1 and R_orig up, Learn2 within 10 pp
        res["pairs"][f"{x}-{y}"] = d
    print(f"{'arm (seeds merged)':<22}{'Keep1':>26}{'Learn2':>26}{'R_orig':>26}")
    for q, m in res["merged_arms"].items():
        print(f"{q:<22}{fmt(m['Keep1']):>26}{fmt(m['Learn2']):>26}{fmt(m['R_orig']):>26}")
    for k, d in res["pairs"].items():
        print(f"{k:<22}{fmt(d['Keep1']):>26}{fmt(d['Learn2']):>26}{fmt(d['R_orig']):>26}  better: {d['better']}")
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("arms", "sequence"):
        p = sub.add_parser(name)
        p.add_argument("--arms", nargs="+", required=True)
        p.add_argument("--pair", action="append", help="A:B, the paired difference A - B (repeatable)")
        p.add_argument("--rename", action="append", help="OLD=NEW arm label (repeatable)")
        p.add_argument("--ref", default=st.REF)
        p.add_argument("--split", default="heldout")
        p.add_argument("--field", default="success")
        p.add_argument("--B", type=int, default=10_000)
        p.add_argument("--allow-synthetic", action="store_true", help="accept records flagged fake / synthetic (tests)")
        p.add_argument("--out", type=Path, help="write the full result as JSON (not overwritten)")
        if name == "arms":
            p.add_argument("--records", nargs="+", required=True)
            p.add_argument("--frontier", nargs="+", help='reference arms of the frontier, or "paper" for the 18 points')
            p.add_argument("--name", default="pilot1/frontier")
        else:
            p.add_argument("--ss0", nargs="+", required=True, help="exports on the first new task's held-out plan")
            p.add_argument("--gs1", nargs="+", required=True, help="exports on the second new task's held-out plan")
            p.add_argument("--seeds", nargs="+", default=["s1000", "s2000"])
            p.add_argument("--name", default="a10/seq")
    a = ap.parse_args(argv)
    if a.out and a.out.exists():
        raise SystemExit(f"{a.out} exists: not overwritten")
    res = cmd_arms(a) if a.cmd == "arms" else cmd_sequence(a)
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(st.to_jsonable(res), indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
