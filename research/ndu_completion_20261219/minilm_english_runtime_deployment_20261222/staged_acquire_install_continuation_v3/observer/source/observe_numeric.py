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
