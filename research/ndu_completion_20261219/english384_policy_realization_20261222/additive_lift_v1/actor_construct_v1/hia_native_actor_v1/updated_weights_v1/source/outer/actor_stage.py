"""Updated data and retained original ELF; no re-emission or training."""
from __future__ import annotations
import json
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from actor_outer_io import (
    ROOT, SOURCE, INPUTS, TRANSPORT, PYTHON, LINKER, Guard, need, pin, encoded,
    fresh_output, load_contracts, source_check, observed_runtime_check,
    selector_check, install_paths, loaded_snapshot, snapshot_unchanged,
    admit_h_acceptance,
)

MODES = {"prepare": (150, "prepare_v1"), "native": (50, "native_v1"),
         "reference": (90, "reference_v1")}


def prior_stage(guard, acceptance, phase, policy):
    admit_h_acceptance(acceptance, phase, policy)
    if phase == "materialize":
        raw, observed = guard.read(
            TRANSPORT / "MATERIALIZATION_RECEIPT.json", acceptance["result"])
        value = json.loads(raw)
        need(value["complete"] is True and value["root"] == str(ROOT)
             and value["source_count"] == policy["source_count"]
             and value["input_count"] == 11, "complete new materialization")
        need(acceptance["stdout"] == pin(raw), "actual materialization stdout")
        return value
    directory = ROOT / (phase + "_v1")
    raw, result_observed = guard.read(directory / "RESULT.json", acceptance["result"])
    mfraw, _ = guard.read(directory / "OUTPUT_MANIFEST.json", acceptance["manifest"])
    value, manifest = json.loads(raw), json.loads(mfraw)
    need(value["complete"] is True and value["phase"] == phase
         and value["first_error"] is None, "complete preceding stage result")
    names = set()
    for record in manifest["files"]:
        name = record["name"]
        need(name not in names and Path(name).name == name and record["complete"] is True,
             "complete unique prior output")
        names.add(name)
        _, info = guard.read(directory / name, record)
        need(info["metadata"] == record["metadata"], "preceding output metadata")
    need("RESULT.json" in names, "prior manifest includes result")
    if phase == "native":
        stdout, _ = guard.read(directory / "NATIVE_STDOUT.jsonl", acceptance["stdout"])
        need(value["native_stdout"] == pin(stdout), "whole original native H/stdout join")
    else:
        summary = encoded({"schema": "hepta.hia.actor-stage-summary.v1",
                           "phase": phase, "complete": True, "result": pin(raw)})
        need(acceptance["stdout"] == pin(summary), "original stage summary stdout")
    return value


def admit_inputs(guard, result, policy):
    from actor_fixed_inputs import admit_actual_inputs
    from english_pair_math import canonical
    state = {}
    result["input_admission"] = state
    registered, public = admit_actual_inputs(
        lambda name, expected: guard.read(INPUTS / name, expected)[0],
        canonical, guard.tick, state,
        guard.read(policy["parent"]["baseline_public"]["path"],
                   policy["parent"]["baseline_public"])[0])
    guard.save_json("INPUT_ADMISSION.json", state)
    return registered, public


def data_lineage_snapshot(guard, policy):
    inputs, parent = [], []
    for name, expected in policy["original_inputs"].items():
        _, info = guard.read(INPUTS / name, expected)
        inputs.append(info)
    for expected in policy["parent"]["fixed_files"]:
        path = Path(expected["path"])
        need(path.resolve(strict=True) == path, "exact original parent path")
        _, info = guard.read(path, expected)
        if "metadata" in expected:
            need(info["metadata"] == expected["metadata"], "original parent metadata")
        parent.append(info)
    return {"new_inputs": inputs, "fixed_parent_files": parent}


def before_environment(guard, freeze, policy, runtime, result):
    result["selectors_before"] = selector_check(policy)
    result["data_lineage_before"] = data_lineage_snapshot(guard, policy)
    result["source_before"] = source_check(guard, freeze)
    result["runtime_observed_before"] = observed_runtime_check(guard, runtime)
    guard.save_json("SOURCE_BEFORE.json", result["source_before"])
    guard.save_json("RUNTIME_OBSERVED_BEFORE.json", result["runtime_observed_before"])
    return {"source_files": len(result["source_before"]),
            "observed_runtime_files": len(result["runtime_observed_before"]),
            "selectors": result["selectors_before"]}


def after_environment(guard, freeze, policy, runtime, result, elf=None):
    result["selectors_after"] = selector_check(policy)
    result["data_lineage_after"] = data_lineage_snapshot(guard, policy)
    need(result["data_lineage_before"] == result["data_lineage_after"],
         "all successor inputs and retained parent files unchanged")
    result["source_after"] = source_check(guard, freeze)
    result["runtime_observed_after"] = observed_runtime_check(guard, runtime)
    need(result["source_before"] == result["source_after"]
         and result["runtime_observed_before"] == result["runtime_observed_after"],
         "all frozen source and observed runtime unchanged")
    if "loaded_before" in result:
        result["loaded_before_recheck"] = snapshot_unchanged(guard, result["loaded_before"])
    result["loaded_after"] = loaded_snapshot(guard, freeze, runtime, elf)
    result["loaded_after_recheck"] = snapshot_unchanged(guard, result["loaded_after"])
    guard.save_json("SOURCE_AFTER.json", result["source_after"])
    guard.save_json("RUNTIME_LOADED_AFTER.json", result["loaded_after"])
    return {"source_files": len(result["source_after"]),
            "observed_runtime_files": len(result["runtime_observed_after"]),
            "loaded_files": len(result["loaded_after"]["files"]),
            "actual_stdlib_extensions": result["loaded_after"]["actual_stdlib_extensions"]}


def parent_emission_outputs(guard, policy):
    parent = policy["parent"]
    raw, _ = guard.read(parent["manifest"]["path"], parent["manifest"])
    manifest = json.loads(raw)
    need(manifest["schema"] == "hepta.hia.actor-output-manifest.v1"
         and len(manifest["files"]) == 22, "exact accepted parent emission manifest")
    found, seen = [], set()
    for record in manifest["files"]:
        name = record["name"]
        need(name not in seen and Path(name).name == name
             and record["complete"] is True, "original emission output membership")
        seen.add(name)
        _, info = guard.read(Path(parent["root"]) / "emit_v1" / name, record)
        need(info["metadata"] == record["metadata"], "original emission full metadata")
        found.append(info)
    need({"RESULT.json", "ACTOR.so", "CORE_CANONICAL.json",
          "ACTOR_PARAMETERS.bin", "ACTOR_INPUT_ROWS.bin"} <= seen,
         "complete original emitted artifact and buffers")
    return found


def prepare_stage(guard, freeze, policy, runtime, acceptance, result):
    prior_stage(guard, acceptance, "materialize", policy)
    before_environment(guard, freeze, policy, runtime, result)
    parent = policy["parent"]
    accepted_raw, _ = guard.read(
        TRANSPORT / "PARENT_EMIT_ACCEPTANCE.json", parent["acceptance"])
    old_policy_raw, _ = guard.read(parent["policy"]["path"], parent["policy"])
    old_policy = json.loads(old_policy_raw)
    need(old_policy["root"] == parent["root"], "original parent policy root")
    accepted = admit_h_acceptance(json.loads(accepted_raw), "emit", old_policy)
    need(accepted["request_digest"] == parent["request_digest"]
         and accepted["start"]["job"]["id"] == parent["job_id"]
         and accepted["result"] == {k: parent["result"][k] for k in ("bytes", "sha256")}
         and accepted["manifest"] == {k: parent["manifest"][k] for k in ("bytes", "sha256")},
         "exact original HIA emission H and accepted output pins")
    old_result_raw, _ = guard.read(parent["result"]["path"], parent["result"])
    old_result = json.loads(old_result_raw)
    need(old_result["complete"] is True and old_result["first_error"] is None
         and old_result["phase"] == "emit"
         and old_result["emission"]["complete"] is True
         and old_result["target_calls"] == 0,
         "retained original HIA emitter/linker completion")
    need({k: old_result["emission"]["artifact"][k] for k in ("bytes", "sha256")}
         == {k: parent["elf"][k] for k in ("bytes", "sha256")},
         "same actually emitted ELF")
    need(pin(encoded({"schema": "hepta.hia.actor-stage-summary.v1",
                      "phase": "emit", "complete": True, "result": pin(old_result_raw)}))
         == accepted["stdout"], "original emission H stdout join")
    result["parent_emission_before"] = parent_emission_outputs(guard, policy)
    core, _ = guard.read(SOURCE / "actor/ACTOR_CORE.json", policy["core"])
    old_core, _ = guard.read(parent["core"]["path"], parent["core"])
    need(core == old_core, "same complete generic Core bytes")
    install_paths()
    from actor_fixed_inputs import save_native_inputs
    registered, public = admit_inputs(guard, result, policy)
    need(pin(public["packed_rows"]) == {
        k: parent["packed_rows"][k] for k in ("bytes", "sha256")},
         "all 240 native input rows are exactly the baseline binary")
    result["binary_materialization"] = {}
    save_native_inputs(registered, public, guard.save, guard.tick,
                       result["binary_materialization"])
    result["loaded_before"] = loaded_snapshot(guard, freeze, runtime)
    guard.save_json("RUNTIME_LOADED_BEFORE.json", result["loaded_before"])
    result["reused_elf"] = {k: parent["elf"][k] for k in ("path", "bytes", "sha256")}
    result["original_emission_H"] = {
        "job_id": parent["job_id"], "request_digest": parent["request_digest"]}
    result["emission_calls"] = result["compile_calls"] = result["target_calls"] = 0
    result["parent_emission_after"] = parent_emission_outputs(guard, policy)
    need(result["parent_emission_before"] == result["parent_emission_after"],
         "all 22 original emission outputs remain unchanged")
    after_environment(guard, freeze, policy, runtime, result)


class Tee:
    def __init__(self, stream, path, tick):
        self.stream, self.tick, self.count = stream, tick, 0
        self.fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
                          | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        self.buffer = self

    def write(self, raw):
        self.tick()
        need(type(raw) is bytes and self.count + len(raw) <= 1048576,
             "native original stream cap")
        offset = 0
        while offset < len(raw):
            n = os.write(self.fd, raw[offset:])
            need(n > 0, "whole native log append")
            offset += n
        self.stream.buffer.write(raw)
        self.count += len(raw)
        return len(raw)

    def flush(self):
        os.fsync(self.fd)
        self.stream.buffer.flush()

    def close(self):
        self.flush()
        os.close(self.fd)


def native_stage(guard, freeze, policy, runtime, acceptance, result):
    prepared = prior_stage(guard, acceptance, "prepare", policy)
    before_environment(guard, freeze, policy, runtime, result)
    install_paths()
    from actor_native_child import run
    from actor_numeric_interface import parse_complete_native_stdout
    directory = ROOT / "prepare_v1"
    config = {"schema": "hepta.hia.actor-native-inputs.v1",
              "elf": dict(prepared["reused_elf"])}
    for key, name in (("parameters", "ACTOR_PARAMETERS.bin"), ("rows", "ACTOR_INPUT_ROWS.bin")):
        record = next(x for x in prepared["binary_materialization"]["files"] if x["name"] == name)
        config[key] = {"path": str(directory / name), **record["pin"]}
    guard.save_json("INPUT_CONFIG.json", config)
    result["config"] = config
    result["loaded_before"] = loaded_snapshot(guard, freeze, runtime)
    guard.save_json("RUNTIME_LOADED_BEFORE.json", result["loaded_before"])
    previous_stdout = sys.stdout
    tee = Tee(previous_stdout, guard.output / "NATIVE_STDOUT.jsonl", guard.tick)
    code = None
    try:
        sys.stdout = tee
        code = run(config)  # Unchanged original child function; one actual ELF load.
    finally:
        sys.stdout = previous_stdout
        tee.close()
    raw, info = guard.read(guard.output / "NATIVE_STDOUT.jsonl", cap=1048576)
    guard.retain("NATIVE_STDOUT.jsonl", pin(raw))
    result["native_stdout"] = pin(raw)
    result["native_return_code"] = code
    need(code == 0, "actual fixed native child returned successfully")
    parsed = parse_complete_native_stdout(raw)
    result["native_summary"] = parsed["summary"]
    result["target_calls"] = parsed["summary"]["native_returns"]
    after_environment(guard, freeze, policy, runtime, result, config["elf"])


def reference_stage(guard, freeze, policy, runtime, acceptance, result):
    native = prior_stage(guard, acceptance, "native", policy)
    before_environment(guard, freeze, policy, runtime, result)
    install_paths()
    from actor_numeric_interface import compare_fixed240, parse_complete_native_stdout
    from english_pair_fit import critic_projections, critic_scores
    registered, public = admit_inputs(guard, result, policy)
    result["loaded_before"] = loaded_snapshot(guard, freeze, runtime)
    guard.save_json("RUNTIME_LOADED_BEFORE.json", result["loaded_before"])
    raw, _ = guard.read(ROOT / "native_v1/NATIVE_STDOUT.jsonl", acceptance["stdout"], 1048576)
    parsed = parse_complete_native_stdout(raw)
    need(parsed["start"]["elf"] == {k: native["config"]["elf"][k]
                                    for k in ("bytes", "sha256")},
         "original native stream and admitted emitted ELF")
    for key in ("elf", "rows", "parameters"):
        spec = native["config"][key]
        guard.read(spec["path"], spec)
    result["comparison"] = {}
    compare_fixed240(registered, public, parsed, critic_projections, critic_scores,
                     guard.tick, result["comparison"])
    guard.save_json("COMPARISON_240.json", result["comparison"])
    after_environment(guard, freeze, policy, runtime, result)
    result["target_calls"] = 0
    result["original_reader_calls"] = 1920


def main():
    need(len(sys.argv) == 8 and sys.argv[1] in MODES, "fixed stage and three whole pins")
    mode = sys.argv[1]
    expected = [{"bytes": int(sys.argv[i]), "sha256": sys.argv[i + 1]}
                for i in (2, 4, 6)]
    raw = sys.stdin.buffer.read(131073)
    need(len(raw) <= 131072, "bounded preceding H acceptance")
    acceptance = json.loads(raw)
    seconds, directory = MODES[mode]
    output = fresh_output(directory)
    guard = Guard(seconds, output)
    result = {"schema": "hepta.hia.actor-stage-result.v1", "phase": mode,
              "complete": False, "first_error": None,
              "target_calls": 0, "fits": 0, "encoder_forwards": 0,
              "teacher_calls": 0, "flow_calls": 0,
              "old_181_proof_applies": False,
              "whole_language_or_backend_refinement_proved": False,
              "root_final_acceptance": None}
    freeze = policy = runtime = None
    try:
        freeze, policy, runtime, contracts = load_contracts(guard, *expected)
        result["contracts"] = contracts
        guard.save("PRECEDING_H_ACCEPTANCE.json", raw)
        need(sys.executable == PYTHON and sys.version_info[:2] == (3, 14)
             and sys.flags.isolated == sys.flags.no_site == 1
             and sys.flags.dont_write_bytecode == 1,
             "actual admitted isolated interpreter")
        {"prepare": prepare_stage, "native": native_stage, "reference": reference_stage}[mode](
            guard, freeze, policy, runtime, acceptance, result)
        guard.tick()
        result["complete"] = True
    except BaseException as error:
        result["first_error"] = {"type": type(error).__name__, "message": str(error)}
        result["complete"] = False
        if mode == "native" and (output / "NATIVE_STDOUT.jsonl").is_file():
            try:
                guard.deadline = guard.begin + seconds + 5.0
                if not any(x["name"] == "NATIVE_STDOUT.jsonl" for x in guard.created):
                    prefix, _ = guard.read(output / "NATIVE_STDOUT.jsonl", cap=1048576)
                    guard.retain("NATIVE_STDOUT.jsonl", pin(prefix))
                    result["native_stdout_failure_prefix"] = pin(prefix)
            except BaseException as prefix_error:
                result["prefix_capture_error"] = str(prefix_error)
        if freeze is not None and "source_before" in result and "source_after" not in result:
            try:
                # Preserve a bounded failure recheck; no subsequent scientific work.
                guard.deadline = guard.begin + seconds + 5.0
                result["source_after_failure"] = source_check(guard, freeze)
                result["runtime_after_failure"] = observed_runtime_check(guard, runtime)
                result["selectors_after_failure"] = selector_check(policy)
                result["data_lineage_after_failure"] = data_lineage_snapshot(guard, policy)
            except BaseException as final_error:
                result["identity_after_failure_error"] = {
                    "type": type(final_error).__name__, "message": str(final_error)}
    result_pin = guard.finish(result, 5.0 if mode == "native" else 10.0)
    if mode != "native":
        summary = encoded({"schema": "hepta.hia.actor-stage-summary.v1",
                           "phase": mode, "complete": result["complete"],
                           "result": {k: result_pin[k] for k in ("bytes", "sha256")}})
        sys.stdout.buffer.write(summary)
        sys.stdout.buffer.flush()
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
