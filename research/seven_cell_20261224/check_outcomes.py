"""Check both native record sets, reproduce public CPU observations and summarize contrasts."""
import argparse
import gzip
import json
import math
from pathlib import Path

import panel
import views
from verify_records import HERE, negatives, verify


def native():
    results = {}
    for path in (HERE, HERE / "after_worker"):
        summaries = {}
        for stem in ("dual_parent", "series"):
            with gzip.open(path / (stem + ".json.gz")) as f:
                record = json.load(f)
            outcome = verify(record, stem == "series")
            if stem == "series":
                outcome["negative_controls"] = negatives(record)
            if path != HERE:
                outcome["duration_ns"] = record["duration_ns"]
                if record["exe_sha256"] != "a62e309816ade4c8679ec087c3443e07b6936dc124f6f55b1e3a3704bd041726":
                    raise ValueError("different live example")
            summaries[stem] = outcome
        results[path.name] = summaries
    return results


def transfer():
    gpu = json.loads((HERE / "panel.json").read_text())
    cpu = panel.panel(None)
    if cpu != {k:gpu[k] for k in cpu}:
        raise ValueError("different CPU and GPU panel")
    rows = list(cpu["rows"].values())
    n = len(rows)
    means = {name:sum(r["mse"][name] for r in rows)/n for name in panel.METHODS}
    diffs = [row["comparisons"]["contextual_over_validation"] for row in rows]
    gap = sum(v["loss_saved"] for v in diffs)/n
    error = math.sqrt(sum(v["paired_se"]**2 for v in diffs))/n
    return {"means":means, "delta":gap, "paired_se":error, "nominal_95":[gap-1.96*error,gap+1.96*error],
            "passes":gap > 1.96*error and all(v["loss_saved"] >= 0 for v in diffs),
            "cpu_matches_device":True}


def images(lib):
    stored = json.loads((HERE/"views_cpu.json").read_bytes())
    if stored != views.run(library=lib):
        raise ValueError("image reproduction mismatch")
    result = stored["results"][1]
    gap, error = result["delta"], result["paired_se"]
    n = stored["records"]
    bill = result["price_units"]
    delta_calls = result["queries"][-2] - result["queries"][-1]
    score_diff = result["sum_loss_units"][-2]-result["sum_loss_units"][-1]
    # Post hoc price at which these two *fixed* sets of actions tie.
    equal = (bill*delta_calls-score_diff)/delta_calls if delta_calls else None
    paired, se = result["view_delta"], error
    return {"delta":gap, "paired_se":se, "nominal_95":[gap-1.96*se,gap+1.96*se],
            "passes":result["passes_at_this_price"], "view_delta":paired,
            "avoided":delta_calls, "total_decisions":n, "bill_saving_units":delta_calls*bill,
            "unpriced_loss_increase_units":bill*delta_calls-score_diff,
            "break_even_units_frozen_actions_posthoc":equal,
            "native_updates":stored["native_checks"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("lib",type=Path)
    args = parser.parse_args()
    print(json.dumps({"captures":native(), "panel":transfer(), "images":images(args.lib)},
                     indent=2, sort_keys=True))
