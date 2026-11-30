"""Audit the retained runtime-bound evidence without importing its implementation.

Only Python and NumPy are required. This reads original archived bytes and does
not install dependencies, load a neural model or execute another generation.
"""

import argparse
from collections import defaultdict
import hashlib
import io
import json
from pathlib import Path
import re
import tarfile
import zipfile

import numpy as np


ROOT = Path(__file__).resolve().parent
RAW_SHA = "ef5ac75ca937c8a2f0d0af1f6f479122b70ed3de91c4ecfb642b1ad7d0685525"
SOURCE_SHA = "cca474f1cad12fa865ae042ef4ca648f1d404e44bd945fa842ea931d358eee7b"
FROZEN_SHA = "fffaecb619f249af643b137619d45a583277e77968d4e5b6ad839a1fc1b8ee37"
MANIFEST_SHA = "19fa03750e06afb4a42df9382b79c4909330ef278857a5a735b46bf356a79313"


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def unpack(blob, expected, index_name):
    assert hashlib.sha256(blob).hexdigest() == expected
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:*") as archive:
        members = archive.getmembers()
        assert len(members) == len({m.name for m in members})
        assert all(
            m.isfile()
            and not Path(m.name).is_absolute()
            and ".." not in Path(m.name).parts
            for m in members
        )
        result = {m.name: archive.extractfile(m).read() for m in members}
    index = json.loads(result[index_name])
    indexed = index["files"]
    if isinstance(indexed, list):
        indexed = {row["path"]: row for row in indexed}
    assert set(indexed) | {index_name} == set(result)
    for name, row in indexed.items():
        assert len(result[name]) == row["bytes"]
        assert hashlib.sha256(result[name]).hexdigest() == row["sha256"]
    return result


def features(text, dimensions):
    result = np.zeros(dimensions + 1)
    for token in re.findall(r"[a-z_]+|\d+|[^\s]", text.lower()):
        value = hashlib.sha256(token.encode()).digest()
        result[int.from_bytes(value[:4], "big") % dimensions] += (
            1 if value[4] & 1 else -1
        )
    length = np.sqrt(sum(float(x) ** 2 for x in result[:-1]))
    if length:
        result[:-1] /= length
    result[-1] = 1
    return result


def main():
    if not __debug__:
        raise RuntimeError("Evidence audit requires Python assertions; do not use -O")
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    parts = sorted(ROOT.glob("raw-evidence.tar.xz.part[0-9][0-9]"))
    raw_blob = b"".join(p.read_bytes() for p in parts)
    raw = unpack(raw_blob, RAW_SHA, "INDEX.json")
    source = unpack(
        (ROOT / "qualification-source.tar.gz").read_bytes(),
        SOURCE_SHA,
        "CAPSULE_INDEX.json",
    )
    assert (
        hashlib.sha256(source["source/FROZEN_SOURCE_MANIFEST.json"]).hexdigest()
        == FROZEN_SHA
    )
    frozen = json.loads(source["source/FROZEN_SOURCE_MANIFEST.json"])
    for name, row in frozen["files"].items():
        assert hashlib.sha256(source["source/" + name]).hexdigest() == row["sha256"]
    published = json.loads((ROOT / "GITHUB_FROZEN_SOURCE_MATCH.json").read_bytes())
    assert published["candidate_commit"] == "7c85a33292d97e74d63d0490f4a32bc4641e1263"
    assert len(published["files"]) == len(frozen["files"]) == 37
    for row in published["files"]:
        value = source["source/" + row["path"]]
        assert (
            hashlib.sha1(
                b"blob " + str(len(value)).encode() + b"\0" + value
            ).hexdigest()
            == row["git_blob_sha1"]
        )
    assert raw["qualify_runtime.py"] == source["qualify_runtime.py"]
    assert raw["PLAN.json"] == source["PLAN.json"]
    read = lambda name: json.loads(raw[name])
    inputs = read("inventory/INPUTS.json")
    manifest = read("inventory/RUNTIME_MANIFEST.json")
    assert digest(manifest) == MANIFEST_SHA
    assert len(manifest["files"]) == 19962
    assert (
        sum(row["size"] for row in manifest["files"])
        == manifest["total_bytes"]
        == 1342848370
    )
    assert digest(manifest["files"]) == manifest["inventory_sha256"]
    assert len(canonical(manifest)) == 3990447
    material_count = 0
    original = source[
        "source/qualification/paired-consumer-circuit-20261123/CONSUMER_CIRCUIT_ORIGINALS.zip"
    ]
    assert (
        hashlib.sha256(original).hexdigest()
        == "08640f268030dbb74b97cc63f1631e510848c99b8522231314b1f2a9b5c83099"
    )
    with zipfile.ZipFile(io.BytesIO(original)) as archive:
        for name, value in raw.items():
            if name.startswith("materials/"):
                assert value == archive.read("original/" + name)
                material_count += 1
    assert material_count == 14
    observations, x_rows, y_rows, states = [], [], [], []
    all_calls, loads = [], []
    max_error = 0.0
    for index, stage in enumerate(("append-1", "append-2")):
        state = read(stage + "/fit/ROUTER_STATE.json")
        bundle = read(stage + "/fit/BUNDLE.json")
        resume = read(stage + "/fit/RESUME.json")
        result = read(stage + "/RESULT.json")
        caller = read(stage + ".CALLER_PINS.json")
        assert state["bundle"] == bundle
        assert (
            digest(bundle)
            == state["bundle_digest"]
            == resume["bundle_digest"]
            == caller["bundle"]
        )
        assert (
            digest(state)
            == resume["state_digest"]
            == result["state_digest"]
            == caller["state"]
        )
        assert state["parent_state_digest"] == (
            None if not states else digest(states[-1])
        )
        assert bundle["parent"] == (None if not states else states[-1]["bundle_digest"])
        inner = state["router_state"]
        assert (
            digest(inner)
            == state["router_state_digest"]
            == bundle["router"]["incremental_state_digest"]
        )
        assert digest(bundle["router"]) == bundle["router_sha256"]
        runtime = bundle["runtime_binding"]
        assert (
            runtime["artifacts"] == manifest
            and runtime["runtime_closure_complete"] is False
        )
        assert runtime["packages"] == [
            "numpy",
            "torch",
            "transformers",
            "peft",
            "tokenizers",
            "safetensors",
        ]
        names = [
            "circuit_bundle.py",
            "circuit_contract.py",
            "circuit_router.py",
            "coding_sft.py",
            "chat_protocol.py",
            "data.py",
            "circuit_router_online.py",
            "circuit_bundle_online.py",
        ]
        source_hashes = {
            Path(path).name: row["sha256"]
            for path, row in frozen["files"].items()
            if Path(path).name in names
        }
        binding = {
            "schema": "hepta.circuit-execution-binding.v2",
            "sources": source_hashes,
            "artifact_verifier_sha256": frozen["files"][
                "scripts/cell_experiments/runtime_artifacts.py"
            ]["sha256"],
            "runtime_binding": runtime,
        }
        plan = bundle["router"]["plan"]
        assert digest(binding) == plan["execution_binding_digest"]
        record = inputs["records"][index]
        assert (
            record["authorization"]["training_allowed"] is True
            and record["origin_kind"] == "curated_development"
        )
        search = read(stage + "/fit/batch/SEARCH.json")
        calls = read(stage + "/ACTUAL_CALLS.json")
        assert len(calls["calls"]) == search["search_model_calls"] == 4
        assert len(calls["loads"]) == 2 and len(search["observations"]) == 2
        flattened = []
        values = []
        for row in search["observations"]:
            result_graph = read(stage + "/fit/batch/" + row["result_path"])
            assert digest(result_graph) == row["result_digest"]
            assert row["task_id"] == record["task_id"]
            nodes = result_graph["nodes"]
            assert len(nodes) == 2
            actual_success = (
                json.loads(nodes[-1]["output"]["answer"])
                == record["task"]["verifier"]["parameters"]["expected"]
            )
            assert actual_success == result_graph["success"] == row["success"]
            cost = row["cost"]
            utility = (
                int(actual_success)
                - plan["output_token_penalty"]
                * cost["output_tokens"]
                / (
                    inputs["budget"]["model_calls"]
                    * inputs["budget"]["max_output_tokens_per_call"]
                )
                - plan["model_call_penalty"]
                * cost["model_calls"]
                / inputs["budget"]["model_calls"]
            )
            assert utility == row["utility"]
            values.append(utility)
            observations.append(
                {
                    "record_id": record["record_id"],
                    "graph_id": row["graph_id"],
                    "answer": nodes[-1]["output"]["answer"],
                    "success": actual_success,
                    "utility": utility,
                }
            )
            flattened.extend(nodes)
        for call, node in zip(calls["calls"], flattened, strict=True):
            assert call["answer"] == node["output"]["answer"]
            assert call["output_ids"] == node["output"]["output_ids"]
            assert call["model_digest"] == digest(inputs["models"][node["cell_id"]])
            assert call["input_ids_sha256"] == digest(node["output"]["input_ids"])
        x_rows.append(features(record["task"]["input"], plan["feature_dimensions"]))
        y_rows.append(values)
        x, y = np.array(x_rows), np.array(y_rows)
        np.testing.assert_allclose(inner["gram"], x.T @ x, rtol=1e-13, atol=1e-13)
        np.testing.assert_allclose(inner["rhs"], x.T @ y, rtol=1e-13, atol=1e-13)
        np.testing.assert_allclose(inner["yty"], y.T @ y, rtol=1e-13, atol=1e-13)
        design = np.vstack([x, np.sqrt(plan["ridge"]) * np.eye(x.shape[1])])
        target = np.vstack([y, np.zeros((x.shape[1], len(inputs["graphs"])))])
        oracle = np.linalg.lstsq(design, target, rcond=None)[0].T
        error = float(np.max(np.abs(oracle - np.array(inner["weights"]))))
        max_error = max(max_error, error)
        assert error < 1e-12
        assert inner["weights"] == bundle["router"]["weights"]
        assert [row["record_digest"] for row in inner["rows"]] == [
            digest(row) for row in inputs["records"][: index + 1]
        ]
        assert read(stage + "/fit/ONLINE_SEARCH.json")["prior_rows_regenerated"] == 0
        assert (
            result["state_bytes"]
            == len(raw[stage + "/fit/ROUTER_STATE.json"])
            < 8 * 1024**2
        )
        states.append(state)
        all_calls.extend(calls["calls"])
        loads.extend(calls["loads"])
    prediction_calls = read("predict/ACTUAL_CALLS.json")
    all_calls.extend(prediction_calls["calls"])
    loads.extend(prediction_calls["loads"])
    assert len(all_calls) == 12 and len(loads) == 6
    parameter_hashes = defaultdict(set)
    for load in loads:
        assert load["devices"] == ["cpu"] and load["parameters"] == 1224
        parameter_hashes[load["model_digest"]].add(load["loaded_parameter_sha256"])
    assert len(parameter_hashes) == 2 and all(
        len(values) == 1 for values in parameter_hashes.values()
    )
    bundle = states[-1]["bundle"]
    weights = np.array(bundle["router"]["weights"])
    quality = []
    for row, record in zip(
        read("predict/PREDICTIONS.json"), inputs["records"], strict=True
    ):
        prediction = row["prediction"]
        scores = weights @ features(
            record["task"]["input"], bundle["router"]["plan"]["feature_dimensions"]
        )
        picked = min(
            range(len(scores)),
            key=lambda i: (-float(scores[i]), inputs["graphs"][i]["graph_id"]),
        )
        assert (
            prediction["circuit_trace"]["graph"]["graph_id"]
            == inputs["graphs"][picked]["graph_id"]
        )
        assert prediction["loaded_model_digest"] == digest(bundle)
        success = (
            json.loads(prediction["answer"])
            == record["task"]["verifier"]["parameters"]["expected"]
        )
        assert success == row["verification"]["success"]
        quality.append(
            {
                "record_id": record["record_id"],
                "answer": prediction["answer"],
                "success": success,
            }
        )
    run = read("RESULTS.json")
    assert run["status"] == "ENGINEERING_RUNTIME_BOUND_PATH_VERIFIED"
    assert len({row["pid"] for row in run["children"]}) == 4
    assert all(row["returncode"] == 0 for row in run["children"])
    assert read("POST_RUN_CHECK.json")["runtime_checked_after_all_generation"] is True
    report = {
        "status": "PASS",
        "schema": "hepta.runtime-bound-independent-evidence-audit.v1",
        "source_files_matching_published_candidate": 37,
        "indexed_original_evidence_files": len(raw) - 1,
        "runtime_inventory_files": len(manifest["files"]),
        "declared_runtime_bytes": manifest["total_bytes"],
        "runtime_manifest_bytes": len(canonical(manifest)),
        "runtime_manifest_sha256": digest(manifest),
        "model_material_files_equal_original_archive": material_count,
        "actual_retained_neural_generation_calls": len(all_calls),
        "original_loader_calls": len(loads),
        "all_loaded_models_cpu_with_1224_parameters": True,
        "loaded_parameter_hashes_stable_across_three_processes": True,
        "state_chain_and_independent_pins_valid": True,
        "execution_binding_reconstructed_from_source_and_runtime": True,
        "max_coefficient_difference_from_independent_augmented_lstsq": max_error,
        "reconstructed_graph_outcomes": observations,
        "quality": quality,
        "old_training_rows_regenerated": 0,
        "outer_wall_seconds": run["outer_wall_seconds"],
        "sum_child_cpu_seconds": sum(
            row["child_cpu_seconds"] for row in run["children"]
        ),
        "independent_holdout_rows": 0,
        "implementation_imported": False,
        "new_neural_generations": 0,
        "numpy_version": np.__version__,
        "scientific_qualification": False,
        "runtime_closure_complete": False,
        "speedup_claim": False,
    }
    with arguments.output.open("x") as target:
        json.dump(report, target, indent=2, sort_keys=True)
        target.write("\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
