"""Recompute fixed-readout timing comparisons from an immutable Git source."""

import argparse
import hashlib
import json
from pathlib import Path
import statistics
import subprocess


SOURCE_COMMIT = "179744d7162a99509504be3cf490b7bb064a10fb"
SOURCE_PATH = "qualification/wsp_conditional_20261213/results/matched_native.json"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    root = Path(__file__).resolve().parents[3]
    raw = subprocess.check_output(
        ["git", "show", f"{SOURCE_COMMIT}:{SOURCE_PATH}"], cwd=root
    )
    data = json.loads(raw)
    direct = data["methods"]["dual"]
    iterative = data["methods"]["accelerated"]
    td, ti = direct["ns"], iterative["ns"]
    checks = {
        "fifteen_paired_blocks": len(td) == len(ti) == data["rounds"] == 15,
        "reported_medians_reproduce": (
            statistics.median(td) == direct["median_ns"]
            and statistics.median(ti) == iterative["median_ns"]
        ),
        "same_selected_float32_weights": (
            direct["selected"] == iterative["selected"]
            and iterative["different_words_vs_dual"] == 0
            and iterative["effective_l2_vs_dual"] == 0
        ),
        "same_objective_and_validation": (
            direct["objective"] == iterative["objective"]
            and direct["f"] == iterative["f"]
        ),
        "both_reject_and_restore": all(
            m["restored"] and m["reject_hist"] == 63 and m["reject_source"] == 9
            for m in (direct, iterative)
        ),
    }
    result = {
        "schema": "hepta.hcsn.wsp_r17_recheck.v1",
        "status": "pass" if all(checks.values()) else "fail",
        "source": {
            "commit": SOURCE_COMMIT,
            "path": SOURCE_PATH,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw),
        },
        "checks": checks,
        "direct_median_ns": statistics.median(td),
        "iterative_median_ns": statistics.median(ti),
        "median_paired_iterative_over_direct": statistics.median(
            b / a for a, b in zip(td, ti)
        ),
        "ratio_of_medians_iterative_over_direct": (
            statistics.median(ti) / statistics.median(td)
        ),
        "blocks_direct_faster": sum(a < b for a, b in zip(td, ti)),
        "selected_float32_sha256": direct["selected"],
        "validation": direct["f"],
        "scope": {
            "historical_measurements_recomputed_not_rerun": True,
            "timing": data["timing"],
            "frozen_features": True,
            "full_network_training": False,
            "task_utility_accepted": False,
            "feature_acquisition_and_compilation_included": False,
            "failed_candidates_restored": True,
        },
    }
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
