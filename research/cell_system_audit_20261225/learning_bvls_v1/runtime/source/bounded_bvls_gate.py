"""Narrow admission for one new BVLS integration; no old study GO is accepted."""
import pathlib

from bindings import MAX_ACTIVE_NS, PROTOCOL, require, integer, token, pin, pinned, decode
from science_gate import admit_sources
from storage_contract import qualified_a2

SEED = 20261223101
UNIT = "box_lsq:" + str(SEED)
FIT_PHASE = "a4.a3.s0.bounded_bvls.g1.fit"
BASE_INPUTS_SHA = "ddd6bfbc36e32c987df8569113fb686c5cdfd85be6234448c1d1fc52b6d88abb"
BASE_MANIFEST_SHA = "bd02fc7f6d35c0682084cd510229203647a80009599542f649aa245be4db08e7"
CHANGED = {
    "source/feature_native.py":
        "aab8fec99a5b31771f11deb4fd9089c12bf924d411bc6ed2443551cdaa955a54",
    "source/native_science_child.py":
        "5dc467081bf05c715bd0256b0fddb6c099c2143036a63886ed149c4d7099690b",
}
ADDED = {"source/bounded_bvls_gate.py", "source/bounded_bvls_entry.py"}
COPIED_FIELDS = (
    "a2_binary", "a2_capacity_admission", "a2_parent_qualification",
    "a2_qualification", "a2_source_manifest", "baseline_dependencies",
    "curator_result", "encoding_files", "libraries", "python", "runtime_owner_contract",
)
SCOPE = {
    "seed": SEED, "learning_generation": 1, "parent_mode": "new_actual_parent",
    "parent_role": "V1", "parent_window_count": 16, "training_role": "T1",
    "training_rows": 256, "training_Reader_calls": 0, "eligibility_calls": 256,
    "solver_attempts": 1, "candidate_Reader_calls": 0, "E_reads": 0,
    "unit_active_limit_ns": MAX_ACTIVE_NS, "unit_output_limit_bytes": 512*1024*1024,
    "memory_limit_bytes": 2*1024*1024*1024, "automatic_retries": 0,
    "selection_or_adoption": False, "resume_failed_study": False,
}


def _members(manifest):
    rows = manifest["files"]
    result = {row["path"]: (row["bytes"], row["sha256"]) for row in rows}
    require(len(result) == len(rows), "one frozen identity per source member")
    return result


def admit(config_pin, go_pin, source_root):
    config = decode(pinned(config_pin, 1048576))
    go = decode(pinned(go_pin, 65536))
    require(config["schema"] == "hepta.learn.bvls-integration-inputs.v1"
            and config["scope"] == SCOPE and config["protocol_sha256"] == PROTOCOL,
            "one new bounded BVLS scope, never an old formal study continuation")
    require(go["schema"] == "hepta.learn.bvls-integration-go.v1"
            and go["status"] == "GO" and go["stage"] == "bounded_bvls_one_generation"
            and go["execution_inputs_sha256"] == config_pin["sha256"]
            and go["source_manifest_sha256"] == config["source_manifest"]["sha256"]
            and go["scope"] == SCOPE,
            "separately frozen narrow execution grant")
    source_root = pathlib.Path(source_root)
    require(source_root.is_absolute() and source_root == pathlib.Path(config["source_root"]),
            "same new complete source root")
    require(config["base_execution_inputs"]["sha256"] == BASE_INPUTS_SHA,
            "exact preserved V4 input identity")
    base = decode(pinned(config["base_execution_inputs"], 1048576))
    require(base["source_manifest"]["sha256"] == BASE_MANIFEST_SHA,
            "exact preserved V4 source identity")
    previous = decode(pinned(base["source_manifest"], 1048576))
    current = admit_sources(source_root, config["source_manifest"])
    old_members, new_members = _members(previous), _members(current)
    require(set(new_members) == set(old_members) | ADDED, "only two added narrow-entry sources")
    for name, identity in old_members.items():
        if name in CHANGED:
            require(new_members[name][1] == CHANGED[name], "exact reviewed isolated source change")
        else:
            require(new_members[name] == identity, "unchanged original source member: " + name)
    require(all(config[name] == base[name] for name in COPIED_FIELDS),
            "same actual qualified binary, libraries, data, encodings and dependencies")
    shared_pin = config["original_shared_inputs"]
    require(pathlib.Path(shared_pin["path"])
            == pathlib.Path(base["output_directory"]) / "SHARED_INPUTS.json",
            "actual original shared-input identity")
    shared = decode(pinned(shared_pin, 1048576))
    require(config["frozen_schedule"] == shared["schedules"][str(SEED)],
            "the actual original fixed seed schedule, no new PRNG draw")
    pinned(config["frozen_schedule"], 65536)
    token(config["study_id"], "new bounded experiment identity")
    token(config["logical_cell_id"], "declared logical cell identity")
    require(config["study_id"] != base["study_id"]
            and source_root != pathlib.Path(base["source_root"]), "fresh experiment/source namespace")
    start = integer(config["owner_valid_from_ms"], 0, (1 << 63)-1, "new frozen lease start")
    integer(config["owner_expires_ms"], start+1, start+72*3600*1000, "bounded frozen lease")
    output, transport = (pathlib.Path(config[name]) for name in
                         ("output_directory", "transport_root"))
    require(output.is_absolute() and transport.is_absolute()
            and not output.is_relative_to(transport)
            and not transport.is_relative_to(output), "separate new absolute evidence/socket roots")
    protected = (
        pathlib.Path(base["output_directory"]), pathlib.Path(base["source_root"]),
        pathlib.Path(base["curator_result"]["path"]).parent,
        pathlib.Path(config["base_execution_inputs"]["path"]).parent, source_root,
    )
    require(all(not source_root.resolve().is_relative_to(root.resolve())
                for root in protected[:-1]), "new source tree stays outside historical roots")
    require(all(not path.resolve().is_relative_to(root.resolve())
                for path in (output, transport) for root in protected),
            "new outputs never enter historical evidence, controls, data or source trees")
    qualified_a2(config)
    return config


def admit_native(dispatch_pin, source_root):
    dispatch = decode(pinned(dispatch_pin, 65536))
    require(dispatch["schema"] == "hepta.learn.har.a4-native-dispatch.v2"
            and dispatch["attempt"] == 1 and dispatch["automatic_retries"] == 0
            and dispatch["role"] == "eligibility" and dispatch["stage"] == "train"
            and dispatch["learning_generation"] == 1 and dispatch["unit"] == UNIT
            and dispatch["phase_id"] == FIT_PHASE,
            "one first-generation eligibility call in the fixed new phase")
    ordinal = integer(dispatch["ordinal"], 0, 255, "one of the 256 original-order T1 rows")
    config = admit(dispatch["execution_inputs"], dispatch["execution_go"], source_root)
    require(dispatch["source_manifest"] == config["source_manifest"]
            and dispatch["library"] == config["libraries"]["eligibility"],
            "actual admitted source and unchanged eligibility ELF")
    phase = pathlib.Path(config["output_directory"]) / "units/a3.s0" / ("phase." + FIT_PHASE)
    directory = phase / f"eligibility.{ordinal:03d}"
    require(pathlib.Path(dispatch_pin["path"]) == directory / "DISPATCH.json"
            and pathlib.Path(dispatch["input"]["path"]) == directory / "INPUT.bin"
            and pathlib.Path(dispatch["provenance"]["path"]) == directory / "INPUT_PROVENANCE.json",
            "one immutable actual call directory per ordinal")
    context = decode(pinned(dispatch["provenance"], 65536))
    require(context["schema"] == "hepta.learn.har.a4-feature-context.v2"
            and context["unit"] == UNIT and context["learning_generation"] == 1
            and context["ordinal"] == ordinal
            and context["training_Reader_calls_for_this_row"] == 0
            and context["actual_reader_result_for_this_training_row"] is None,
            "actual feature-only T1 context")
    require(pathlib.Path(context["feature_batch"]["path"]) == phase / "FEATURE_BATCH_BINDING.json"
            and pathlib.Path(context["actual_parent_input"]["path"])
                == phase.parent / "a2.a3.s0.g1.vp.p.000.INPUT.json",
            "this new feature batch and this new actual parent")
    clock = dispatch["original_clock"]
    start = decode(pinned(pin(pathlib.Path(config["output_directory"])
                              / "INTEGRATION_START.json", 65536), 65536))
    origin = start["original_start"]
    require(clock["kind"] == "CLOCK_MONOTONIC"
            and start["execution_inputs"] == dispatch["execution_inputs"]
            and start["execution_go"] == dispatch["execution_go"]
            and clock["boot_id"] == origin["boot_id"]
            and clock["time_namespace"] == origin["time_namespace"]
            and origin["monotonic_ns"] <= clock["started_ns"] < clock["deadline_ns"]
            and clock["deadline_ns"] == origin["monotonic_ns"] + MAX_ACTIVE_NS,
            "unchanged absolute bounded deadline")
    return dispatch, config
