"""Read a complete retained HOLD run without importing scientific implementation."""

import argparse
import json
from datetime import datetime
from pathlib import Path

import hold_owner_readonly
import numpy as np
from hold_owner_readonly import check, digest, owner_state, read, retained_files, sha

STAGES = ("prepare", "evaluate", "admit", "cold")
ARTIFACTS = ("INDEX", "EVALUATION", "ADMISSION", "COLD_REQUESTS")


def artifacts(args):
    freeze = read(args.freeze, args.freeze_sha256)
    records = [
        read(args.root / (n + ".json"), pin) for n, pin in zip(ARTIFACTS, args.pins)
    ]
    index, evaluation, admission, cold = records
    p = read(args.root / "PROTOCOL.json", index["protocol_sha256"])
    source = read(args.root / "SOURCE.json", index["source_manifest_sha256"])
    check(source == freeze["source"], "source manifest differs from root freeze")
    for name, expected in source.items():
        path = (args.frozen / name).resolve()
        check(path.is_relative_to(args.frozen), "source outside frozen tree")
        check(sha(path) == expected, "frozen source bytes changed")
    retained_files(args.root, index["files"])
    retained_files(args.root, evaluation["files"])
    check(index["mode"] == "fixture-hold", "wrong fixture mode")
    check(index["new_labels_generated"] is False, "prepare generated labels")
    check(evaluation["new_labels_generated"] == 128, "released label count differs")
    spec = p["fixture-hold"]
    check(
        (spec["source_seed"], spec["input_seed"]) == (8261221, 8261222), "seed changed"
    )
    check(spec["candidate_alpha"] == 0.0, "fixed alpha changed")
    profiles = index["profiles"]
    check(set(profiles) == {"source", "candidate", "uniform"}, "profile set differs")
    check(profiles["source"]["alpha"] == 1.0, "original source alpha changed")
    check(
        all(profiles[k]["alpha"] == 0.0 for k in ("candidate", "uniform")),
        "nonzero candidate",
    )
    check(
        len({row["identity"] for row in profiles.values()}) == 3, "identity conflation"
    )
    a, b = (profiles[k]["bundle"] for k in ("candidate", "uniform"))
    check(
        a["components"] == b["components"] and a["artifact_id"] != b["artifact_id"],
        "bundle conflation",
    )
    check(
        all(row["index_sha256"] == args.pins[0] for row in records[1:]),
        "index links differ",
    )
    check(admission["evaluation_sha256"] == args.pins[1], "EVAL pin differs")
    check(cold["admission_sha256"] == args.pins[2], "admission pin differs")
    for key in ("evaluation_profile", "dataset_digest"):
        check(evaluation[key] == index[key], "evaluation scope differs")
    check(
        evaluation["source_identity"] == profiles["source"]["identity"],
        "source differs",
    )
    wanted = {k: profiles[k]["identity"] for k in ("candidate", "uniform")}
    check(evaluation["candidate_identities"] == wanted, "candidate binding differs")
    check(admission["accepted"] is False, "selected candidate was accepted")
    check(admission["status"] == cold["admission_status"] == "HOLD", "HOLD missing")
    check(
        admission["transition_checkpoint"] is None and cold["status"] == "PASS",
        "transition occurred",
    )
    qualification = {
        "source_identity": profiles["source"]["identity"],
        "candidate_identity": profiles["candidate"]["identity"],
        "evaluation_digest": args.pins[1],
    }
    check(admission["qualification"] == qualification, "exact Qualification differs")
    check(evaluation["no_alpha_fit_or_fallback"] is True, "refit/fallback occurred")
    check(
        not evaluation["raw_old_guard_inherited"]
        and not admission["raw_old_guard_inherited"],
        "old guard reused",
    )
    return freeze, p, records


def scores(root, p, index, evaluation):
    panels = evaluation["panels"]
    check(
        {(r["task"], r["family"]) for r in panels} == {(0, 0), (1, 0)}
        and len(panels) == 2,
        "panels differ",
    )
    values = {name: [] for name in index["profiles"]}
    for row in panels:
        path = root / "evaluation-data" / f"task{row['task']}-family{row['family']}.npz"
        with np.load(path, allow_pickle=False) as data:
            labels = data["labels"]
            check(
                labels.shape == (64,) and np.isin(labels, [0, 1]).all(),
                "label shape/value differs",
            )
            for name, entries in values.items():
                logits = data[name]
                check(
                    logits.shape == (64, 2) and np.isfinite(logits).all(),
                    "invalid logits",
                )
                check(np.all(logits[:, 0] == 0), "first readout logit changed")
                margin = logits[:, 1] - logits[:, 0]
                nll = float(
                    np.mean(np.logaddexp(0.0, (1 - 2 * labels.astype(float)) * margin))
                )
                check(abs(nll - row["scores"][name]["nll"]) <= 1e-12, "NLL differs")
                entries.append(nll)
            check(
                not np.any(data["candidate"]) and not np.any(data["uniform"]),
                "alpha zero not uniform",
            )
    means = {name: float(np.mean(x)) for name, x in values.items()}
    check(
        all(abs(means[k] - evaluation["mean_nll"][k]) <= 1e-12 for k in means),
        "mean NLL differs",
    )
    for name in ("candidate", "uniform"):
        flags = [
            x <= y
            and x <= np.log(2) - p["admission"]["per_panel_better_than_uniform_by"]
            for x, y in zip(values[name], values["source"])
        ]
        improved = (
            means[name]
            <= means["source"] - p["admission"]["mean_improvement_over_source_at_least"]
        )
        check(not (all(flags) and improved), "unchanged gate unexpectedly passed")
        check(evaluation["decisions"][name]["accepted"] is False, "EVAL did not reject")
    return means


def retained_transitions(root, admission, cold):
    reasons = {
        "missing-independent-host-admission",
        "unrelated-evaluation-digest",
        "uniform-fails-independent-gate",
        "fixed-candidate-held",
        "same-step-different-input",
        "loader-substitutes-candidate-for-old",
    }
    check(len(admission["rejections"]) == 6, "wrong rejection count")
    check({r["case"] for r in admission["rejections"]} == reasons, "missing rejection")
    for row in admission["rejections"]:
        check(
            read(root / "rejections" / (row["case"] + ".json")) == row,
            "rejection file differs",
        )
        check(
            row["before_state_digest"] == row["after_state_digest"],
            "rejection changed state",
        )
        check(
            row["source_costs_before"] == row["source_costs_after"],
            "rejection called source",
        )
    retries = [(admission["warm_replay"], admission["warm_receipt"])]
    retries += [
        (cold["replays"][name], cold["receipts"][name]) for name in ("old", "new")
    ]
    for retry, original in retries:
        check(retry["receipt"] == original, "complete replay receipt differs")
        check(
            retry["before_state_digest"] == retry["after_state_digest"],
            "replay changed state",
        )
        check(
            retry["source_costs_before"] == retry["source_costs_after"],
            "replay ran a model",
        )
    for name in ("old", "new"):
        actual = cold["receipts"][name]["output"]["logits"]
        expected = admission["warm_receipt"]["output"]["logits"]
        check(
            np.allclose(actual, expected, atol=1e-12, rtol=1e-12),
            "cold source inference changed",
        )
    check(cold["before_states"]["old"]["steps"] == 1, "old warm state lost")
    check(
        cold["before_states"]["new"]["steps"] == 0,
        "new request started with stale state",
    )


def launches(args, records, freeze):
    results, cost = [], {"source_operator_calls": 0, "completed_dense_mac": 0}
    counts = ((128, 2), (384, 6), (2, 1), (4, 2))
    inputs = (
        (None, None, None),
        (args.pins[0], None, None),
        (args.pins[0], args.pins[1], None),
        (args.pins[0], None, args.pins[2]),
    )
    for i, stage in enumerate(STAGES):
        pin = args.pin_records[stage]
        path = Path(pin["launch"])
        launch = read(path, pin["launch_sha256"])
        check(
            launch["stage"] == stage and launch["mode"] == "fixture-hold",
            "wrong launch role",
        )
        check(
            launch["status"] == "PASS"
            and launch["exit_code"] == 0
            and not launch["timed_out"],
            "stage failed",
        )
        check(
            launch["launcher_sha256"]
            == launch["launcher_sha256_after"]
            == args.launcher_sha256,
            "launcher changed",
        )
        check(
            launch["source_freeze_sha256"] == args.freeze_sha256,
            "source freeze pin differs",
        )
        check(
            launch["source_commit"] == freeze["source_commit"], "source commit differs"
        )
        check(
            launch["source_unchanged_after"] and launch["inputs_unchanged_after"],
            "source/input changed",
        )
        check(
            launch["source_mapping_digest_before"]
            == launch["source_mapping_digest_after"]
            == digest(freeze["source"]),
            "source closure differs",
        )
        expected = dict(
            zip(("index_sha256", "evaluation_sha256", "admission_sha256"), inputs[i])
        )
        check(launch["external_inputs"] == expected, "external stage input pins differ")
        check(
            launch["result_sha256"] == args.pins[i], "external stage result pin differs"
        )
        argv = launch["argv"]
        check(argv[1] == "-B" and argv[3] == stage, "stage invocation differs")
        check(
            argv[argv.index("--output") + 1] == str(args.root),
            "output invocation differs",
        )
        check(
            launch["frozen_tree"] == launch["cwd"] == str(args.frozen),
            "wrong source tree",
        )
        for name in ("stdout", "stderr"):
            check(
                sha(path.parent / (name + ".log")) == launch[name + "_sha256"],
                "launch log changed",
            )
        check(
            launch["thread_environment"]
            == {
                name: "1"
                for name in (
                    "OPENBLAS_NUM_THREADS",
                    "OMP_NUM_THREADS",
                    "MKL_NUM_THREADS",
                )
            },
            "thread configuration differs",
        )
        cpu = launch["child_cpu_user_seconds"] + launch["child_cpu_system_seconds"]
        check(cpu == launch["child_cpu_seconds"] and cpu >= 0, "child CPU differs")
        timing = records[i]["timing"]
        check(
            timing["start"]["pid"] == timing["end"]["pid"] == launch["child_pid"],
            "clock PID differs",
        )
        dt = (
            timing["end"]["perf_counter_ns"] - timing["start"]["perf_counter_ns"]
        ) / 1e9
        check(
            dt >= 0 and abs(dt - timing["wall_seconds"]) <= 1e-12,
            "inner timing differs",
        )
        check(launch["wall_seconds"] >= dt, "outer clock excludes stage execution")
        rows, batches = counts[i]
        expected_cost = {
            "source_rows": rows,
            "source_forward_calls": 2 * batches,
            "source_dense_mac": 1264 * rows,
        }
        check(
            records[i]["source_forward_costs"] == expected_cost,
            "actual source costs differ",
        )
        check(
            records[i]["completed_readout_dense_mac"] == 2 * rows, "readout MAC differs"
        )
        cost["source_operator_calls"] += 2 * batches
        cost["completed_dense_mac"] += 1266 * rows
        check(
            datetime.fromisoformat(launch["ended_utc"])
            <= datetime.fromisoformat(pin["recorded_utc"]),
            "pin recorded before result",
        )
        if results:
            previous = args.pin_records[STAGES[i - 1]]["recorded_utc"]
            check(
                datetime.fromisoformat(previous)
                <= datetime.fromisoformat(launch["started_utc"]),
                "next stage preceded external pin",
            )
        results.append(launch)
    cost["outer_wall_seconds"] = [row["wall_seconds"] for row in results]
    cost["child_cpu_seconds"] = [row["child_cpu_seconds"] for row in results]
    return cost


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "frozen", "freeze", "pin-record", "report"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("freeze-sha256", "pin-record-sha256", "launcher-sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    args.root, args.frozen = args.root.resolve(), args.frozen.resolve()
    helper_path = Path(hold_owner_readonly.__file__).resolve()
    check(not args.report.resolve().is_relative_to(args.root), "report inside evidence")
    check(
        not args.report.resolve().is_relative_to(args.frozen),
        "report inside frozen source",
    )
    try:
        check(
            helper_path == Path(__file__).resolve().with_name("hold_owner_readonly.py"),
            "wrong review helper origin",
        )
        args.pin_records = read(args.pin_record, args.pin_record_sha256)
        check(set(args.pin_records) == set(STAGES), "external stage pin set differs")
        args.pins = [args.pin_records[s]["result_sha256"] for s in STAGES]
        for stage, name in zip(STAGES, ARTIFACTS):
            entry = args.pin_records[stage]
            check(entry["stage"] == stage, "pin record stage differs")
            check(
                Path(entry["result"]).resolve() == args.root / (name + ".json"),
                "pinned result path differs",
            )
        check(
            sha(Path(__file__).with_name("launch_hold_stage.py"))
            == args.launcher_sha256,
            "recorder source differs",
        )
        freeze, p, records = artifacts(args)
        index, evaluation, admission, cold = records
        retained_transitions(args.root, admission, cold)
        result = {
            "status": "PASS",
            "released_new_labels": evaluation["new_labels_generated"],
            "mean_nll": scores(args.root, p, index, evaluation),
            "owner": owner_state(args.root, p, index, admission, cold),
            "execution": launches(args, records, freeze),
            "exact_replays_verified": 3,
            "rejections_verified": 6,
            "scope": "retained finite HOLD evidence only; no model import, forward, new labels or general capability claim",
        }
    except Exception as error:  # noqa: BLE001 -- retain an explicit failed review.
        result = {"status": "FAIL", "error": f"{type(error).__name__}: {error}"}
    result.update(
        root=str(args.root),
        frozen=str(args.frozen),
        external_stage_pin_record_sha256=args.pin_record_sha256,
        external_source_freeze_sha256=args.freeze_sha256,
        checker_sha256=sha(Path(__file__)),
        checker_sources={
            Path(__file__).name: sha(Path(__file__)),
            helper_path.name: sha(helper_path),
        },
    )
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return int(result["status"] != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
