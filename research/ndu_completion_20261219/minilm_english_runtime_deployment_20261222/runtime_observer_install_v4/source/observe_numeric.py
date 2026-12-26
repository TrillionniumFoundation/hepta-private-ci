"""Observe one original English encoder load; never call encode, run_real_checks or session.run."""
from hashlib import sha256
from pathlib import Path
import json
import os
import sys
import time
import byte_inputs as io
import observe_runtime as support

NEED = io.require
SOURCE, ROOT = support.SOURCE, support.ROOT
OUTPUT = support.OUTPUT / "numeric"


def main(auth, auth_pin, freeze, freeze_pin, bootstrap):
    started = bootstrap["started_monotonic"]
    NEED(auth["limits"] == support.LIMITS, "one_fixed_observation_budget")
    work, final = started + 145, started + 170
    io.READ_CAP, io.READ_CALL_CAP, io.WRITE_CAP = 256 << 20, 16384, 64 << 20
    state = {"schema": "hepta.minilm.zero-forward-runtime-observation.v1",
        "observation_complete": False, "numeric_epoch_admitted": False,
        "first_error": None, "cleanup_errors": [], "bootstrap": bootstrap,
        "auth_pin": auth_pin, "source_before": None, "source_after": None,
        "deployment_before": None, "deployment_after": None,
        "model_before": None, "model_after": None, "cpu_before": None, "cpu_after": None,
        "threads_before": None, "threads_after": None, "epoch": None,
        "constructor_attempts": 0, "constructor_returns": 0,
        "tokenizer_load_attempt_bounds": [0, 0], "session_load_attempt_bounds": [0, 0],
        "forward_attempts": 0, "forward_returns": 0, "tokenizer_encode_calls": 0,
        "session_graph_optimization_arithmetic": None, "model_mac": None,
        "physical_energy": None, "billing": None, "candidate_binding": None}
    values = locations = model_source = model_pin = epoch = encoder = None
    made = False
    outputs = {}
    try:
        support.fresh(OUTPUT)
        made = True
        NEED(sys.pycache_prefix == str(OUTPUT / "pycache")
             and not os.path.lexists(OUTPUT / "pycache"), "fresh_no_bytecode_numeric_namespace")
        state["source_before"] = support.source_snapshot(freeze, freeze_pin, work)
        values, state["deployment_before"], locations = support.proof_inputs(auth, work)
        installed = values["result"]["installed"]
        NEED(sys.executable == str(locations["python"])
             and sys.prefix == sys.exec_prefix == str(locations["venv"])
             and sys.version == installed["version"], "actual_private_interpreter")
        NEED(io.file_identity(locations["python"], work, 32 << 20) == support.PYTHON_PIN,
             "original_interpreter_copy_before_import")
        model_source, model_row = support.read_json(
            SOURCE / "qualification/memory-cell-v2/MODEL_SOURCE.json", work)
        model_pin = model_row["pin"]
        state["read_projection"] = support.read_projection(freeze, freeze_pin,
            state["deployment_before"], values["installed_tree"], model_source)
        NEED(state["read_projection"]["aggregate_explicit_read_upper"] <= 8 << 30,
             "same_complete_aggregate_explicit_read_cap")
        state["model_before"] = support.model_snapshot(locations["model"], model_source, model_pin, work)
        state["cpu_before"] = support.cpu_snapshot(work)
        state["threads_before"] = support.task_snapshot(work)
        local = {str(SOURCE / name): row["pin"] for name, row in state["source_before"].items()}
        epoch = support.ObservationEpoch(SOURCE, OUTPUT, locations["venv"],
                                         values["installed_tree"]["files"], local,
                                         support.PYTHON_PIN, work, final)
        state["epoch"] = epoch.obs
        NEED(str(locations["site"]) not in sys.path, "site_not_implicitly_imported")
        sys.path.insert(0, str(locations["site"]))
        sys.path.insert(0, str(SOURCE / "qualification/memory-cell-v6"))
        import numpy
        import numpy.linalg
        import onnxruntime as ort
        import tokenizers
        from v6.encoder import MiniLMEncoder
        from v6.minilm_text_frontend import PROFILE, ENCODER_SHA
        from v6.minilm_text_real_checks import run_real_checks
        modules = {"numpy": numpy, "onnxruntime": ort, "tokenizers": tokenizers}
        NEED({name: module.__version__ for name, module in modules.items()} == support.VERSIONS,
             "actual_fixed_three_numeric_versions")
        origins = {name: str(epoch._target(Path(vars(module)["__file__"])))
                   for name, module in modules.items()}
        NEED(all(locations["site"] in Path(path).parents for path in origins.values()),
             "numeric_packages_from_only_selected_private_site")
        state["constructor_attempts"] = 1
        state["tokenizer_load_attempt_bounds"] = state["session_load_attempt_bounds"] = [0, 1]
        encoder = MiniLMEncoder(locations["model"], threads=1)
        state["constructor_returns"] = 1
        state["tokenizer_load_attempt_bounds"] = state["session_load_attempt_bounds"] = [1, 1]
        NEED(encoder.identity == PROFILE and encoder.digest == ENCODER_SHA
             and encoder.calls == 0 and encoder.seconds == 0.0,
             "original_English_constructor_and_zero_forward_counter")
        NEED(encoder.session.get_providers() == ["CPUExecutionProvider"],
             "only_CPU_session_selected")
        options = encoder.session.get_session_options()
        NEED(options.intra_op_num_threads == 1 and options.inter_op_num_threads == 1,
             "actual_original_session_thread_options")
        state["encoder"] = {"identity": encoder.identity, "digest": encoder.digest,
                            "load_seconds": encoder.load_seconds, "base_bytes": encoder.base_bytes,
                            "native_batch": 1, "intra_op_num_threads": 1, "inter_op_num_threads": 1}
        state["available_providers"] = ort.get_available_providers()
        state["module_origins"] = origins
        before = epoch.snapshot("before")
        after = epoch.snapshot("after")
        NEED(before["complete"] and after["complete"] and encoder.calls == 0
             and encoder.seconds == 0.0, "two_complete_stable_loaded_snapshots_without_forward")
        files = {path: row["pin"] for path, row in before["files"].items()
                 if SOURCE not in Path(path).parents and Path(path) != SOURCE}
        NEED(1 <= len(files) and len(files) + 26 <= 2048
             and files[str(locations["python"])] == support.PYTHON_PIN,
             "candidate_catalog_leaves_original_26_local_source_slots")
        state["candidate_binding"] = {
            "schema": "hepta.minilm.inputs-and-current-epoch.v1", "actual": False,
            "model_directory": str(locations["model"]),
            "model_files": {name: row["pin"] for name, row in state["model_before"].items()},
            "cpu_capabilities": state["cpu_before"]["capabilities"],
            "runtime": {"schema": "hepta.minilm.current-runtime-binding.v1", "actual": False,
                "python": {"executable": sys.executable, "prefix": sys.prefix,
                           "exec_prefix": sys.exec_prefix, "version": sys.version},
                "site": str(locations["site"]),
                "allowed_roots": [str(locations["venv"]), "/usr/lib", "/usr/bin",
                    str(support.QUALIFICATION_ROOT / "source_v1"),
                    str(support.QUALIFICATION_ROOT / "checkout_v1")],
                "files": dict(sorted(files.items())), "critical": sorted(
                    set([sys.executable] + list(origins.values()))),
                "aliases": {}, "versions": dict(support.VERSIONS),
                "available_providers": list(state["available_providers"]), "module_origins": origins},
            "observation_H": None, "observation_record_pin": None,
            "scope": "Observed loaded files only; Root must review and bind actual H before admission. "
                     "The two fixed qualification source roots are future source policy paths, "
                     "rechecked at use. Unknown lazy files still fail the unchanged epoch gates."}
        state["observation_complete"] = True
    except BaseException as exc:
        state["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        if made:
            tasks = [
                ("source_after", lambda: support.source_snapshot(freeze, freeze_pin, final),
                 state["source_before"]),
                ("deployment_after", lambda: support.proof_inputs(auth, final)[1],
                 state["deployment_before"])]
            if locations is not None and model_source is not None:
                tasks.append(("model_after", lambda: support.model_snapshot(
                    locations["model"], model_source, model_pin, final), state["model_before"]))
            for field, function, expected in tasks:
                if expected is None:
                    continue
                try:
                    state[field] = function()
                    NEED(state[field] == expected, "full_input_after_identity:" + field)
                except BaseException as exc:
                    state["cleanup_errors"].append({"role": field,
                        "type": type(exc).__name__, "message": str(exc)})
            try:
                state["cpu_after"] = support.cpu_snapshot(final)
                if state["cpu_before"] is not None:
                    NEED(state["cpu_after"]["capabilities"] == state["cpu_before"]["capabilities"],
                         "same_CPU_capabilities_after_load")
                state["threads_after"] = support.task_snapshot(final)
                NEED(not os.path.lexists(OUTPUT / "pycache"), "no_bytecode_written")
                if encoder is not None:
                    NEED(encoder.calls == 0 and encoder.seconds == 0.0,
                         "original_encoder_counter_still_zero")
            except BaseException as exc:
                state["cleanup_errors"].append({"role": "final_runtime_observation",
                    "type": type(exc).__name__, "message": str(exc)})
    state["python_cleanup"] = list(io.CLEANUP)
    state["observation_complete"] = bool(state["observation_complete"]
        and state["first_error"] is None and not state["cleanup_errors"] and not io.CLEANUP)
    state["elapsed_ns_before_outputs"] = int((time.monotonic() - started) * 1e9)
    late = None
    if made:
        try:
            if state["epoch"] is not None:
                observed = support.put(OUTPUT / "LOADED_EPOCH.json", state["epoch"], final, 16 << 20)
                outputs["LOADED_EPOCH.json"] = observed["pin"]
                state["epoch"] = {"pin": observed["pin"],
                    "complete": bool(epoch.obs["snapshots"].get("after", {}).get("complete")),
                    "historical_epoch_reused": False}
            if state["candidate_binding"] is not None:
                observed = support.put(OUTPUT / "NUMERIC_BINDING.candidate.json",
                                       state["candidate_binding"], final, 4 << 20)
                outputs["NUMERIC_BINDING.candidate.json"] = observed["pin"]
                state["candidate_binding"] = {"pin": observed["pin"], "actual": False}
            state["IO_before_result"] = dict(io.IO)
            observed = support.put(OUTPUT / "RESULT.json", state, final, 4 << 20)
            outputs["RESULT.json"] = observed["pin"]
            support.put(OUTPUT / "OUTPUT_MANIFEST.json", {
                "schema": "hepta.minilm.runtime-observation-child-manifest.v1",
                "files": outputs}, final, 65536)
            NEED(not io.CLEANUP, "final_numeric_output_close_gate")
        except BaseException as exc:
            late = {"type": type(exc).__name__, "message": str(exc)}
    complete = bool(made and state["observation_complete"] and late is None and not io.CLEANUP)
    summary = {"observation_complete": complete, "numeric_epoch_admitted": False,
               "first_error": state["first_error"], "late_output_error": late,
               "cleanup_errors": state["cleanup_errors"], "python_cleanup": list(io.CLEANUP),
               "constructor_attempts": state["constructor_attempts"],
               "constructor_returns": state["constructor_returns"],
               "forward_attempts": 0, "forward_returns": 0, "IO_final": dict(io.IO)}
    raw = support.canonical(summary)
    NEED(len(raw) <= 65536, "bounded_numeric_terminal_summary")
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()
    return 0 if complete else 1
