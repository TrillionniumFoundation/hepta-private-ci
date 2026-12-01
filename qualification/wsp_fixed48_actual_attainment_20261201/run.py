"""One explicitly authorized B0 research-clone attainment, with complete old inputs."""
import time
START_CPU, START_WALL = time.process_time(), time.monotonic()
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import traceback


def main():
    protocol_path, protocol_sha, inputs_path, output_path = sys.argv[1:]
    raw_protocol = Path(protocol_path).read_bytes()
    if hashlib.sha256(raw_protocol).hexdigest() != protocol_sha:
        raise ValueError("frozen actual protocol bytes")
    protocol = json.loads(raw_protocol)
    if protocol["status"] != "FROZEN_FOR_ONE_LOCAL_STUDY":
        raise ValueError("DRAFT is not an executable original-input study")
    here = Path(__file__).resolve().parent
    for name, expected in protocol["source_files"].items():
        if Path(name).name != name:
            raise ValueError("bounded flat source closure")
        raw = (here / name).read_bytes()
        if dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()) != expected:
            raise ValueError("entire operational source differs")
    if any(name in sys.modules for name in
           ("numpy", "attainment", "attainment_io", "numeric", "data_contract",
            "value_graph", "exact_dag_certificate", "policy_cell")):
        raise ValueError("fresh authenticated scientific namespace required")
    if not sys.dont_write_bytecode or list(os.sched_getaffinity(0)) != [protocol["affinity_cpu"]]:
        raise ValueError("original -B and one declared CPU")
    for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        if os.environ.get(variable) != "1":
            raise ValueError("each native threadpool environment fixed to one")
    resource.setrlimit(resource.RLIMIT_CPU, tuple(protocol["entry_cpu_rlimit"]))
    resource.setrlimit(resource.RLIMIT_AS, (protocol["entry_address_space_bytes"],) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20,) * 2)
    if shutil.disk_usage(Path(output_path).parent).free < protocol["free_bytes_required"]:
        raise OSError("fixed free-space admission")
    from attainment_io import digest, encoded, gunzip_json, owner_archive, parsed, pin, read, save_json
    inputs_raw = read(inputs_path, protocol["input_manifest"], 1 << 20)
    config = parsed(inputs_raw)
    if set(config) != {"original_root", "hidden", "reconstruction_archive", "system", "candidate_q",
                       "projection_result", "runtime_profile", "numeric_reader"}:
        raise ValueError("fixed eight input locations")
    output = Path(output_path)
    output.mkdir(mode=0o700)
    report = dict(schema="hepta-fixed48-B0-attainment-actual-v1", status="FAILED", stage="SOURCE_AUTHENTICATED",
        protocol_sha256=protocol_sha, work={}, worlds=[], artifacts={}, error=None,
        scope=dict(research_B0_clone=True, original_R0_gate_changed=False, production_adoption=False,
                   new_solver_calls=0, new_hidden_forwards=0, new_graphs=0, new_worlds=0,
                   fresh_quality_claim=False, candidate_selection_or_scaling=False,
                   teacher_optimal_DPs_recomputed=0, all_state_optimal_actions_claim=False),
        old_target_provenance="Original exact fixed-B target computation and whole archived bytes; not reoptimized here.")
    work = report["work"]

    def budget():
        if (time.process_time() - START_CPU > protocol["body_budget"]["cpu_seconds"]
                or time.monotonic() - START_WALL > protocol["body_budget"]["wall_seconds"]):
            raise TimeoutError("whole scientific body including admission/imports")

    def stage(name):
        report["stage"] = name
        raw = encoded(dict(stage=name, work=work))
        path = output / "PROGRESS.jsonl"
        if path.exists() and path.stat().st_size + len(raw) > 1 << 20:
            raise ValueError("progress byte cap")
        with path.open("ab") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        budget()

    def normalize(capsule):
        return {k: v for k, v in capsule.items() if k not in ("mxcsr_hex", "scope", "cpu_affinity")}

    runtime = None
    before = None
    try:
        report["artifacts"]["INPUTS.original.json"] = save_json(output, "INPUTS.original.json", config)
        if (output / "INPUTS.original.json").read_bytes() != inputs_raw:
            raise ValueError("exact canonical private input manifest")
        whole = {}
        for key, expected in protocol["auxiliary_inputs"].items():
            budget()
            whole[key] = read(config[key], expected, 16 << 20)
        original_root = Path(config["original_root"])
        original_protocol_raw = read(original_root / "ORIGINAL_PROTOCOL.json", protocol["original_protocol"], 1 << 20)
        original = parsed(original_protocol_raw)
        spec = original["fits"]["53"]
        if len(spec["graphs"]) != 32:
            raise ValueError("original32 GEN specification")
        original_raw = {}
        for relative, expected in protocol["original_files"].items():
            budget()
            original_raw[relative] = read(original_root / relative, expected, 1 << 20)
        requested = {spec["model"]["path"]: {k: spec["model"][k] for k in ("bytes", "sha256")}}
        requested.update({x["graph"]["path"]: {k: x["graph"][k] for k in ("bytes", "sha256")}
                          for x in spec["graphs"]})
        if requested != protocol["original_files"]:
            raise ValueError("complete original33 input identities")
        if pin(whole["hidden"]) != {k: spec["hidden"][k] for k in ("bytes", "sha256")}:
            raise ValueError("exact original whole cached H")
        old_members = owner_archive(whole["reconstruction_archive"])
        old_result = parsed(old_members["RESULT.json"])
        if pin(old_members["RESULT.json"]) != protocol["old_reconstruction_result"]:
            raise ValueError("original complete reconstruction result")
        if old_result["original_inputs"]["ORIGINAL_PROTOCOL.json"] != protocol["original_protocol"]:
            raise ValueError("same original universe")
        for relative, expected in requested.items():
            if old_result["original_inputs"][relative] != expected:
                raise ValueError("same model and graphs in old target provenance")
        if old_result["original_inputs"][spec["hidden"]["path"]] != pin(whole["hidden"]):
            raise ValueError("same old hidden target provenance")
        legacy = dict(result=old_result, expected_word_pins=protocol["old_expected_word_pins"],
                      arrays={}, records={})
        for item in spec["graphs"]:
            index = item["world_index"]
            legacy["arrays"][index] = old_members["WORLD_" + str(index) + ".npz"]
            legacy["records"][index] = parsed(old_members["WORLD_" + str(index) + ".json"])
        system = parsed(whole["system"])
        if (system["fit"] != 53 or system["rows"] != 657 or system["dimensions"] != 147
                or system["matrix_sha256"] != protocol["old_expected_word_pins"]["matrix_sha256"]
                or system["outer_rhs_sha256"] != protocol["old_expected_word_pins"]["outer_rhs_sha256"]
                or system["inner_rhs_sha256"] != protocol["old_inner_rhs_sha256"]
                or digest(encoded(system["identities"])[:-1]) != protocol["old_expected_word_pins"]["row_identity_sha256"]):
            raise ValueError("same selected657 system")
        work["whole_auxiliary_files_authenticated"] = len(whole)
        work["whole_original_files_authenticated"] = len(original_raw) + 1
        work["old_owner_archive_members_authenticated"] = len(old_members)
        stage("ALL_INPUT_BYTES_AUTHENTICATED")
        import numeric as runtime
        before = runtime.runtime_record(config["numeric_reader"], protocol["auxiliary_inputs"]["numeric_reader"]["sha256"])
        report["artifacts"]["NUMERIC_BEFORE.json"] = save_json(output, "NUMERIC_BEFORE.json", before)
        prior_profile = parsed(whole["runtime_profile"])
        if (normalize(before) != normalize(prior_profile["numeric_capsule"])
                or before["cpu_affinity"] != [protocol["affinity_cpu"]]
                or Path("/proc/sys/kernel/random/boot_id").read_text().strip() != prior_profile["boot_id"]):
            raise ValueError("declared prior binary/dispatch/mode with explicit CPU5 revision")
        import attainment as body
        import data_contract as dc
        import value_graph as vg
        for name in ("attainment_io", "attainment", "numeric", "data_contract", "value_graph",
                     "exact_dag_certificate", "policy_cell"):
            if Path(sys.modules[name].__file__).resolve() != here / (name + ".py"):
                raise ValueError("actual imported source origin")
        base = gunzip_json(original_raw[spec["model"]["path"]])
        parent = dc.head(base)
        if digest(body.words(parent)) != system["parent_head_sha256"]:
            raise ValueError("original complete196 head bound to system")
        worlds = body.prepare_worlds(original, original_raw, legacy, system, parent, whole["hidden"],
                                     output, work, budget, stage)
        stage("ALL32_KEEP_COMPLETE_WORD_PARITY")
        candidate, seal = body.write_clone(base, whole["candidate_q"], parsed(whole["projection_result"]),
                                          output, work, budget)
        report["candidate_seal"] = seal
        stage("ONE_COMPLETE_B0_RESEARCH_CHECKPOINT_READ_BACK")
        observed = body.evaluate_worlds(candidate, worlds, output, work, budget, stage)
        report.update(observed)
        report["fixed_selected_cell_attained"] = (observed["all_selected_support_actions_realized"]
            and observed["all_exact_initial_values_equal_selected_target"])
        report["scope"]["original_R0_adoption_eligible"] = False
        report["original_module_work"] = dict(vg.WORK)
        expected_work = dict(readout_forward_calls=64, readout_forward_rows=28826)
        if (any(vg.WORK[k] != v for k, v in expected_work.items())
                or any(v for k, v in vg.WORK.items() if k not in expected_work)
                or work.get("independent_exact_policy_DPs_completed") != 64
                or work.get("independent_exact_candidate_occupancy_completed") != 32):
            raise ValueError("full declared actual work coverage")
        budget()
        report["stage"] = "COMPLETE"
        report["status"] = "COMPLETE"
    except BaseException:
        report["status"] = "FAILED"
        report["error"] = traceback.format_exc()
    finally:
        if runtime is not None and before is not None:
            try:
                after = runtime.runtime_record(config["numeric_reader"], protocol["auxiliary_inputs"]["numeric_reader"]["sha256"])
                report["artifacts"]["NUMERIC_AFTER.json"] = save_json(output, "NUMERIC_AFTER.json", after)
                if normalize(after) != normalize(before) or after["cpu_affinity"] != before["cpu_affinity"]:
                    raise ValueError("numeric mode or identity changed during actual")
                report["numeric_final_recheck_passed"] = True
            except BaseException:
                report["numeric_final_recheck_passed"] = False
                report["status"] = "FAILED"
                report["stage"] = "FAILED_NUMERIC_FINAL_RECHECK"
                report["numeric_final_error"] = traceback.format_exc()
        if "vg" in locals():
            report["original_module_work"] = dict(vg.WORK)
        report["cost_before_final_write"] = dict(self_cpu_seconds=time.process_time() - START_CPU,
            wall_seconds=time.monotonic() - START_WALL, external_wait_required=True,
            final_write_and_interpreter_tail_unmeasured=True)
        if (report["cost_before_final_write"]["self_cpu_seconds"] > protocol["body_budget"]["cpu_seconds"]
                or report["cost_before_final_write"]["wall_seconds"] > protocol["body_budget"]["wall_seconds"]):
            report["status"] = "FAILED"
        save_json(output, "RESULT.json", report)
        print(json.dumps(dict(status=report["status"], stage=report["stage"], work=work), sort_keys=True), flush=True)
    return 0 if report["status"] == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
