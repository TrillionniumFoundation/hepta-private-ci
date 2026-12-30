"""Post-diagnostic projection and delayed-feedback cross-check of trace804.

The original results stay frozen. This experiment tests whether a projection
can avoid introducing new misses at *both* decision prices.
"""
import argparse
import json
import math
from pathlib import Path
import hashlib

import trace804 as bench


def project(p, reference):
    # Binary64 interior guard exceeds rounding error in four terms and one normalization.
    margin = 2. ** -44
    lo, hi = margin, 1 - margin
    for cost, threshold in ((1, .5), (5, 5 / 6)):
        if bench.alarm(reference, cost):
            hi = min(hi, threshold - margin)
        else:
            lo = max(lo, threshold + margin)
    bench.require(lo <= hi, "inconsistent thresholds")
    return min(hi, max(lo, p))


def match(p, reference):
    return all(bench.alarm(p, c) == bench.alarm(reference, c) for c in (1, 5))


def alternate(row, columns, protect):
    """Construct a second event queue. Predict *before* admitting same-second labels."""
    timeline = []
    for record in row["history"] + row["targets"]:
        timeline.append((record["updated_at"], 1, record["id"], record))
    for record in row["targets"]:
        timeline.append((record["created_at"], 0, record["id"], record))
    history, queue, lanes, out = [], {}, [], []
    changed = 0
    for _, kind, i, record in sorted(timeline):
        if kind == 0:
            prefix = int("".join(str(x) for x in history[-8:]), 2)
            free = next((j for j, lane in enumerate(lanes) if lane["free"]), len(lanes))
            if free == len(lanes):
                lanes.append(dict(free=True, likelihood=[1.] * 4, loss=0.))
            lane = lanes[free]
            lane["free"] = False
            ps = [float(columns[k][prefix]) for k in bench.EXPERTS]
            if protect:
                projected = [project(p, ps[1]) for p in ps]
                changed += sum(x != y for x, y in zip(ps, projected))
                ps = projected
            weights = lane["likelihood"]
            pred = math.fsum(w * v for w, v in zip(weights, ps)) / math.fsum(weights)
            if protect:
                bench.require(match(pred, ps[1]), "projection drift")
            queue[i] = (lane, ps, pred)
            out.append(pred)
        else:
            y = bench.label(record)
            history.append(y)
            if i in queue:
                lane, ps, prob = queue.pop(i)
                lane["loss"] += bench.nll(prob, y)
                for j, p in enumerate(ps):
                    lane["likelihood"][j] *= p if y else 1 - p
                lane["free"] = True
    bench.require(not queue and all(x["free"] for x in lanes), "pending outcome")
    errors = [abs(x["loss"] + math.log(math.fsum(x["likelihood"]) / 4)) for x in lanes]
    bench.require(max(errors) < 1e-11, "Bayesian joint likelihood identity")
    return out, changed, max(errors)


def run(root):
    original = json.loads((bench.HERE / "TRACE804_RESULTS.json").read_text())
    bench.require(bench.digest(Path(bench.__file__).read_bytes()) == original["sources"]["script"],
                  "original experiment changed")
    panel = json.loads(bench.pinned(root / "INPUT.json", bench.PANEL))
    columns, hia = bench.programmed()
    columns.update(bench.controls(root))
    bank = [columns[k] for k in bench.EXPERTS]
    all_ok = [match(project(p, row[1]), row[1]) for row in zip(*bank) for p in row]
    bench.require(all(all_ok), "reference disagreement")
    rows, changes, delta, proof_error = [], 0, 0., 0.
    audit = hashlib.sha256()
    for row in panel:
        if not row["targets"]:
            continue
        old, _, _, _ = bench.replay(row, columns, audit)
        independent, _, err0 = alternate(row, columns, False)
        new, count, err1 = alternate(row, columns, True)
        proof_error = max(proof_error, err0, err1)
        changes += count
        for (p, _), other, adjusted in zip(old, independent, new, strict=True):
            delta = max(delta, abs(other - p["online"]))
            p["original_online"] = p["online"]
            p["online"] = adjusted
        rows.append(old)
    bench.require(delta < 1e-12 and audit.hexdigest() == original["online_prediction_sha256"],
                  "event queue cross-check")
    metrics, diagnostics = bench.summarize(rows)
    return {"status": "posthoc, same 804 targets, no deployment",
            "script": bench.digest(Path(__file__).read_bytes()),
            "original_script": original["sources"]["script"],
            "separate_event_queue_max_abs": delta,
            "log_mixture_identity_max_abs": proof_error, "HIA": hia,
            "expert_predictions_moved": changes, "prefix_expert_checks": len(all_ok),
            "projection": metrics["online"], "inherited_diagnostics": diagnostics,
            "versus": {k: metrics[k]["online_minus_this"]
                       for k in ("original_online", "four", "without_renewal")}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    print(json.dumps(run(parser.parse_args().root), indent=2, allow_nan=False, sort_keys=True))
