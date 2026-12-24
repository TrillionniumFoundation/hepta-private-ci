"""One bounded study using the unchanged NativeBuild and existing byte runner."""
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time
import types

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "run_v1"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def small_read(path, limit=65536):
    path = Path(path)
    if path.resolve(strict=True) != path:
        raise ValueError("source_canonical_path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    primary = None
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= limit:
            raise ValueError("source_regular_bound")
        chunks, size = [], 0
        while True:
            raw = os.read(fd, min(65536, limit + 1 - size))
            size += len(raw)
            if size > limit:
                raise ValueError("source_extent")
            if not raw:
                break
            chunks.append(raw)
        after = os.fstat(fd)
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise ValueError("source_changed")
        return b"".join(chunks)
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as cleanup:
            if primary is None:
                raise
            primary.add_note("close failed: " + repr(cleanup))


def save_fallback(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    if len(raw) > 4 << 20:
        raise ValueError("final_metadata_bound")
    with open(path, "xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def failure(exc):
    return {"type": type(exc).__name__, "message": str(exc),
            "notes": list(getattr(exc, "__notes__", ()))}


def main():
    start = time.monotonic_ns()
    cpu_start = time.process_time_ns()
    work_end, final_end = start + 900_000_000_000, start + 1_000_000_000_000
    def checkpoint():
        if time.monotonic_ns() >= work_end:
            raise TimeoutError("qualification_work_deadline")
    def final_checkpoint():
        if time.monotonic_ns() >= final_end:
            raise TimeoutError("qualification_final_deadline")
    RUN.mkdir(mode=0o700)
    book = builder = reference = None
    selection_raw = None
    result = {"schema": "ndu.encoder0.affine.qualification.v1", "passed": False,
              "complete": False, "first_error": None, "cleanup_errors": [],
              "cases": [], "planned_cases": 28, "native_case_attempts": 0,
              "native_case_returns": 0, "native_case_elapsed_ns_observed": 0,
              "reference": None, "build_attempts": [], "build_receipts": [], "source_before_after_equal": False,
              "input_before_after_equal": False, "compiler_before_after_equal": False,
              "lowering_refinement": "unsupported_not_executed", "production_adopted": False,
              "full_encoder_or_model_forward": False, "torch_gemm_bit_equivalence": False,
              "prior_165810_qualification_inherited": False,
              "upstream_qualification_record_in_current_tree": "missing_not_inherited"}
    try:
        checkpoint()
        if len(sys.argv) != 3:
            raise ValueError("expected_freeze_sha_and_selection_sha")
        freeze_raw = small_read(ROOT / "SOURCE_FREEZE.json")
        if sha(freeze_raw) != sys.argv[1]:
            raise ValueError("source_freeze_argument")
        freeze = json.loads(freeze_raw)
        if freeze["schema"] != "ndu.encoder0.affine.source-freeze.v1" or len(freeze["files"]) > 32:
            raise ValueError("source_freeze_schema")
        raws = {}
        for relative, pin in freeze["files"].items():
            checkpoint()
            if Path(relative).is_absolute() or ".." in Path(relative).parts:
                raise ValueError("source_relative_path")
            raw = small_read(ROOT / relative)
            if len(raw) != pin["bytes"] or sha(raw) != pin["sha256"]:
                raise ValueError("source_identity:" + relative)
            raws[relative] = raw
        if "source/run_qualification.py" not in raws:
            raise ValueError("entry_not_bound")
        def load(name, relative):
            if name in sys.modules:
                raise ValueError("module_name_preoccupied:" + name)
            module = types.ModuleType(name)
            module.__file__ = str(ROOT / relative)
            sys.modules[name] = module
            exec(compile(raws[relative], module.__file__, "exec"), module.__dict__)
            return module
        io = load("qualification_io", "source/qualification_io.py")
        checks = load("qualification_checks", "source/qualification_checks.py")
        ref = load("binary64_reference", "source/binary64_reference.py")
        cases = load("qualification_cases", "source/qualification_cases.py")
        build = load("hia_native_build", "references/hia_native_build.py")
        book = io.Bytes(checkpoint)
        selection_raw = small_read(ROOT / "RUNTIME_SELECTION.json")
        if sha(selection_raw) != sys.argv[2]:
            raise ValueError("selection_argument")
        selection = json.loads(selection_raw)
        compiler = checks.runtime(book, selection)
        binding = json.loads(raws["INPUT_BINDINGS.json"])
        wire, input_report = io.inputs(book, binding)
        result["input"] = input_report
        result["selection_sha256"] = sha(selection_raw)
        result["source_freeze_sha256"] = sha(freeze_raw)
        (RUN / "inputs").mkdir(mode=0o700)
        book.write(RUN / "inputs" / "real_model_row.bin", wire)
        library = raws["references/finite_binary64.hepta"]
        at = library.find(b"\nfn f1(")
        if at < 0:
            raise ValueError("original_helper_boundary")
        suffix = library[at + 1:]
        if sha(suffix) != "a62fcd803b32b6ae67adc8d03b6655c14eec40a62995cc6924cad7bf18a1ddab":
            raise ValueError("original_helper_suffix")
        composed = raws["source/encoder0_entry.hepta"] + suffix
        if composed != raws["preview/encoder0_affine.hepta"]:
            raise ValueError("mechanical_core_composition")
        core_path = RUN / "inputs" / "encoder0_affine.hepta"
        book.write(core_path, composed)
        reference = ref.Reference(checkpoint)
        reference_started = time.monotonic_ns()
        try:
            planned = cases.all_cases(wire, reference)
        finally:
            result["reference_elapsed_ns"] = time.monotonic_ns() - reference_started
        book.json(RUN / "CASE_PLAN.json", [checks.public_case(case) for case in planned])
        result["reference"] = reference.report()
        checkpoint()
        builder = build.NativeBuild(compiler, RUN / "build")
        images, image_pins = {}, {}
        for name, source, expected_sha in (
                ("scalar", ROOT / "references/finite_binary64.hepta", sha(library)),
                ("affine", core_path, sha(composed))):
            checkpoint()
            build_started = time.monotonic_ns()
            attempt = {"module": name, "returned": False}
            result["build_attempts"].append(attempt)
            try:
                manifest = builder.compile(name, source, standalone=None, buffer_profile="standard")
                attempt["returned"] = True
            finally:
                attempt["elapsed_ns"] = time.monotonic_ns() - build_started
            checkpoint()
            images[name], image_pins[name] = checks.image_from_manifest(manifest, expected_sha)
        for relative in ("bootstrap/B1.receipt.json", "bootstrap/B2.receipt.json",
                         "bootstrap/B3.receipt.json", "modules/scalar/module.receipt.json",
                         "modules/affine/module.receipt.json"):
            raw = small_read(RUN / "build" / relative)
            receipt = json.loads(raw)
            if receipt.get("status") != "returned" or receipt.get("abi_status") != 0:
                raise ValueError("build_receipt_not_returned:" + relative)
            result["build_receipts"].append({"path": relative, "sha256": sha(raw), "receipt": receipt})
        from tools import qualify_hia_selfhost as native
        if native.NATIVE_OBSERVER is not None or Path(native.__file__).resolve() != compiler / "tools/qualify_hia_selfhost.py":
            raise ValueError("unchanged_byte_runner_required")
        runner_sha = checks.COMPILER_PINS["tools/hia_selfhost_child.py"][1]
        result["images"] = image_pins
        result["compiler_loaded_sources_before"] = checks.loaded_sources(compiler, checkpoint)
        native_folder = RUN / "cases"
        native_folder.mkdir(mode=0o700)
        for case in planned:
            checkpoint()
            row = checks.public_case(case) | {"status": "attempted", "passed": False}
            result["cases"].append(row)
            before = time.monotonic_ns()
            result["native_case_attempts"] += 1
            primary = None
            try:
                receipt, output = native.invoke(
                    native_folder, case["name"], images[case["module"]], case["source"],
                    capacity=case["capacity"], workspace_size=case["workspace_size"],
                    workspace_fill=0x5a, output_initial=b"\xa5" * case["capacity"])
                row["receipt"] = receipt
                row["checks"] = checks.check_case(case, receipt, output, image_pins[case["module"]], runner_sha)
                output_file = native_folder / (case["name"] + ".output.bin")
                row["checks"]["full_output_file"] = (
                    output_file.is_file() and output_file.stat().st_size == case["capacity"] and
                    output_file.read_bytes() == output)
                row["passed"] = all(row["checks"].values())
                row["status"] = receipt.get("status", "unknown")
                if row["status"] == "returned":
                    result["native_case_returns"] += 1
                    elapsed = receipt.get("native_elapsed_ns")
                    if type(elapsed) is int and elapsed >= 0:
                        result["native_case_elapsed_ns_observed"] += elapsed
                else:
                    raise RuntimeError("native_case_transport_incomplete:" + case["name"])
            except BaseException as exc:
                primary = exc
                row["first_error"] = failure(exc)
                raise
            finally:
                row["attempt_wall_ns"] = time.monotonic_ns() - before
                # Existing invoke preserves its complete request/output/streams.
                # This independent check is additional evidence, not a replacement.
                try:
                    book.json(native_folder / (case["name"] + ".CHECK.json"), row)
                except BaseException as cleanup:
                    row["evidence_write_error"] = failure(cleanup)
                    if primary is None:
                        raise
                    primary.add_note("case evidence save failed: " + repr(cleanup))
            io.inventory(RUN, checkpoint)
        result["complete"] = len(result["cases"]) == 28 and result["native_case_returns"] == 28
        result["passed"] = result["complete"] and all(row["passed"] for row in result["cases"])
    except BaseException as exc:
        result["first_error"] = failure(exc)
    finally:
        if reference is not None:
            result["reference"] = reference.report()
        if book is not None:
            book.checkpoint = final_checkpoint
            def source_readback():
                for relative, raw in raws.items():
                    final_checkpoint()
                    if small_read(ROOT / relative) != raw:
                        raise ValueError("source_changed:" + relative)
                if small_read(ROOT / "SOURCE_FREEZE.json") != freeze_raw:
                    raise ValueError("source_freeze_changed")
                if selection_raw is not None and small_read(ROOT / "RUNTIME_SELECTION.json") != selection_raw:
                    raise ValueError("runtime_selection_changed")
            for label, action in (
                    ("inputs", book.recheck),
                    ("compiler", builder._recheck if builder is not None else lambda: None),
                    ("sources", source_readback)):
                try:
                    final_checkpoint()
                    action()
                    result[{"inputs": "input_before_after_equal", "compiler": "compiler_before_after_equal",
                            "sources": "source_before_after_equal"}[label]] = builder is not None if label == "compiler" else True
                except BaseException as exc:
                    issue = {"phase": label, **failure(exc)}
                    result["cleanup_errors"].append(issue)
                    if result["first_error"] is None:
                        result["first_error"] = issue
            result["io"] = book.report()
        result["passed"] = result["passed"] and result["first_error"] is None and not result["cleanup_errors"]
        result["passed"] = result["passed"] and all(result[name] for name in (
            "source_before_after_equal", "input_before_after_equal", "compiler_before_after_equal"))
        result["observed_affine_counters"] = {
            row["name"]: row.get("receipt", {}).get("workspace_header")
            for row in result["cases"] if row["module"] == "affine"}
        result["first_failed_case"] = next((row["name"] for row in result["cases"] if not row["passed"]), None)
        result["not_run_case_count"] = 28 - result["native_case_attempts"]
        result["elapsed_before_metadata_ns"] = time.monotonic_ns() - start
        result["parent_cpu_before_metadata_ns"] = time.process_time_ns() - cpu_start
        child_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        result["reaped_children_cpu_seconds"] = child_usage.ru_utime + child_usage.ru_stime
    try:
        final_checkpoint()
        if book is not None:
            payload, payload_bytes = io.inventory(RUN, final_checkpoint)
        else:
            payload, payload_bytes = {}, 0
        save_fallback(RUN / "OUTPUT_MANIFEST.json", {"schema": "ndu.encoder0.affine.output.v1",
                      "files": payload, "bytes": payload_bytes, "excludes_self_and_result": True})
        save_fallback(RUN / "RESULT.json", result)
        if book is not None:
            final_files, final_bytes = io.inventory(RUN, final_checkpoint)
        else:
            final_files = {p.name: {} for p in RUN.iterdir() if p.is_file()}
            final_bytes = sum(p.stat().st_size for p in RUN.iterdir() if p.is_file())
        if len(final_files) > 512 or final_bytes > 64 << 20:
            raise ValueError("final_inventory_cap")
        final_checkpoint()
        print(json.dumps({"passed": result["passed"], "complete": result["complete"],
              "case_attempts": result["native_case_attempts"], "case_returns": result["native_case_returns"],
              "final_files": len(final_files), "final_bytes": final_bytes,
              "elapsed_through_metadata_ns": time.monotonic_ns() - start,
              "proof_admission": False}, sort_keys=True), flush=True)
        final_checkpoint()
    except BaseException as exc:
        print(json.dumps({"first_error": result["first_error"],
              "finalization_error": failure(exc), "passed": False}, sort_keys=True),
              file=sys.stderr, flush=True)
        raise
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
