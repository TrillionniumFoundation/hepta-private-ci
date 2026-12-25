"""Score registered queries and all unrelated held speakers. No query labels enter a solver."""

from pathlib import Path
from time import perf_counter as now
import json
import sys
import torch

from guarded_write import basis, Guard
from price_targets import equal, prepare, digest


def test_scores(keys, y, w):
    return int((equal(keys @ w).argmax(1) == y).sum())


@torch.no_grad()
def run(cache):
    torch.set_num_threads(1)
    w0 = cache["w0"]
    prior = cache["prior"]
    data = cache["features"]
    all_t = cache["target"]
    levels = cache["coded"]
    t0 = now()
    columns = basis(prior)
    timing = now() - t0
    out = dict(setup=cache["setup"], rank=columns.shape[1], protect=timing, records=[])
    oldkeys = {
        k: tuple(
            torch.cat([d[i] for j, d in data.items() if (j == 11) != (k == 11)])
            for i in (0, 1)
        )
        for k in data
    }
    indices = {
        (p["speaker"], r["seed"], r["shots"]): r
        for section in ("development", "official")
        for p in json.loads(Path("enroll_" + section + ".json").read_text())["speakers"]
        for r in p["records"]
    }
    offset = 0
    for item in cache["rows"]:
        key = item["k"]
        ix = item["support_idx"]
        q = item["query_idx"]
        assert not set(ix.tolist()) & set(q.tolist())
        fixed = indices[key, item["seed"], item["shots"]]
        assert fixed["support"] == digest(ix) == item["support"]
        query, labels = data[key]
        prev, older = oldkeys[key]
        tests = query[q], labels[q]
        keys = query[ix]
        seed_scores = keys @ w0
        pick = slice(offset, offset + len(ix))
        truth = all_t[pick] - seed_scores
        signals = {
            k: (a[pick] - seed_scores, b[pick] - seed_scores)
            for k, (a, b) in levels.items()
        }
        offset += len(ix)
        unchanged = test_scores(*tests, w0)
        assert unchanged == fixed["hits"]["hybrid"][0]
        summary = {
            k: v for k, v in item.items() if k not in ["support_idx", "query_idx"]
        }
        record = dict(
            **summary,
            query_n=len(q),
            older_n=len(older),
            query=unchanged,
            older=test_scores(prev, older, w0),
            cost0=float(truth.square().sum()),
            trials={},
        )
        for number, protect in [(0, columns[:, :0]), (len(prior), columns)]:
            t0 = now()
            solver = Guard(keys, protect)
            result = dict(factor=now() - t0)

            def score(name, delta, lo, hi, chosen, dt, **meta):
                drift = float((prior @ delta).abs().max())
                if number and drift > 1.0e-10:
                    raise ArithmeticError("drift")
                checks = solver.evaluate(delta, lo, hi, chosen, truth)
                w = w0 + delta
                result[name] = dict(
                    seconds=dt,
                    anchor=drift,
                    query=test_scores(*tests, w),
                    older=test_scores(prev, older, w),
                    **checks,
                    **meta,
                )

            start = now()
            ideal = solver.gain @ truth
            score("ideal", ideal, truth, truth, truth, now() - start)
            for key2, (lo, hi) in signals.items():
                start = now()
                mid = (lo + hi) * 0.5
                plain = solver.gain @ mid
                dt = now() - start
                start = now()
                update, chosen, steps, gap, skip = solver.protected(lo, hi)
                elapsed = now() - start
                score(key2 + "_mid", plain, lo, hi, chosen, dt)
                score(
                    key2 + "_safe",
                    update,
                    lo,
                    hi,
                    chosen,
                    elapsed,
                    steps=steps,
                    dual_gap=gap,
                    rejected=skip,
                )
                a = result[key2 + "_mid"]
                b = result[key2 + "_safe"]
                if (
                    b["worst"] < -1.0e-10
                    or b["gap"] > 1e-7
                    or b["worst"] < a["worst"] - 1.0e-7
                ):
                    raise ArithmeticError([key2, number, a, b])
            record["trials"][str(number)] = result
        out["records"].append(record)
        print(
            key,
            item["seed"],
            item["shots"],
            unchanged,
            *(
                r[
                    "physical12_safe"
                    if "physical12_safe" in r
                    else "conditional12_safe"
                ]["query"]
                for r in record["trials"].values()
            ),
            flush=True,
        )
    assert offset == len(all_t)
    return out


if __name__ == "__main__":
    path = Path(sys.argv[1])
    if path.suffix == ".npz":
        cache = prepare(path)
    else:
        cache = torch.load(path, map_location="cpu", weights_only=True)
    results = run(cache)
    Path("price_write.json").write_text(
        json.dumps(results, separators=(",", ":"), allow_nan=False) + "\n"
    )
