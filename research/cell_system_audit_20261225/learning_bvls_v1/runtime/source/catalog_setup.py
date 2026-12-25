"""One independently authorized curator child, charged to prospective setup."""
import pathlib
import time
from bindings import require, pin, pinned, decode, put_json
import process_once
import runtime_owner


def prepare(root, source_root, config, config_pin, study_go_pin):
    root, source_root = pathlib.Path(root), pathlib.Path(source_root)
    request = config["curator_catalog_request"]
    require(set(request) == {"go", "output", "maximum_active_ns"}
            and request["maximum_active_ns"] == 60_000_000_000,
            "one fixed independent curator request")
    directory = root / "curator-catalog"
    directory.mkdir()
    output = directory / "CURATOR_CATALOG.json"
    require(pathlib.Path(request["output"]) == output, "original catalog destination")
    curator_go = decode(pinned(request["go"], 65536))
    require(curator_go["schema"] == "hepta.learn.har.a4-curator-catalog.go.v1"
            and curator_go["status"] == "GO" and curator_go["role"] == "independent_curator"
            and curator_go["model_calls"] == curator_go["training_updates"] == 0
            and curator_go["maximum_active_ns"] == request["maximum_active_ns"]
            and curator_go["source_manifest_sha256"] == config["source_manifest"]["sha256"]
            and curator_go["curator_result_sha256"] == config["curator_result"]["sha256"]
            and curator_go["output"] == str(output)
            and curator_go["label_identity_export_authorized"] is True,
            "separate root authorization for curator label hashes only")
    owner = runtime_owner.observed()
    deadline = time.monotonic_ns() + request["maximum_active_ns"]
    original = put_json(directory / "INPUT.json", {
        "schema": "hepta.learn.har.a4-curator-child-input.b1",
        "execution_inputs": config_pin, "study_go": study_go_pin,
        "curator_go": request["go"], "source_root": str(source_root),
        "original_controller": owner, "original_deadline_ns": deadline,
        "output": str(output), "attempt": 1,
        "reader_calls": 0, "native_calls": 0, "training_updates": 0,
    }, 65536)
    child = source_root / "source/curator_catalog_child.py"
    actual = process_once.execute(directory=directory,
        executable_pin=config["python"],
        args=["-I", "-B", str(child), "--input", original["path"],
              "--input-sha256", original["sha256"]],
        deadline_ns=deadline, context_pin=original)
    require(actual["result"]["status"] == "COMPLETE"
            and actual["result"]["actual_child_exit_observed"] is True
            and actual["result"]["returncode"] == 0,
            "the original curator child must finish; no retry or substituted result")
    result_pin = pin(directory / "CURATOR_RESULT.json", 65536)
    result = decode(pinned(result_pin, 65536))
    require(result["status"] == "COMPLETE" and result["original_input"] == original
            and result["curator_go"] == request["go"]
            and result["catalog"]["path"] == str(output)
            and result["reader_calls"] == result["native_calls"] == result["training_updates"] == 0,
            "same actual independently produced catalog")
    pinned(result["catalog"], 1048576)
    require(time.monotonic_ns() < deadline, "catalog parsing also fits original setup deadline")
    put_json(directory / "PARENT_RETAINED.json", {
        "original_input": original, "actual_process": actual["pin"],
        "actual_result": result_pin, "catalog": result["catalog"],
        "charged_as": "prospective_shared_science",
        "learner_E_features_or_labels_opened_here": False,
        "not_a_model_execution": True,
    }, 65536)
    require(time.monotonic_ns() < deadline, "catalog retention fits original deadline")
    return result["catalog"]
