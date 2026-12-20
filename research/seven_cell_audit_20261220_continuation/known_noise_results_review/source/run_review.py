"""Read-only independent review after root authorizes a fully sealed study."""

import argparse
import json
import sys
import time
import traceback
from pathlib import Path

import review_evaluation
import review_fit
from review_io import check_files, pinned, read, sha
from review_math import require

PROTOCOL_PIN = "24862179ffe42f080af75df64678b1b43f0b7836d966d7e071d56cfb31c79dd7"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", required=True, type=Path)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--source-pin", required=True)
    parser.add_argument("--fit-pin", required=True)
    parser.add_argument("--result-pin", required=True)
    parser.add_argument("--artifact-pin", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--authorized-completed-study", action="store_true")
    args = parser.parse_args()
    require(
        args.authorized_completed_study, "root must authorize completed sealed study"
    )
    root, output = args.study.resolve(), args.output.resolve()
    require(output != root and root not in output.parents, "review outside evidence")
    output.mkdir(parents=True, exist_ok=False)
    started_wall, started_cpu = time.perf_counter_ns(), time.process_time_ns()
    cost = {}
    own_source = {p.name: sha(p) for p in Path(__file__).resolve().parent.glob("*.py")}
    tracked = {
        "source_manifest": root / "SOURCE_MANIFEST.json",
        "fit_seal": root / "FIT_SEAL.json",
        "result": root / "RESULT.json",
        "artifacts": root / "ARTIFACT_MANIFEST.json",
    }
    before_hashes = {key: sha(path) for key, path in tracked.items()}
    report = {
        "status": "FAIL",
        "scope": "offline arithmetic, full panels, model identity and recorded cost only",
        "new_native_calls": 0,
        "new_independent_samples": 0,
        "producer_functions_imported": False,
        "argv": sys.argv,
        "review_source_files": own_source,
        "external_pins": {
            "source": args.source_pin,
            "fit": args.fit_pin,
            "result": args.result_pin,
            "artifacts": args.artifact_pin,
        },
    }
    try:
        manifest = pinned(root / "SOURCE_MANIFEST.json", args.source_pin)
        for name, row in manifest["files"].items():
            path = args.source_root / name
            require(
                path.stat().st_size == row["bytes"] and sha(path) == row["sha256"],
                "frozen source closure",
            )
        require(len(manifest["files"]) == 17, "17-file source closure")
        protocol = pinned(root / "PROTOCOL.json", PROTOCOL_PIN)
        seal = pinned(root / "FIT_SEAL.json", args.fit_pin)
        result = pinned(root / "RESULT.json", args.result_pin)
        artifacts = pinned(root / "ARTIFACT_MANIFEST.json", args.artifact_pin)
        check_files(root, artifacts["files"])
        require(
            seal["source_pin"] == result["source_pin"] == args.source_pin
            and result["external_fit_pin"] == args.fit_pin
            and result["status"] == artifacts["stage_status"] == "PASS",
            "stage identity",
        )
        require(
            seal["case_count"] == 32
            and seal["statistical_units"] == 8
            and seal["heldout_generated"] is False,
            "fixed complete fit barrier",
        )
        check_files(root, seal["cases"] + seal["seed_run_receipts"] + [seal["init"]])
        evaluation_index = result["evaluation_index"]
        check_files(root, [evaluation_index])
        check_files(root / "evaluation", read(root / evaluation_index["path"])["files"])
        models = review_fit.review(root, protocol, seal, cost)
        report.update(review_evaluation.review(root, protocol, models, result, cost))
        postcheck = read(root / "evaluation/FIT_POSTCHECK_SUCCESS.json")
        require(
            postcheck["status"] == "PASS"
            and postcheck["restored_cases"] == 32
            and postcheck["external_fit_pin"] == args.fit_pin,
            "complete actual final fit validation",
        )
        prior_total = {}
        for row in result["completed_prior_runs"]:
            check_files(root, [row])
            run = read(root / row["path"])
            require(
                run["status"] == "PASS" and run["source_pin"] == args.source_pin,
                "successful original stage receipt",
            )
            for key, value in run["cost"].items():
                require(type(value) is int and value >= 0, "nonnegative count")
                prior_total[key] = prior_total.get(key, 0) + value
        for key, value in result["evaluation_cost"].items():
            prior_total[key] = prior_total.get(key, 0) + value
        require(prior_total == result["total_algorithm_counts"], "all-stage count sum")
        final_run = read(root / "runs/evaluate/RUN.json")
        require(
            final_run["status"] == "PASS"
            and final_run["source_pin"] == args.source_pin
            and final_run["cost"] == result["evaluation_cost"]
            and final_run["source_recheck_passed"] is True,
            "actual completed evaluation receipt",
        )
        require(
            read(root / "evaluation/ALL_MODELS_RESTORED.json")[
                "evaluation_generator_calls_so_far"
            ]
            == 0,
            "release-boundary record",
        )
        check_files(root, artifacts["files"])
        require(
            own_source
            == {p.name: sha(p) for p in Path(__file__).resolve().parent.glob("*.py")},
            "review code unchanged",
        )
        report.update(
            status="PASS_OFFLINE_INDEPENDENT_REVIEW",
            total_algorithm_counts=prior_total,
            independently_verified_summary=result["summary"],
            stage_runtime_receipts=[
                read(root / row["path"]) for row in result["completed_prior_runs"]
            ]
            + [final_run],
            retained_artifact_bytes=sum(x["bytes"] for x in artifacts["files"]),
            retained_artifact_count=len(artifacts["files"]),
            result_is_not_a_generalization_or_RSI_certificate=True,
        )
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        after_hashes = {key: sha(path) for key, path in tracked.items()}
        source_after = (
            {name: sha(args.source_root / name) for name in manifest["files"]}
            if "manifest" in locals()
            else {}
        )
        report["evidence_pins_before"] = before_hashes
        report["evidence_pins_after"] = after_hashes
        report["evidence_unchanged"] = before_hashes == after_hashes
        report["producer_source_pins_after"] = source_after
        report["producer_source_unchanged"] = bool(source_after) and all(
            source_after[name] == row["sha256"]
            for name, row in manifest["files"].items()
        )
        if not report["evidence_unchanged"] or not report["producer_source_unchanged"]:
            report["status"] = "FAIL_FINAL_EVIDENCE_RECHECK"
        report.update(
            offline_counts=cost,
            wall_ns=time.perf_counter_ns() - started_wall,
            process_cpu_ns=time.process_time_ns() - started_cpu,
        )
        with (output / "INDEPENDENT_REVIEW.json").open("x") as stream:
            json.dump(report, stream, sort_keys=True, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    main()
