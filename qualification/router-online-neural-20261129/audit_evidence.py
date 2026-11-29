"""Independently audit the frozen LocalCells run without importing its router.

This reads archived observations, recomputes their quadratic objective with an
augmented least-squares solve, and checks consumer outputs and cost arithmetic.
It performs no neural generation, model fitting, or production qualification.
"""

import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import platform
import re
import tarfile
import zipfile

import numpy as np


RAW_SHA256 = "39cbaff3ed879106b5e595953364d842b2b6f7cbdbfd78360b17af129649a082"
SOURCE_SHA256 = "418bed57c19a49d130d2cb63d94e70b203bd82acddcd7416a74891440ad1d860"
MODEL_ARCHIVE = (
    "qualification/paired-consumer-circuit-20261123/CONSUMER_CIRCUIT_ORIGINALS.zip"
)
MODEL_ARCHIVE_SHA256 = (
    "08640f268030dbb74b97cc63f1631e510848c99b8522231314b1f2a9b5c83099"
)
PREFIX = "live-local-cells-v2/"
LABELS = ("append-1", "append-2", "batch-prefix-1", "batch-prefix-2")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode()


def digest(value):
    return sha(canonical(value))


def unique(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate JSON key: " + key)
        value[key] = item
    return value


def parse(raw):
    def reject(value):
        raise ValueError("nonfinite JSON: " + value)

    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject)


def archive(path, expected):
    raw = Path(path).read_bytes()
    if sha(raw) != expected:
        raise ValueError("archive differs from independent frozen digest")
    files = {}
    total = 0
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as source:
        for member in source:
            p = PurePosixPath(member.name)
            if (
                not member.isfile()
                or p.is_absolute()
                or ".." in p.parts
                or member.name in files
                or member.size > 4 * 1024 * 1024
            ):
                raise ValueError("unsafe or duplicate archive member")
            total += member.size
            if total > 32 * 1024 * 1024:
                raise ValueError("archive expansion bound")
            files[member.name] = source.extractfile(member).read()
    return files


def verify_index(files, name):
    index = parse(files[name])
    indexed = set()
    for row in index["files"]:
        if row["path"] in indexed:
            raise ValueError("duplicate indexed file")
        indexed.add(row["path"])
        raw = files[row["path"]]
        assert len(raw) == row["bytes"] and sha(raw) == row["sha256"]
    assert set(files) == indexed | {name}
    return index


def features(record, dimensions):
    # Reconstruct the declared frozen feature specification from original input.
    vector = np.zeros(dimensions + 1, dtype=np.float64)
    for token in re.findall(r"[a-z_]+|\d+|[^\s]", record["task"]["input"].lower()):
        raw = hashlib.sha256(token.encode()).digest()
        vector[int.from_bytes(raw[:4], "big") % dimensions] += 1 if raw[4] & 1 else -1
    norm = np.linalg.norm(vector[:-1])
    if norm:
        vector[:-1] /= norm
    vector[-1] = 1
    return vector


def audit(raw_path, source_path):
    files = archive(raw_path, RAW_SHA256)
    raw_index = verify_index(files, "NEURAL_EVIDENCE_MANIFEST.json")
    source = archive(source_path, SOURCE_SHA256)
    source_index = verify_index(source, "SOURCE_INDEX.json")
    assert sha(source[MODEL_ARCHIVE]) == MODEL_ARCHIVE_SHA256
    assert files["source/SOURCE_INDEX.json"] == source["SOURCE_INDEX.json"]

    def read(name):
        return parse(files[name])

    result = read(PREFIX + "RESULTS.json")
    wrapper = read("NEURAL_RUN_V2_RESULT.json")
    failed = read("NEURAL_RUN_RESULT.json")
    preflight = read("CPU_LOAD_PREFLIGHT.json")
    environment = read("ENVIRONMENT_SETUP.json")
    assert result["provider"] == "local_cells" and result["status"] == "COMPLETE"
    assert wrapper["status"] == "COMPLETE" and wrapper["returncode"] == 0
    assert wrapper["source_bytes_unchanged"] is True
    assert (
        failed["status"] == "FAILED_RETAINED_NO_REDISPATCH"
        and failed["returncode"] != 0
    )
    assert b"HIP_VISIBLE_DEVICES=-1" in files["live-local-cells-v1/append-1.stderr.log"]
    assert preflight["status"] == "CPU_LOAD_VERIFIED"
    assert all(
        row["devices"] == ["cpu"] and row["parameters"] == 1224
        for row in preflight["original_model_rows"]
    )
    assert environment["status"] == "READY"
    assert sha(files["DEPENDENCIES_LOCK.txt"]) == environment["lock_sha256"]
    assert not {"torch", "numpy"} & {
        row["name"].lower() for row in environment["selected_distributions"]
    }

    # Original archive bytes, including both existing trained adapters, are used
    # unchanged. This does not certify their training corpus or later utility.
    with zipfile.ZipFile(io.BytesIO(source[MODEL_ARCHIVE])) as original:
        original_files = {name: original.read(name) for name in original.namelist()}
    original_hashes = {sha(value) for value in original_files.values()}
    assert result["models_before"] == result["models_after"]
    for relative, expected in result["models_before"].items():
        raw = files[PREFIX + "materials/" + relative]
        assert sha(raw) == expected and expected in original_hashes

    children, rows, observations = {}, [], []
    previous_state_digest, previous_bundle_digest = None, None
    max_oracle_error = max_batch_error = 0.0
    graph_outcomes = []
    for label in LABELS:
        request = read(PREFIX + "requests/" + label + ".json")
        child = read(PREFIX + label + "/CHILD_RESULT.json")
        process = read(PREFIX + label + ".process.json")
        calls = read(PREFIX + label + "/CALLS.json")
        bundle = read(PREFIX + label + "/BUNDLE.json")
        predictions = read(PREFIX + label + "/PREDICTIONS.json")
        assert child["provider"] == request["provider"] == "local_cells"
        assert process["exit_code"] == 0
        assert process["argv"][-1] == child["request_digest"] == digest(request)
        assert digest(bundle) == child["bundle_digest"]
        assert (
            digest(bundle["router"])
            == bundle["router_sha256"]
            == child["router_digest"]
        )
        assert len(calls) == child["fresh_neural_forwards"]
        assert (
            len(calls)
            == child["fit_provider_calls"] + child["prediction_provider_calls"]
        )
        assert all(row["scope"] == "actual_local_cells_generation" for row in calls)
        assert child["fit_model_loads"] == 2
        assert child["prediction_provider_calls"] == 4
        assert (
            request["probe_records"]
            == read(PREFIX + "requests/batch-prefix-2.json")["records"]
        )
        search_dir = label + ("/batch" if label.startswith("append-") else "")
        search = read(PREFIX + search_dir + "/SEARCH.json")
        assert child["fit_provider_calls"] == search["search_model_calls"]
        objective = request["plan"]
        x, y, outcomes = [], [], []
        fit_call_index = 0
        for index, record in enumerate(request["records"]):
            assert record["split"] == "train" and record["exposure"] == "development"
            x.append(features(record, objective["feature_dimensions"]))
            targets = []
            for graph in request["graphs"]:
                relative = f"task-{index:04d}/{graph['graph_id']}/RESULT.json"
                measured = read(PREFIX + search_dir + "/" + relative)
                found = [
                    row
                    for row in search["observations"]
                    if row["task_id"] == record["task_id"]
                    and row["graph_id"] == graph["graph_id"]
                ]
                assert len(found) == 1 and found[0]["result_digest"] == digest(measured)
                success = (
                    json.loads(measured["nodes"][-1]["output"]["answer"])
                    == record["task"]["verifier"]["parameters"]["expected"]
                )
                assert measured["success"] == measured["outcome"]["success"] == success
                cost = measured["cost"]
                utility = (
                    int(success)
                    - objective["output_token_penalty"]
                    * cost["output_tokens"]
                    / (
                        request["budget"]["model_calls"]
                        * request["budget"]["max_output_tokens_per_call"]
                    )
                    - objective["model_call_penalty"]
                    * cost["model_calls"]
                    / request["budget"]["model_calls"]
                )
                assert utility == found[0]["utility"]
                targets.append(utility)
                for node in measured["nodes"]:
                    assert node["output"]["loaded_model_digest"] == digest(
                        request["models"][node["cell_id"]]
                    )
                    assert calls[fit_call_index]["cell"] == node["cell_id"]
                    assert calls[fit_call_index]["request"] == node["request"]
                    assert node["output"]["pid"] == child["pid"]
                    fit_call_index += 1
                outcomes.append(
                    {
                        "record_id": record["record_id"],
                        "graph_id": graph["graph_id"],
                        "answer": measured["nodes"][-1]["output"]["answer"],
                        "success": success,
                        "utility": utility,
                    }
                )
            y.append(targets)
        assert fit_call_index == child["fit_provider_calls"]
        if label.startswith("append-"):
            rows.extend(request["records"])
            observations.extend(y)
            x = np.array(
                [features(row, objective["feature_dimensions"]) for row in rows]
            )
            y = np.array(observations)
            state = read(PREFIX + label + "/STATE.json")
            retained = read(PREFIX + label + "/ROUTER_STATE.json")
            pin = read(PREFIX + label + ".caller-pin.json")
            resume = read(PREFIX + label + "/RESUME.json")
            online = read(PREFIX + label + "/ONLINE_SEARCH.json")
            assert retained["parent_state_digest"] == previous_state_digest
            assert retained["bundle"] == bundle and retained["bundle_digest"] == digest(
                bundle
            )
            assert retained["router_state"] == state and retained[
                "router_state_digest"
            ] == digest(state)
            assert (
                pin["expected_state_digest"]
                == resume["state_digest"]
                == digest(retained)
            )
            assert bundle["parent"] == previous_bundle_digest
            assert (
                request["resume"] is None
                if previous_state_digest is None
                else request["resume"]["expected_state_digest"] == previous_state_digest
            )
            assert online["prior_rows_regenerated"] == 0
            assert [row["record_digest"] for row in state["rows"]] == [
                digest(row) for row in rows
            ]
            assert np.allclose(state["gram"], x.T @ x, rtol=0, atol=1e-13)
            assert np.allclose(state["rhs"], x.T @ y, rtol=0, atol=1e-13)
            assert np.allclose(state["yty"], y.T @ y, rtol=0, atol=1e-13)
            system = x.T @ x + objective["ridge"] * np.eye(x.shape[1])
            assert np.allclose(
                np.array(state["inverse"]) @ system,
                np.eye(x.shape[1]),
                rtol=0,
                atol=1e-12,
            )
            assert state["weights"] == bundle["router"]["weights"]
            previous_state_digest, previous_bundle_digest = (
                digest(retained),
                digest(bundle),
            )
        else:
            x, y = np.array(x), np.array(y)
        augmented_x = np.vstack((x, np.sqrt(objective["ridge"]) * np.eye(x.shape[1])))
        augmented_y = np.vstack((y, np.zeros((x.shape[1], y.shape[1]))))
        oracle = np.linalg.lstsq(augmented_x, augmented_y, rcond=None)[0].T
        error = float(np.max(np.abs(oracle - np.asarray(bundle["router"]["weights"]))))
        max_oracle_error = max(max_oracle_error, error)
        assert error < 1e-12
        quality = []
        for record, row in zip(request["probe_records"], predictions, strict=True):
            pred = row["prediction"]
            assert row["record_digest"] == digest(record)
            assert pred["loaded_model_digest"] == digest(bundle)
            assert pred["circuit_trace"]["route"]["router_digest"] == digest(
                bundle["router"]
            )
            score = np.asarray(bundle["router"]["weights"]) @ features(
                record, objective["feature_dimensions"]
            )
            assert np.allclose(
                score, pred["circuit_trace"]["route"]["scores"], rtol=0, atol=1e-12
            )
            chosen = min(
                range(len(score)),
                key=lambda i: (-float(score[i]), request["graphs"][i]["graph_id"]),
            )
            assert (
                pred["circuit_trace"]["route"]["graph_id"]
                == request["graphs"][chosen]["graph_id"]
            )
            assert (
                json.loads(pred["answer"])
                == record["task"]["verifier"]["parameters"]["expected"]
                if row["outcome"]["success"]
                else json.loads(pred["answer"])
                != record["task"]["verifier"]["parameters"]["expected"]
            )
            for node in pred["circuit_trace"]["nodes"]:
                assert calls[fit_call_index]["cell"] == node["cell_id"]
                assert calls[fit_call_index]["request"] == node["request"]
                assert node["output"]["loaded_model_digest"] == digest(
                    request["models"][node["cell_id"]]
                )
                fit_call_index += 1
            quality.append(
                {
                    "record_id": record["record_id"],
                    "answer": pred["answer"],
                    "expected": record["task"]["verifier"]["parameters"]["expected"],
                    "success": row["outcome"]["success"],
                    "graph_id": pred["circuit_trace"]["route"]["graph_id"],
                }
            )
        assert fit_call_index == len(calls)
        assert child["cumulative_training_rows"] == x.shape[0]
        assert all(
            row["production_eligible"] is False
            for row in (p["outcome"] for p in predictions)
        )
        child = {
            **child,
            "outer_wall_seconds": process["outer_wall_seconds"],
            "quality": quality,
            "independent_oracle_max_abs_error": error,
        }
        children[label] = child
        if label == "batch-prefix-2":
            graph_outcomes = outcomes
            appended = read(PREFIX + "append-2/BUNDLE.json")
            max_batch_error = float(
                np.max(
                    np.abs(
                        np.asarray(appended["router"]["weights"])
                        - np.asarray(bundle["router"]["weights"])
                    )
                )
            )
            assert max_batch_error < 1e-12
    assert len({row["pid"] for row in children.values()}) == 4
    assert sum(row["fresh_neural_forwards"] for row in children.values()) == 36
    totals = {
        mode: {
            key: sum(
                row[key] for label, row in children.items() if label.startswith(mode)
            )
            for key in (
                "fit_provider_calls",
                "prediction_provider_calls",
                "fit_model_loads",
                "fit_call_wall_seconds",
                "fit_call_cpu_seconds",
                "outer_wall_seconds",
            )
        }
        for mode in ("append", "batch")
    }
    return {
        "schema": "hepta.local-cells-independent-evidence-audit.v1",
        "status": "PASS",
        "audit_python": platform.python_version(),
        "audit_numpy": np.__version__,
        "imports_under_test_implementation": False,
        "new_neural_forwards": 0,
        "raw_archive_sha256": RAW_SHA256,
        "raw_indexed_files": len(raw_index["files"]),
        "source_archive_sha256": SOURCE_SHA256,
        "source_indexed_files": len(source_index["files"]),
        "fresh_neural_generation_calls_in_archived_run": 36,
        "max_coefficient_difference_from_independent_augmented_lstsq": max_oracle_error,
        "max_coefficient_difference_from_batch": max_batch_error,
        "four_distinct_child_processes": True,
        "old_rows_regenerated_during_append": 0,
        "all_model_materials_equal_original_archive_bytes": True,
        "all_predictor_outputs_use_current_cumulative_bundle": True,
        "children": children,
        "totals": totals,
        "full_prefix_graph_outcomes": graph_outcomes,
        "quality_scope": {
            "distinct_train_rows": 2,
            "distinct_prediction_probe_rows": 2,
            "probe_rows_are_same_as_train_rows": True,
            "independent_held_rows": 0,
            "append_successes": 1,
            "batch_successes": 1,
            "attempts_per_arm": 2,
            "quality_gain_from_incremental_update": 0,
            "scientific_qualification": False,
        },
        "attempt_1_retained_environment_failure": True,
        "environment_setup_wall_seconds": (
            environment["completed_at_ns"] - environment["started_at_ns"]
        )
        / 1e9,
        "failed_attempt_outer_wall_seconds": failed["outer_wall_seconds"],
        "cpu_preflight_model_load_wall_seconds": sum(
            row["load_wall_seconds"] for row in preflight["original_model_rows"]
        ),
        "successful_wrapper_outer_wall_seconds": wrapper["outer_wall_seconds"],
        "neural_training_speedup_claimed": False,
        "same_quality_end_to_end_speedup_observed": totals["append"][
            "outer_wall_seconds"
        ]
        < totals["batch"]["outer_wall_seconds"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    here = Path(__file__).resolve().parent
    parser.add_argument("--raw", type=Path, default=here / "raw-evidence.tar.gz")
    parser.add_argument(
        "--source", type=Path, default=here / "source-and-original-models.tar.gz"
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.raw, args.source)
    with args.output.open("x") as target:
        json.dump(result, target, indent=2, sort_keys=True, allow_nan=False)
        target.write("\n")
    print(
        json.dumps(
            {
                key: result[key]
                for key in (
                    "status",
                    "raw_indexed_files",
                    "source_indexed_files",
                    "fresh_neural_generation_calls_in_archived_run",
                    "quality_scope",
                    "totals",
                )
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
