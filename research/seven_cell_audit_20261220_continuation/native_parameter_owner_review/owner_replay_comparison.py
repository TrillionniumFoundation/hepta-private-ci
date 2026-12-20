"""Compare retained V1/V2 executions; never generate targets or call a model."""

import argparse
import json
import time
import traceback
from pathlib import Path

from owner_evidence import pinned, read, require, sha, verify_files


def compare_cases(old, new, protocol, old_index, new_index, old_eval, new_eval):
    cases, target_indices = {}, set()
    for case in protocol["cases"]:
        prior = read(old / case / "TRAINING_DATASET.json")["external_observations"]
        current = read(new / case / "TRAINING_DATASET.json")["external_observations"]
        require(prior == current, "replayed owner H/Z/T/U are exactly the old targets")
        for row in current["rows"]:
            target_indices.add((case, "train", 0, row["index"]))
        require(
            (old / case / "source.parameters.json").read_bytes()
            == (new / case / "source.parameters.json").read_bytes(),
            "replayed source parameter artifact is byte-identical",
        )
        first = read(old / case / "NATIVE_FIT.json")
        second = read(new / case / "NATIVE_FIT.json")
        require(
            first["status"] == second["status"]
            and first.get("candidate") == second.get("candidate")
            and all(
                first[event]["buffers_hex"] == second[event]["buffers_hex"]
                for event in ("before", "after")
            ),
            "same raw LS inputs/workspace/outputs and same actual coefficient result",
        )
        prediction_count = 0
        for episode in range(8):
            target_name = Path(case) / "evaluation" / f"TARGETS_{episode:02d}.json"
            require(
                (old / target_name).read_bytes() == (new / target_name).read_bytes(),
                "replayed evaluation targets are byte-identical",
            )
            for row in read(new / target_name)["rows"]:
                target_indices.add((case, "evaluation", episode, row["index"]))
            for model in ("source", "candidate"):
                if old_index["cases"][case][model] is None:
                    require(
                        new_index["cases"][case][model] is None,
                        "no new model selection",
                    )
                    continue
                name = Path(case) / "evaluation" / f"{model.upper()}_{episode:02d}.json"
                a, b = read(old / name), read(new / name)
                require(
                    a["predictions_q24"] == b["predictions_q24"],
                    "same native numerical rollout",
                )
                prediction_count += len(b["predictions_q24"])
        require(
            old_eval["cases"][case]["scores"] == new_eval["cases"][case]["scores"]
            and old_eval["cases"][case]["decision"]
            == new_eval["cases"][case]["decision"],
            "same numerical evaluation scores and fixed decision",
        )
        candidates = [
            index["cases"][case]["candidate"] for index in (old_index, new_index)
        ]
        cases[case] = {
            "training_rows_repeated": len(current["rows"]),
            "evaluation_rows_repeated": 128,
            "native_prediction_rows_equal": prediction_count,
            "native_coefficients": second.get("candidate", {}).get("coefficients"),
            "candidate_identity_v1": candidates[0]["identity"]
            if candidates[0]
            else None,
            "candidate_identity_v2": candidates[1]["identity"]
            if candidates[1]
            else None,
            "identity_scope": "lineage binds real owner receipts; varying measured costs may change artifact identity without changing coefficients",
        }
    require(
        len(target_indices) == 576, "same 576 distinct case/role/episode/step indices"
    )
    return cases, len(target_indices)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("v1-root", "v2-root", "v1-ready", "v2-review", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    for name in ("v1-ready-pin", "v2-review-pin"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    old, new, output = (
        args.v1_root.resolve(),
        args.v2_root.resolve(),
        args.output.resolve(),
    )
    require(
        old != new
        and not output.is_relative_to(old)
        and not output.is_relative_to(new),
        "distinct retained executions and external review output required",
    )
    output.mkdir(parents=True, exist_ok=False)
    report, watched, started = {"status": "FAIL"}, {}, time.perf_counter()
    try:
        ready = pinned(args.v1_ready, args.v1_ready_pin)
        review = pinned(args.v2_review, args.v2_review_pin)
        require(
            review["status"] == "PASS", "V2 independent owner review must first pass"
        )
        old_processes = {
            stage.lower(): pinned(old / (stage + "_PROCESS.json"), row["sha256"])
            for stage, row in ready["v1_stages"].items()
        }
        require(
            set(old_processes) == {"prepare", "evaluate", "admit", "cold"}
            and all(
                old_processes[s]["status"] == "PASS"
                for s in ("prepare", "evaluate", "admit")
            )
            and old_processes["cold"]["status"] == "FAIL"
            and "different real process" in old_processes["cold"]["error"]
            and not list(old.glob("*/cold")),
            "retain the actual first-run failure before any cold case began",
        )
        require(
            all("process_identity" not in row for row in old_processes.values()),
            "never retrofit kernel identity into V1 evidence",
        )
        old_index = pinned(old / "INDEX.json", old_processes["evaluate"]["index_pin"])
        old_eval = pinned(
            old / "EVALUATION.json", old_processes["admit"]["evaluation_pin"]
        )
        old_admit = pinned(
            old / "ADMISSION.json", old_processes["cold"]["admission_pin"]
        )
        new_index = pinned(new / "INDEX.json", review["index_sha256"])
        new_eval = pinned(new / "EVALUATION.json", review["evaluation_sha256"])
        new_admit = pinned(new / "ADMISSION.json", review["admission_sha256"])
        for root, records in (
            (old, (old_index, old_eval, old_admit)),
            (new, (new_index, new_eval, new_admit)),
        ):
            for row in records:
                verify_files(root, row["files"])
        require(
            (old / "PROTOCOL.json").read_bytes()
            == (new / "PROTOCOL.json").read_bytes(),
            "exact unchanged numerical protocol",
        )
        protocol = read(new / "PROTOCOL.json")
        watched = {
            str(p): sha(p)
            for root in (old, new)
            for p in root.rglob("*")
            if p.is_file()
        }
        cases, distinct_indices = compare_cases(
            old, new, protocol, old_index, new_index, old_eval, new_eval
        )
        require(
            all(
                old_admit["cases"][c]["branch"] == new_admit["cases"][c]["branch"]
                for c in protocol["cases"]
            ),
            "same three actual owner branches, without new selection",
        )
        new_processes = {
            stage: pinned(new / (stage.upper() + "_PROCESS.json"), pin)
            for stage, pin in review["cost_evidence"]["process_pins"].items()
        }
        totals = {}
        keys = (
            "actual_forward_native_calls",
            "actual_estimator_native_calls",
            "generated_state_targets",
        )
        cost_keys = (
            *keys,
            "actual_forward_native_ns",
            "actual_estimator_native_ns",
        )
        for name, processes in (("v1", old_processes), ("v2", new_processes)):
            totals[name] = {
                key: sum(row["costs"][key] for row in processes.values())
                for key in cost_keys
            }
            totals[name]["sum_stage_wall_seconds"] = sum(
                row["timing"]["wall_seconds"] for row in processes.values()
            )
            totals[name]["sum_stage_process_cpu_seconds"] = sum(
                row["timing"]["process_cpu_seconds"] for row in processes.values()
            )
        require(
            tuple(totals["v1"][k] for k in keys) == (838, 3, 576)
            and tuple(totals["v2"][k] for k in keys) == (844, 3, 576)
            and all(old_processes["cold"]["costs"][key] == 0 for key in keys),
            "all repeated calls and target computations counted, failed cold adds none",
        )
        totals["combined"] = {
            key: totals["v1"][key] + totals["v2"][key] for key in totals["v1"]
        }
        report.update(
            status="PASS",
            cases=cases,
            costs=totals,
            distinct_target_indices=distinct_indices,
            v1_ready_pin=args.v1_ready_pin,
            v2_review_pin=args.v2_review_pin,
            v1_cold_failure_sha256=ready["v1_stages"]["COLD"]["sha256"],
        )
    except BaseException:  # noqa: BLE001
        report["error"] = traceback.format_exc()
    finally:
        unchanged = all(
            Path(path).exists() and sha(Path(path)) == value
            for path, value in watched.items()
        )
        if not unchanged:
            report.update(
                status="FAIL", postcheck_error="retained evidence bytes changed"
            )
        report.update(
            scientific_files_unchanged=unchanged,
            watched_file_count=len(watched),
            new_model_calls=0,
            new_state_targets=0,
            implementation_imports=0,
            wall_seconds=time.perf_counter() - started,
            checker_sources={
                p.name: sha(p) for p in Path(__file__).parent.glob("*.py")
            },
            scope="deterministic functional replay of one existing fixed protocol; repeated work is not a new independent confirmation",
        )
        with (output / "RESULT.json").open("x") as stream:
            json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
    print(
        {
            key: report[key]
            for key in ("status", "scientific_files_unchanged", "wall_seconds")
        }
    )
    if report["status"] != "PASS":
        raise RuntimeError("V1/V2 comparison failed; immutable result retained")


if __name__ == "__main__":
    main()
