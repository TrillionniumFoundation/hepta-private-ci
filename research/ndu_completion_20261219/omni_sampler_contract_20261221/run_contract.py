"""One prepublished finite qualification, with complete saved failures and no retry."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback

from common import HERE, PLAN, THREADS, identity, read_json, require, save_manifest, write_json
from identity import publication_gate, verify

sys.dont_write_bytecode = True


def runtime_environment(torch, binding):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    require(str(torch.__version__) == binding["expected_torch"] and torch.version.cuda is None
            and torch.version.hip is None, "Pinned existing CPU Torch build")
    require(torch.get_num_threads() == torch.get_num_interop_threads() == 1
            and torch.get_default_dtype() == torch.float32, "Fixed original timestep dtype and single-thread CPU")
    modules = {"torch_init": torch, "torch_C": torch._C, "torch_version": torch.version,
        "torch_categorical": torch.distributions.categorical, "torch_functional": torch.nn.functional,
        "torch_tensor": sys.modules["torch._tensor"]}
    observed = {}
    for key, module in modules.items():
        path = Path(module.__file__).resolve()
        require(path == Path(binding["files"][key]["path"]), "Actual imported module has the pinned entry path")
        observed[key] = dict(path=str(path), **identity(path))
    return dict(python=sys.version, executable=sys.executable, torch=str(torch.__version__),
        torch_cuda=torch.version.cuda, torch_hip=torch.version.hip, platform=platform.platform(),
        libc=platform.libc_ver(), default_dtype=str(torch.get_default_dtype()),
        torch_threads=torch.get_num_threads(), torch_interop_threads=torch.get_num_interop_threads(),
        imported_modules=observed, numpy_imported_transitively="numpy" in sys.modules,
        original_model_module_imported=False, real_weights_loaded=False, source_extraction_only=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("freeze-sha256", "publication", "publication-receipt", "publication-receipt-sha256", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    output = Path(args.output).absolute()
    require(not any(p.is_symlink() for p in (output, *output.parents)), "No linked output path")
    require(not output.is_relative_to(HERE) and not HERE.is_relative_to(output), "Output outside scientific source")
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    started, failed, journal, journal_closed = time.monotonic(), True, None, False
    events, journal_errors = [], []
    result = dict(schema="hepta.omni.sampler.inner.v1", passed=False, exit_code=1,
        source_publication=args.publication, source_freeze_sha256=args.freeze_sha256,
        started_utc=datetime.now(timezone.utc).isoformat(), plan=PLAN, automatic_retry=False,
        fraction_stage="not_started", torch_stage="not_started", real_model_forwards=0,
        weights_loaded=False, data_read=False, training_updates=0, complete_case_records=0)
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

    def persist_case(stage, value):
        require(not journal_errors, "A logging failure stops before the next case")
        index = value["case_id"] if stage == "fraction" else value["case"]["case_id"]
        write_json(output / stage / ("case_%03d.json" % index), value)
        result["complete_case_records"] += 1
        emit(dict(event="case_saved", stage=stage, case_id=index))
        require(not journal_errors, "Saved case journal is durable")

    try:
        require(not journal_errors and sys.flags.optimize == 0 and sys.version_info[:3] == (3, 14, 4)
                and all(os.environ.get(k) == "1" for k in THREADS), "Fixed nonoptimized child environment")
        require(not any(n == "torch" or n.startswith("torch.") or n == "numpy" or n.startswith("numpy.")
                        for n in sys.modules), "Identity gate precedes all scientific imports")
        binding = read_json(HERE / "ENVIRONMENT_BINDING.json")
        require(Path(sys.executable).resolve() == Path(binding["files"]["python"]["path"]), "Pinned interpreter entry")
        result["publication_before"] = publication_gate(args.publication, args.publication_receipt,
            args.publication_receipt_sha256, args.freeze_sha256)
        result["identity_before"] = verify(args.freeze_sha256)
        emit(dict(event="byte_gates_passed", identities=len(result["identity_before"]["files"])))
        require(not journal_errors, "Journal closed before science cannot be ignored")
        (output / "fraction").mkdir()
        result["fraction_stage"] = "started"
        from fraction_grid import run as run_fraction
        result["fraction"] = run_fraction(lambda value: persist_case("fraction", value))
        result["fraction_stage"] = "passed"
        result["torch_stage"] = "started"
        (output / "torch").mkdir()
        (output / "torch_checks").mkdir()
        import torch
        result["runtime_environment"] = runtime_environment(torch, binding)
        write_json(output / "RUNTIME_ENVIRONMENT.json", result["runtime_environment"])
        from extract_sampler import load_functions
        from torch_cases import run as run_torch
        namespace, provenance = load_functions(torch, binding["files"]["generation_source"],
                                                binding["files"]["modeling_source"])
        write_json(output / "EXTRACTED_SOURCE_PROVENANCE.json", provenance)
        result["torch"] = run_torch(torch, namespace, provenance,
            lambda value: persist_case("torch", value),
            lambda value: write_json(output / "torch_checks" / ("case_%03d.json" % value["case_id"]), value), emit)
        result["torch_stage"] = "passed"
        require(result["complete_case_records"] == 45 and not journal_errors, "All fixed cases saved once")
        failed = False
    except BaseException:
        result["first_failure"] = traceback.format_exc()
        emit(dict(event="qualification_failure", failure=result["first_failure"]))
    try:
        result["identity_after"] = verify(args.freeze_sha256)
        result["publication_after"] = publication_gate(args.publication, args.publication_receipt,
            args.publication_receipt_sha256, args.freeze_sha256)
        require(result["identity_after"] == result.get("identity_before") and result["publication_after"]
                == result.get("publication_before"), "All input/source/publication bytes unchanged")
    except BaseException:
        failed = True
        result["postflight_failure"] = traceback.format_exc()
    emit(dict(event="qualification_finalization", scientific_gates_passed=not failed))
    try:
        if journal is not None:
            journal.close()
            journal_closed = journal.closed
    except BaseException:
        journal_errors.append(traceback.format_exc())
    failed |= bool(journal_errors) or not journal_closed
    complete = journal_closed and not journal_errors
    result.update(passed=not failed, exit_code=int(failed), output_complete=complete,
        journal_errors=journal_errors, journal_close_confirmed=journal_closed, journal_events=events,
        elapsed_seconds=time.monotonic() - started, ended_utc=datetime.now(timezone.utc).isoformat())
    write_json(output / "RESULT.json", result)
    save_manifest(output, complete)
    print(json.dumps({key: result[key] for key in ("passed", "exit_code", "fraction_stage", "torch_stage")}), flush=True)
    return result["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
