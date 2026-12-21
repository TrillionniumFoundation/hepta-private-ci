"""Child payload; called only by the isolated, byte-gated owned entrypoint."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback

from locality_common import HERE, THREADS, identity, prior_gate, publication_gate, read_json, require, save_manifest, verify, write_json


def runtime_environment(torch, binding):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    require(str(torch.__version__) == binding["expected_torch"] and torch.version.cuda is None
            and torch.version.hip is None, "Fixed existing CPU Torch build")
    require(torch.get_num_threads() == torch.get_num_interop_threads() == 1
            and torch.get_default_dtype() == torch.float32, "Single-thread CPU and original timestep dtype")
    modules = {"torch_init": torch, "torch_C": torch._C, "torch_version": torch.version,
        "torch_categorical": torch.distributions.categorical, "torch_functional": torch.nn.functional,
        "torch_tensor": sys.modules["torch._tensor"]}
    observed = {}
    for key, module in modules.items():
        path = Path(module.__file__).resolve()
        require(path == Path(binding["files"][key]["path"]), "Actual imported pinned module entry")
        observed[key] = dict(path=str(path), **identity(path))
    return dict(python=sys.version, executable=sys.executable, torch=str(torch.__version__),
        platform=platform.platform(), libc=platform.libc_ver(), default_dtype=str(torch.get_default_dtype()),
        torch_threads=torch.get_num_threads(), torch_interop_threads=torch.get_num_interop_threads(),
        imported_modules=observed, numpy_imported_transitively="numpy" in sys.modules,
        original_model_module_imported=False, real_weights_loaded=False)


def main(args):
    output = Path(args.output).absolute()
    require(not any(p.is_symlink() for p in (output, *output.parents)) and not output.is_relative_to(HERE)
            and not HERE.is_relative_to(output), "Dedicated unlinked child output outside source")
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    started, failed, journal, journal_closed = time.monotonic(), True, None, False
    events, journal_errors = [], []
    result = dict(schema="hepta.omni.sampler.locality-inner.v1", passed=False, exit_code=1,
        source_publication=args.publication, source_freeze_sha256=args.freeze_sha256,
        started_utc=datetime.now(timezone.utc).isoformat(), automatic_retry=False, stage="not_started",
        real_model_forwards=0, weights_loaded=0, data_rows=0, training_updates=0,
        complete_case_records=0, old_cases_rerun=0)
    write_json(output / "START.json", result)
    try:
        journal = (output / "events.jsonl").open("x", encoding="utf-8")
    except BaseException:
        journal_errors.append(traceback.format_exc())

    def emit(value):
        item = dict(elapsed_seconds=time.monotonic() - started, **value)
        events.append(item)
        if journal_errors:
            return
        try:
            journal.write(json.dumps(item, sort_keys=True, allow_nan=False) + "\n")
            journal.flush()
            os.fsync(journal.fileno())
        except BaseException:
            journal_errors.append(traceback.format_exc())

    def science_emit(value):
        emit(value)
        require(not journal_errors, "First scientific event logging failure stops the current case")

    def persist_case(value):
        # Attempt the partial case even if a callback already latched a journal failure.
        write_json(output / "cases" / ("case_%03d.json" % value["case"]["case_id"]), value)
        result["complete_case_records"] += 1
        emit(dict(event="case_saved", case_id=value["case"]["case_id"]))
        require(not journal_errors, "First durable logging failure stops before the next case")

    try:
        require(not journal_errors and sys.flags.isolated == 1 and sys.flags.optimize == 0
                and sys.dont_write_bytecode and sys.version_info[:3] == (3, 14, 4)
                and all(os.environ.get(k) == "1" for k in THREADS), "Fixed isolated child environment")
        require(not any(n == "torch" or n.startswith("torch.") or n == "numpy" or n.startswith("numpy.")
                        for n in sys.modules), "All byte gates precede scientific imports")
        binding = read_json(HERE / "ENVIRONMENT_BINDING.json")
        require(Path(sys.executable).resolve() == Path(binding["files"]["python"]["path"]), "Fixed interpreter entry")
        result["publication_before"] = publication_gate(args.publication, args.publication_receipt,
            args.publication_receipt_sha256, args.freeze_sha256)
        result["identity_before"] = verify(args.freeze_sha256)
        result["prior_before"] = prior_gate()
        plan = read_json(HERE / "CASES.json")
        result["plan"] = plan
        emit(dict(event="byte_gates_passed", identities=len(result["identity_before"]["files"])))
        require(not journal_errors, "Healthy journal before science")
        prior = read_json(HERE / "PRIOR_BINDING.json")
        old = {i: read_json(prior["files"]["case_%03d" % i]["path"]) for i in (1, 2, 3)}
        (output / "cases").mkdir()
        (output / "checks").mkdir()
        import torch
        result["runtime_environment"] = runtime_environment(torch, binding)
        write_json(output / "RUNTIME_ENVIRONMENT.json", result["runtime_environment"])
        from locality_functions import load_functions
        from locality_cases import run
        namespace, provenance = load_functions(torch, binding, plan)
        write_json(output / "EXTRACTED_SOURCE_PROVENANCE.json", provenance)
        result["stage"] = "started"
        result["observed"] = run(torch, namespace, provenance, plan, old, persist_case,
            lambda value: write_json(output / "checks" / ("case_%03d.json" % value["case_id"]), value), science_emit)
        require(result["complete_case_records"] == 16 and not journal_errors, "Every new case saved exactly once")
        result["stage"], failed = "passed", False
    except BaseException:
        result["first_failure"] = traceback.format_exc()
        emit(dict(event="qualification_failure", failure=result["first_failure"]))
    try:
        result["identity_after"] = verify(args.freeze_sha256)
        result["publication_after"] = publication_gate(args.publication, args.publication_receipt,
            args.publication_receipt_sha256, args.freeze_sha256)
        result["prior_after"] = prior_gate()
        require(all(result[name + "_after"] == result.get(name + "_before") for name in ("identity", "publication", "prior")),
                "Complete explicit source/environment/saved evidence unchanged")
    except BaseException:
        failed = True
        result["postflight_failure"] = traceback.format_exc()
    emit(dict(event="qualification_finalization", gates_passed_before_journal_close=not failed))
    try:
        if journal is not None:
            journal.close()
            journal_closed = journal.closed
    except BaseException:
        journal_errors.append(traceback.format_exc())
    failed |= bool(journal_errors) or not journal_closed
    complete = journal_closed and not journal_errors
    result.update(passed=not failed, exit_code=int(failed), output_complete=complete,
        journal_errors=journal_errors, journal_events=events, journal_close_confirmed=journal_closed,
        elapsed_seconds=time.monotonic() - started, ended_utc=datetime.now(timezone.utc).isoformat())
    write_json(output / "RESULT.json", result)
    save_manifest(output, complete)
    print(json.dumps({key: result[key] for key in ("passed", "exit_code", "stage", "complete_case_records")}), flush=True)
    return result["exit_code"]
