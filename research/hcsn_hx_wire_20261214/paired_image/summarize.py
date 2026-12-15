"""Read and validate the returned aggregate record before comparing methods."""
from collections import defaultdict
import json
from pathlib import Path
import sys

import numpy as np
import metrics
from corpus import REVISION, SHARDS

BP = ["hx", "linear", "leak", "no_call", "no_panic", "attention"]
CCA = ["hx", "linear", "leak", "attention"]


def validate(out):
    if "failure" in out:
        raise ValueError(f"{out['failure']} {out.get('message', '')}")
    meta = out["data"]
    n, m = meta["n"]
    if (not meta["sha_verified"] or meta["revision"] != REVISION or
            meta["bytes"] != sum(size for _, size, _ in SHARDS) or meta["raw_n"] != [3000, 1000]
            or not 0 < n <= 3000 or not 10 <= m <= 1000 or meta["cross_exact"] != 0):
        raise ValueError("invalid partition or source")
    if not (0 <= out["tangent_err"] <= 1e-8 and out["epochs"] == 20 and
            out["batch"] == 192 and out["seeds"] == [13, 41, 97]):
        raise ValueError("unexpected gradient result, schedule or seeds")
    np.testing.assert_allclose(out["chance_pct"], np.array(metrics.chance(m)) * 100, atol=1e-6)
    groups = defaultdict(list)
    for run, kinds in (("bp", BP), ("cca", CCA)):
        pairs = {(model, seed) for model in kinds for seed in out["seeds"]}
        for row in out[run]:
            mode, seed, size, sec, mem, objective, r = row[:7]
            need_reverse = run == "bp" and mode in ("hx", "attention")
            if (mode, seed) not in pairs or len(row) != (10 if need_reverse else 8 if run == "bp" else 7):
                raise ValueError("missing, duplicate or inconsistent run")
            pairs.remove((mode, seed))
            if not (np.isfinite([size, sec, mem, objective]).all() and min(size, sec, mem) > 0):
                raise ValueError("invalid timing or fit")
            for values in [r, *row[8:]]:
                a = np.array(values, dtype=float)
                if (a.shape != (6,) or not ((0 <= a) & (a <= 100)).all()
                        or np.any(np.diff(a.reshape(2, 3), axis=1) < 0)):
                    raise ValueError("invalid recall")
            if run == "bp":
                if mode == "attention":
                    if row[7] != [None, None]:
                        raise ValueError("attention has no downcrossing measure")
                elif len(row[7]) != 2 or not all(0 <= q <= 1 for q in row[7]):
                    raise ValueError("invalid crossing rate")
            groups[run + "/" + mode].append(row)
        if pairs or len({row[2] for row in out[run]}) != 1:
            raise ValueError("missing runs or unmatched parameter counts")
    for key, group in groups.items():
        group.sort(key=lambda row: row[1])
        if key != "bp/hx":
            mean, lower, upper = out["paired_mR_pp_hx_bp_minus"][key]
            diff = np.mean([r[6] for r in groups["bp/hx"]]) - np.mean([r[6] for r in group])
            if not (np.isfinite([mean, lower, upper]).all() and
                    abs(diff - mean) < .00003 and lower <= upper):
                raise ValueError("inconsistent paired estimate")
    return groups


def render(out):
    groups = validate(out)
    print(f"训练、测试图数 {out['data']['n']}，设备 {out['device']}，种子 {out['seeds']}")
    print("| 方案 | 图找句 R@1/5/10 % | 句找图 R@1/5/10 % | mR % | 中位训练秒 | BP-HX 减该组 mR 百分点及区间 |")
    print("| --- | --- | --- | ---: | ---: | --- |")
    def fields(x):
        return " / ".join(f"{a:.3f}" for a in x)
    chance = np.array(out["chance_pct"])
    print(f"| 随机 | {fields(chance[:3])} | {fields(chance[3:])} | {chance.mean():.3f} | — | — |")
    for label in ["bp/" + name for name in BP] + ["cca/" + name for name in CCA]:
        rows = groups[label]
        r = np.mean([row[6] for row in rows], axis=0)
        sec = np.median([row[3] for row in rows])
        bounds = "—"
        if label != "bp/hx":
            mean, low, high = out["paired_mR_pp_hx_bp_minus"][label]
            bounds = f"{mean:+.3f} [{low:+.3f}, {high:+.3f}]"
        print(f"| {label} | {fields(r[:3])} | {fields(r[3:])} | {r.mean():.3f} | {sec:.3f} | {bounds} |")
    for label in ("bp/hx", "bp/attention"):
        rows = groups[label]
        seq = [np.mean([row[i] for row in rows]) for i in (6, 8, 9)]
        print(f"{label} 原序、只反转图像扫描、只反转词序的 mR % 为 {fields(seq)}")
    down = 100 * np.mean([row[7] for row in groups["bp/hx"]], axis=0)
    print(f"BP-HX 图像、文本的有效单元步下穿率 % 为 {fields(down)}")


if __name__ == "__main__":
    render(json.loads(Path(sys.argv[1]).read_text(encoding="utf8")))
