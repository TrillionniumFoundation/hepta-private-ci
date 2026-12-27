"""Read aggregate receipts only. This does not recompute private media or model digests."""
import json
import math
from pathlib import Path
import sys


def check(receipts, results):
    def read(path, name):
        return json.loads((path/(name+".json")).read_bytes())

    probe, early, late, live = [read(receipts, name) for name in ("probe", "early", "late", "live")]
    deltas = read(receipts, "deltas")
    joint, split, delivery = [read(results, name) for name in ("joint", "split", "delivery")]
    assert delivery["training_seed"] == 19931
    assert live["pins"] == [joint["training"]["19931-fixed"]["sha"],
                            split["artifacts"]["19931"], delivery["plan_sha256"]]
    assert late["plan_sha256"] == live["pins"][2]
    assert all(x["threads"] == 1 and x["torch"] == live["torch"] for x in (probe, early, late, live))
    assert [x["mode"] for x in (probe, early, late)] == ["probe", "early", "late"]
    assert probe["weights"] == early["weights"] == late["weights"]
    stats = {}
    for key, n in (("external", 128), ("replica", 256)):
        observed = live[key]
        ref = delivery[key]["learned"]
        assert observed["files"] == ref["files"] == 4*n
        assert len(observed["stages"]) == 2
        for i, (log, seconds, count) in enumerate(((early, 1., n), (late, 1.5, n//2))):
            row = f"{key}_{seconds}"
            assert probe["rows"][row]["rows"] == probe["rows"][row]["top_matches"] == 1
            stage = observed["stages"][i]
            assert stage["seconds"] == seconds and stage["elapsed"] > 0
            report = log["rows"][row]
            assert stage["calls"] == report["rows"] == report["top_matches"] == count
            assert 0 <= report["mean_linf"] <= report["max_error"] < 1.e-4
            assert math.isclose(sum(report["sum_sec"][:4]), report["sum_sec"][4], abs_tol=1.e-8)
            assert len(report["p95_ms"]) == 5 and min(report["p95_ms"]) > 0
        assert observed["changed_routes"] == 0
        files = deltas[key]
        assert files["sha256_checked"] == [ref["bundle_sha256"], observed["bundle_sha256"]]
        assert files["sample_count"] == 1024*n
        wavs, differences = (19, 49) if key == "external" else (45, 115)
        assert observed["changed_output_rows"] == files["byte_changed_files"] == [0, wavs, 0, 0]
        assert files["changed_samples"] == differences and files["max_abs_pcm"] == 1
        assert observed["correct"] == ref["correct"]
        assert len(observed["rmse"]) == len(ref["rmse"]) == 4
        delta = abs(observed["sampled_loss"] - ref["sampled_loss"])
        diff = max(abs(a-b) for a, b in zip(observed["rmse"], ref["rmse"], strict=True))
        assert max(delta, diff) < 1.e-9
        stats[key] = dict(routes=n, files=4*n, changed=observed["changed_output_rows"],
                          changed_samples=differences, loss_change=delta, max_rmse_change=diff,
                          same_bundle=observed["bundle_sha256"] == ref["bundle_sha256"])
    return stats


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    here = Path(__file__).resolve().parent
    reference = Path(sys.argv[1]) if len(sys.argv) > 1 else here.parent/"results"
    print(json.dumps(check(here, reference), allow_nan=False))
