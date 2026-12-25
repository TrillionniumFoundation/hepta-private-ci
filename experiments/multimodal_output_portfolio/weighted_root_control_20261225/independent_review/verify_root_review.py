"""Independent artifact review; does not rerun the full QVI qualification.

Checks source/result identities, the retained raw SGD proposals, and the
external net CE integral in Decimal arithmetic directly from exported paths.
The latter conditions on the exported binary64 terminal values and log masses;
it is not an outward-rounded proof about exact physical dynamics.
"""
from argparse import ArgumentParser
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import numpy as np

SOURCE_SHA256 = "94708180c32015a1358dcf739fcb205d631cb43662d8f0608813dc1eb97ae0a8"
QUALIFICATION_SHA256 = "4d9c109a0792b07ddb67f1a780c8fa35bea8c5532b3928e02d342041a1d2de29"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def review(package):
    manifest_path = package / "SOURCE_MANIFEST.json"
    assert digest(manifest_path) == SOURCE_SHA256
    source = json.loads(manifest_path.read_text())
    for name, record in source["execution_files"].items():
        path = package / name
        assert path.stat().st_size == record["bytes"]
        assert digest(path) == record["sha256"]
    for name, expected in source["reference_files"].items():
        assert digest(package / name) == expected
    result_dir = package / "results/local_public_synthetic_v1"
    assert digest(result_dir / "QUALIFICATION.json") == QUALIFICATION_SHA256
    result_manifest = json.loads((result_dir / "RESULT_MANIFEST.json").read_text())
    for name, record in result_manifest.items():
        path = result_dir / name
        assert path.stat().st_size == record["bytes"]
        assert digest(path) == record["sha256"]
    qualification = json.loads((result_dir / "QUALIFICATION.json").read_text())
    assert qualification["passed"] is True
    assert qualification["source_identity"] == qualification["source_identity_after"]
    assert qualification["source_identity"]["manifest_sha256"] == SOURCE_SHA256
    trial = json.loads((result_dir / "TRAINING_TRIAL.json").read_text())
    assert trial == qualification["training_trial"]
    assert trial["law_parameters_optimized"] is False
    assert tuple(trial["steps"]) == (.001, .01, .1)
    assert trial["full_anchor_vjp_calls"] == 1
    paths = json.loads((result_dir / "PATH_LAWS.json").read_text())
    ce_checks = {}
    with localcontext() as context:
        context.prec = 90
        for name, rows in paths.items():
            contexts = sorted({row["context"] for row in rows})
            assert contexts == [0, 1] and len(rows) == 42
            moment = Decimal(0)
            for request in contexts:
                cohort = [row for row in rows if row["context"] == request]
                assert len(cohort) == 21
                assert len({json.dumps(row["path"]) for row in cohort}) == 21
                for row in cohort:
                    assert row["depth"] == len(row["path"])
                    assert row["work_units"] == 4 + 18 * row["depth"]
                    assert row["work_units"] <= 40
                    gross = Decimal.from_float(row["original_terminal_ce"])
                    cost = Decimal.from_float(.0005) * row["work_units"]
                    log_mass = Decimal.from_float(row["log_mass"])
                    moment += (log_mass - Decimal(4) * (gross - cost)).exp()
            ce = -(moment / len(contexts)).ln() / 4
            if name == "baseline":
                stated = trial["baseline"]["external_net_ce"]
            else:
                index = int(name.split("_")[1])
                stated = trial["candidate_records"][index]["external_net_ce"]
            error = abs(ce - Decimal.from_float(stated))
            assert error < Decimal("2e-13")
            ce_checks[name] = {
                "decimal90_external_net_ce": str(ce),
                "stated_binary64_ce": stated,
                "absolute_difference": float(error),
                "complete_path_count": len(rows),
                "maximum_path_work": max(row["work_units"] for row in rows),
            }
        baseline = Decimal(ce_checks["baseline"]["decimal90_external_net_ce"])
        for name, row in ce_checks.items():
            gain = Decimal(row["decimal90_external_net_ce"]) - baseline
            row["decimal90_gain_vs_baseline"] = str(gain)
            if name != "baseline":
                assert gain > Decimal("1e-10")
    with np.load(result_dir / "RETAINED_ARRAYS.npz", allow_pickle=False) as arrays:
        update_checks = []
        assert len(trial["optimized_blocks"]) == 9
        for record in trial["candidate_records"]:
            index, step = record["index"], record["raw_sgd_step"]
            checks = {}
            for key in trial["optimized_blocks"]:
                anchor = arrays["baseline_parameter_" + key]
                gradient = arrays["anchor_gradient_" + key]
                candidate = arrays[f"candidate_{index}_parameter_{key}"]
                expected = anchor - step * gradient
                assert np.array_equal(expected, candidate)
                checks[key] = float(np.max(np.abs(expected - candidate)))
            update_checks.append({"index": index, "raw_step": step,
                                  "maximum_absolute_difference_by_block": checks})
    eligible = [row for row in trial["candidate_records"] if row["eligible"]]
    for row in trial["candidate_records"]:
        actual_eligible = (row["success"]
            and row["recursive_ndu"] > trial["baseline"]["recursive_ndu"] + 1e-10
            and row["external_net_ce"] >= trial["baseline"]["external_net_ce"] + 1e-10)
        assert row["eligible"] == actual_eligible
    chosen = min(eligible, key=lambda row: (-row["recursive_ndu"], row["index"]))
    assert trial["selected"] == f"candidate_{chosen['index']}"
    return {
        "reviewer": "math_research",
        "passed": True,
        "profile": qualification["profile"],
        "source_manifest_sha256": SOURCE_SHA256,
        "qualification_sha256": QUALIFICATION_SHA256,
        "result_manifest_sha256": digest(result_dir / "RESULT_MANIFEST.json"),
        "checked_execution_files": len(source["execution_files"]),
        "checked_reference_files": len(source["reference_files"]),
        "checked_result_files": len(result_manifest),
        "source_and_results_rehashed_independently": True,
        "full_physics_or_finite_difference_qualification_rerun_by_reviewer": False,
        "independent_decimal90_exported_path_checks": ce_checks,
        "retained_same_anchor_raw_sgd_checks": update_checks,
        "selected_candidate_recomputed": trial["selected"],
        "reported_qualification": {
            "gradient_comparisons": qualification["gradient_checks"]["count"],
            "maximum_scaled_gradient_error": qualification["gradient_checks"]["maximum_scaled_error"],
            "negative_controls": len(qualification["gradient_checks"]["negative_controls"]),
            "lazy_executions": qualification["runtime_routes"]["executions"],
            "lazy_maximum_state_or_head_error": qualification["runtime_routes"]["maximum_state_or_head_error"],
            "admission_rejections": qualification["admission"]["rejected_count"],
            "billed_failed_attempts": len(qualification["billed_failed_attempts"]),
        },
        "source_review_findings": [
            "Conditional weighted implicit backups occur within each action before the floor-policy entropic action mixture and the final context CE.",
            "Current refinement fees, terminal fees, and initialization fees are charged at their declared separate locations; no flat total-cost subtraction is duplicated inside the recursive NDU.",
            "The complete loss VJP includes actor score and actor input, endogenous preference input, fixed innovation-law input, child state carry, initial active deposition, encoder and original terminal law/copy input chains.",
            "The original nine model blocks alone are proposed for optimization. Target-law and executed innovation-law parameters remain fixed; input derivatives are retained.",
            "Lazy runtime samples the actor before evaluating only the selected innovation kernel and physical branch. Encoding and head computation are charged before attempted work, including observed overflow failures.",
            "Physical flat CE is a distinct external task constraint/diagnostic. The accepted proposal is still selected by recursive NDU among the predeclared eligible candidates.",
        ],
        "limits": [
            "The independent Decimal calculation conditions on exported binary64 terminal CE values and log path masses; it does not recompute the entire physical dynamics in real arithmetic.",
            "Neither Decimal precision nor the 1e-10 selection margin is an outward-rounded machine-coverage guarantee.",
            "The qualification uses two public synthetic contexts and an explicitly executed synthetic innovation law. It is not a natural-media, holdout-population, or learned external-feedback result.",
            "A correct full-root derivative and local improving proposals do not prove a shared-neural-parameter global optimum.",
            "The floor Bellman theorem optimizes only the fixed-model full-visible-state policy closure; it does not solve the separate complete-policy external CE constraint.",
        ],
    }


def main():
    parser = ArgumentParser()
    parser.add_argument("--package", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = review(args.package)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"],
                      "receipt_sha256": digest(args.output),
                      "source_manifest_sha256": result["source_manifest_sha256"]}))


if __name__ == "__main__":
    main()
