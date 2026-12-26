"""Execution admission for this research harness only; no production authority."""
import pathlib
from bindings import require, pinned, decode, read, sha, ARMS, SEEDS, PROTOCOL
from prospective_accounting import MODE

def admit_sources(root, manifest_pin):
    root = pathlib.Path(root)
    manifest = decode(pinned(manifest_pin,1048576))
    require(manifest["schema"] == "hepta.learn.har.a4-sources.v2"
            and manifest["scientific_protocol_sha256"] == PROTOCOL,
            "exact complete reviewed scientific source manifest")
    paths = set()
    for row in manifest["files"]:
        relative = pathlib.PurePosixPath(row["path"])
        require(not relative.is_absolute() and ".." not in relative.parts
                and row["path"] not in paths, "unique contained source member")
        raw = read(root.joinpath(*relative.parts),16*1048576)
        require(len(raw) == row["bytes"] and sha(raw) == row["sha256"],
                "actual frozen source bytes")
        paths.add(row["path"])
    require("source/science_gate.py" in paths and "source/native_science_child.py" in paths,
            "actual science child and gate are frozen members")
    return manifest

def admit_study_header(config_pin, go_pin, source_root):
    config = decode(pinned(config_pin,1048576))
    go = decode(pinned(go_pin,65536))
    manifest_pin = config["source_manifest"]
    admit_sources(source_root,manifest_pin)
    units = [f"{arm}:{seed}" for arm in ARMS for seed in SEEDS]
    require(config["schema"] == "hepta.learn.har.a4-execution-inputs.b1"
            and config["protocol_sha256"] == PROTOCOL and config["unit_order"] == units
            and config["learning_generations"] == [1,2]
            and config["normalizer_shared_across_all_units"] is True
            and config["accounting_mode"] == MODE
            and not any(k in config for k in ("prior_shared_cost_projection",
                                               "prior_shared_science_receipts",
                                               "prior_engineering_receipts")),
            "original entire study denominator and shared preprocessing")
    require(go["schema"] == "hepta.learn.har.a4-execution-go.b1"
            and go["status"] == "GO" and go["stage"] == "fixed_har_study"
            and go["source_manifest_sha256"] == manifest_pin["sha256"]
            and go["execution_inputs_sha256"] == config_pin["sha256"]
            and go["protocol_sha256"] == PROTOCOL and go["unit_order"] == units
            and go["unit_active_limit_ns"] == 1_200_000_000_000
            and go["unit_output_limit_bytes"] == 128*1024*1024
            and go["memory_limit_bytes"] == 2*1024*1024*1024
            and go["training_reader_limit_per_generation"] == 1024
            and go["automatic_retries"] == 0
            and go["E_release_requires_all112_original_terminals"] is True
            and go["accounting_mode"] == MODE
            and go["accounting_contract"] == config["accounting_contract"]
            and go["frozen_asset_manifest"] == config["frozen_asset_manifest"]
            and go["historical_cost_inventory"] == config["historical_cost_inventory"]
            and go["historical_raw_to_result_cost_complete"] is False
            and go["curator_catalog_go"] == config["curator_catalog_request"]["go"],
            "exact separately reviewed scientific execution GO, not the old A1 artificial GO")
    return config

def admit_study(config_pin, go_pin, source_root):
    config = admit_study_header(config_pin, go_pin, source_root)
    q = decode(pinned(config["a2_qualification"],1048576))
    require(q["status"] == "PASS" and q["original_child"]["returncode"] == 0
            and q["original_result"]["confirmed_reader_calls_from_original_checked_artifacts"] == 133
            and q["original_result"]["phase_checks_completed"] == 30
            and q["original_terminal_deadline_gate"]["status"] == "PASS"
            and q["source_manifest_sha256"] == config["a2_source_manifest"]["sha256"]
            and q["binary_sha256"] == config["a2_binary"]["sha256"],
            "actual complete qualified A2 source/binary, never inherit V7/V8 failure")
    return config

def admit_native(dispatch_pin, source_root):
    dispatch = decode(pinned(dispatch_pin,65536))
    require(dispatch["schema"] == "hepta.learn.har.a4-native-dispatch.v2"
            and dispatch["attempt"] == 1 and dispatch["automatic_retries"] == 0
            and dispatch["role"] in ("eligibility","update")
            and dispatch["stage"] == "train" and dispatch["learning_generation"] in (1,2),
            "one declared training native attempt")
    config = admit_study(dispatch["execution_inputs"],dispatch["execution_go"],source_root)
    require(dispatch["unit"] in config["unit_order"]
            and dispatch["source_manifest"] == config["source_manifest"]
            and dispatch["library"] == config["libraries"][dispatch["role"]],
            "same original unit and actual qualified library")
    context = decode(pinned(dispatch["provenance"],65536))
    require(context["unit"] == dispatch["unit"]
            and context["learning_generation"] == dispatch["learning_generation"],
            "actual scientific context belongs to the dispatched unit")
    return dispatch,config
