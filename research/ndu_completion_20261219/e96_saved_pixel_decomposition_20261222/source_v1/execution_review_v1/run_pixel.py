"""Two bounded stages: finite hand qualification, then saved selected-endpoint diagnostics."""
import hashlib
import os
from pathlib import Path
import stat
import sys
import time
import types

ROOT = Path("/home/qian-qi/.cache/ndu-e96-saved-pixel-decomposition-source-282018167c22-v1/execution_review_v1")
BASE = Path("/home/qian-qi/.cache/ndu-e96-saved-pixel-decomposition-result-282018167c22-v1")
CORE = Path("/home/qian-qi/.cache/ndu-e96-saved-pixel-decomposition-source-282018167c22-v1/core_review_v1")
CORE_PIN = dict(bytes=1228, sha256="758cc17ea8189917c8e499c3f7c1b7a66a398ce255e61edb87da2e34c7a91dc7")
BOOT = Path("/home/qian-qi/.cache/ndu-e96-pure-interior-endpoint-runtime-282018167c22-v1/frozen_v1/source/e96_qual_owner_io.py")
BOOT_PIN = dict(bytes=5778, sha256="656e704aa666710d5d0bca32b2fe8a92719f738d423d798911d85a451193a5e3")
RUNS = dict(qualification=dict(directory="qualification_v1", seconds=20, final=27,
              key="ndu-e96-pixel-decomposition-qualification-282018167c22-v1"),
            actual=dict(directory="result_v1", seconds=840, final=880,
              key="ndu-e96-pixel-decomposition-actual-282018167c22-v1"))
QUAL_CAPS = dict(integer_operations=4000000, integer_checks=5000000,
                 fraction_operations=5000, IEEE_words=5000)


def bootstrap(events, checkpoint):
    event = dict(path=str(BOOT), returned_bytes=0, complete=False, close_attempted=False)
    events.append(event)
    fd = primary = None
    try:
        checkpoint()
        if BOOT.resolve(strict=True) != BOOT:
            raise ValueError("canonical_fixed_bootstrap")
        fd = os.open(BOOT, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size != BOOT_PIN["bytes"]:
            raise ValueError("bootstrap_original_regular_extent")
        pieces = []
        while True:
            checkpoint()
            block = os.read(fd, BOOT_PIN["bytes"]+1-event["returned_bytes"])
            event["returned_bytes"] += len(block)
            if event["returned_bytes"] > BOOT_PIN["bytes"]:
                raise ValueError("bootstrap_reserved_EOF_extent")
            if not block:
                break
            pieces.append(block)
        after = os.fstat(fd)
        if any(getattr(before, k) != getattr(after, k) for k in
               ("st_dev", "st_ino", "st_size", "st_mode", "st_nlink", "st_mtime_ns", "st_ctime_ns")):
            raise ValueError("bootstrap_open_changed")
        raw = b"".join(pieces)
        if len(raw) != BOOT_PIN["bytes"] or hashlib.sha256(raw).hexdigest() != BOOT_PIN["sha256"]:
            raise ValueError("bootstrap_exact_original_pin")
    except BaseException as error:
        primary = error
        event["failure"] = dict(type=type(error).__name__, message=str(error))
        raise
    finally:
        if fd is not None:
            event["close_attempted"] = True
            try:
                os.close(fd)
                event["close_returned"] = True
            except BaseException as error:
                event["close_failure"] = dict(type=type(error).__name__, message=str(error))
                if primary is None:
                    raise
    module = types.ModuleType("e96_qual_owner_io")
    module.__file__ = str(BOOT)
    sys.modules[module.__name__] = module
    exec(compile(raw, str(BOOT), "exec"), module.__dict__)
    event.update(complete=True, sha256=BOOT_PIN["sha256"])


def main():
    start, cpu = time.monotonic(), time.process_time_ns()
    if len(sys.argv) != 4 or sys.argv[1] not in RUNS:
        raise ValueError("fixed_stage_AUTH_path_and_AUTH_SHA_arguments")
    stage, config = sys.argv[1], RUNS[sys.argv[1]]
    run = BASE/config["directory"]
    phase, boot, registry = ["work"], [], []
    book = runtime_guard = reader = inputs = output = None
    def checkpoint():
        limit = config["seconds"] if phase[0] == "work" else config["final"]
        if time.monotonic()-start >= limit:
            raise TimeoutError("pixel_"+phase[0]+"_deadline")
        explicit = sum(v["returned_bytes"] for v in boot)
        if book is not None:
            explicit += book.bytes
        if reader is not None:
            explicit += reader.actual["input_bytes_read"]
        if runtime_guard is not None:
            explicit += runtime_guard.special["maps_bytes_returned"]
        if explicit > 512 << 20:
            raise RuntimeError("all_explicit_reads_512MiB_including_output")
        if stage == "qualification":
            for key, cap in QUAL_CAPS.items():
                if sum(v["work"].attempted[key] for v in registry) > cap:
                    raise RuntimeError("whole_qualification_work_cap:"+key)
    def final_checkpoint():
        if time.monotonic()-start >= config["final"]:
            raise TimeoutError("pixel_final_deadline")
        checkpoint()
    bootstrap(boot, checkpoint)
    from e96_qual_owner_io import Book, need, strict
    book = Book(checkpoint)
    need(Path(__file__).resolve(strict=True) == ROOT/"run_pixel.py" and __debug__,
         "fixed_unoptimized_pixel_entry")
    auth, auth_pin = book.json(Path(sys.argv[2]), limit=65536)
    need(type(sys.argv[3]) is str and len(sys.argv[3]) == 64 and auth_pin["sha256"] == sys.argv[3]
         and set(auth) == {"schema", "stage", "idempotency_key", "run_root", "source_manifest",
                          "source_reviewed", "publication", "qualification", "original_H",
                          "model_or_AD_authorized"}
         and auth["schema"] == "hepta.e96.saved-pixel-decomposition.authorization.v1"
         and auth["stage"] == stage and auth["idempotency_key"] == config["key"]
         and auth["run_root"] == str(run) and auth["source_reviewed"] is True
         and auth["model_or_AD_authorized"] is False, "single_predeclared_stage_authorization")
    own, own_pin = book.json(ROOT/"SOURCE_MANIFEST.json", auth["source_manifest"], 65536)
    need(own["schema"] == "hepta.e96.saved-pixel-decomposition.execution-source.v1"
         and own["source_root"] == str(ROOT), "fixed_execution_source_schema_and_root")
    io_pin = own["files"]["pixel_entry_io.py"]
    raw, unused = book.read(ROOT/"pixel_entry_io.py", io_pin, 65536, True)
    module = types.ModuleType("pixel_entry_io")
    module.__file__ = str(ROOT/"pixel_entry_io.py")
    sys.modules[module.__name__] = module
    exec(compile(raw, module.__file__, "exec"), module.__dict__)
    from pixel_entry_io import Metadata, failure, public_H, publication, source_pass, load_module, inventory
    publication(auth["publication"], own_pin)
    need(BASE.parent.resolve(strict=True) == BASE.parent and not BASE.is_symlink(),
         "ordinary_fixed_output_parent")
    BASE.mkdir(exist_ok=True)
    need(BASE.resolve(strict=True) == BASE and not run.exists() and not run.is_symlink(), "new_exclusive_stage_output")
    run.mkdir()
    metadata, state, study = Metadata(), dict(primary_failure=None, cleanup_failures=[], active=None), None
    before = after = runtime_before = runtime_after = None
    primary = None
    book_pins = {str(Path(sys.argv[2])): auth_pin}
    dependencies = None
    def latch(error, cleanup=False):
        nonlocal primary
        item = failure(error)
        if cleanup:
            state["cleanup_failures"].append(item)
        if primary is None:
            primary = error
            state["primary_failure"] = item
    try:
        metadata.write(run/"AUTHORIZATION_COPY.json", auth)
        dependencies, unused = book.json(ROOT/"DEPENDENCIES.json", own["files"]["DEPENDENCIES.json"], 65536)
        need(dependencies["core_manifest"] == dict(path=str(CORE/"SOURCE_MANIFEST.json"), **CORE_PIN),
             "unchanged_core_source_manifest")
        bodies = {v["path"] for v in dependencies["modules"]}
        bodies.update(dependencies[k]["path"] for k in ("runtime", "core_inputs", "core_bindings"))
        before, raws = source_pass(book, ROOT, own, own_pin, dependencies, bodies)
        metadata.write(run/"SOURCE_BEFORE.json", before)
        core_manifest = strict(book.read(CORE/"SOURCE_MANIFEST.json", CORE_PIN, 65536, True)[0])
        for name, wanted in core_manifest["files"].items():
            need(before[str(CORE/name)] == {k:wanted[k] for k in ("bytes", "sha256")},
                 "all_original_core_manifest_members_unchanged")
        expected_paths = ["/usr/lib/python3.14", "/usr/lib/python3.14/lib-dynload"]
        sys.path[:] = expected_paths
        for item in dependencies["modules"]:
            need(before[item["path"]] == {k:item[k] for k in ("bytes", "sha256")},
                 "module_only_loaded_from_fully_read_pin")
            load_module(item["module"], item["path"], raws[item["path"]])
        from word_stdlib_runtime import Runtime
        from e96_io import Output
        from baseline_io import Reads
        from pixel_exact import Work
        from pixel_study import Inputs, execute, H
        from pixel_oracles import execute as qualify
        runtime = strict(raws[dependencies["runtime"]["path"]])
        runtime_guard = Runtime(book, before, expected_paths, run)
        book.byte_cap = 276 << 20
        need(book.bytes <= book.byte_cap, "explicit_tighter_metadata_read_partition")
        runtime_before = runtime_guard.snapshot(runtime)
        metadata.write(run/"RUNTIME_BEFORE.json", runtime_before)
        output = Output(run)
        if stage == "qualification":
            need(auth["qualification"] is None and auth["original_H"] is None, "no_actual_data_in_finite_qualification")
            study = qualify(checkpoint, state, registry)
            metadata.write(run/"ORACLES.json", dict(plan=state["plan"], cases=state["cases"], study=study))
        else:
            public_H(auth["original_H"])
            need(auth["original_H"] == H, "same_completed_original_physical_H")
            q = auth["qualification"]
            need(type(q) is dict and set(q) == {"H", "result"}, "new_actual_finite_qualification")
            public_H(q["H"])
            qpath = BASE/"qualification_v1"/"RESULT.json"
            qualified, qpin = book.json(qpath, q["result"], 8 << 20)
            book_pins[str(qpath)] = qpin
            need(qualified["stage"] == "qualification" and qualified["passed"] is True
                 and qualified["primary_failure"] is None and qualified["source_manifest"] == own_pin
                 and qualified["source_before_after_equal"] is qualified["runtime_before_after_equal"] is True
                 and qualified["study"]["outcomes"] == 18 and qualified["study"]["returned"] == 11
                 and qualified["study"]["expected_rejections"] == 7
                 and qualified["study"]["passed"] is True, "same_entry_eighteen_actual_finite_oracles")
            plan = strict(raws[dependencies["core_inputs"]["path"]])
            overlay, unused = book.json(ROOT/"INPUT_OVERLAY.json", own["files"]["INPUT_OVERLAY.json"])
            need(set(overlay) == {"schema", "core_input_plan", "additions"} and overlay["schema"]
                 == "hepta.e96.saved-pixel-decomposition.input-overlay.v1"
                 and overlay["core_input_plan"] == dependencies["core_inputs"]
                 and set(overlay["additions"]) == {"inner"} and "inner" not in plan["inputs"],
                 "single_explicit_inner_result_addition")
            plan["inputs"].update(overlay["additions"])
            reader = Reads(checkpoint, caps=dict(input_file_read_attempts=200, input_file_read_returned=200,
                input_bytes_read=232 << 20, NPZ_open_attempts=60, NPZ_open_returned=60,
                NPY_member_read_attempts=3000, NPY_member_read_returned=3000,
                NPY_uncompressed_bytes_read=640 << 20))
            inputs = Inputs(plan, reader, checkpoint)
            work = Work(checkpoint)
            registry.append(dict(role="actual_selected_decomposition", work=work))
            bindings = strict(raws[dependencies["core_bindings"]["path"]])
            study = execute(inputs, work, output, checkpoint, auth["original_H"], bindings["proof_sources"], state)
    except BaseException as error:
        latch(error)
    finally:
        phase[0] = "final"
        if output is not None:
            try:
                output.close()
                need(not output.errors, "all_output_streams_closed_without_hidden_error")
            except BaseException as error:
                latch(error, True)
        if inputs is not None:
            try:
                inputs.finish(primary is None and study is not None and study["passed"] is True)
            except BaseException as error:
                latch(error, True)
        if before is not None:
            try:
                after, unused = source_pass(book, ROOT, own, own_pin, dependencies)
                metadata.write(run/"SOURCE_AFTER.json", after)
                need(before == after, "complete_declared_source_closure_unchanged")
            except BaseException as error:
                latch(error, True)
        if runtime_before is not None:
            try:
                runtime_after = runtime_guard.snapshot(runtime)
                metadata.write(run/"RUNTIME_AFTER.json", runtime_after)
                need(runtime_before == runtime_after, "same_158_runtime_files_after")
            except BaseException as error:
                latch(error, True)
        for path, wanted in book_pins.items():
            try:
                book.read(Path(path), wanted, 8 << 20)
            except BaseException as error:
                latch(error, True)
    deadline_failed = False
    try:
        final_checkpoint()
    except BaseException as error:
        deadline_failed = True
        latch(error, True)
    passed = (primary is None and study is not None and study["passed"] is True
              and before is not None and before == after
              and runtime_before is not None and runtime_before == runtime_after)
    result = dict(schema="hepta.e96.saved-pixel-decomposition.result.v1", stage=stage, passed=passed,
        primary_failure=state["primary_failure"], source_manifest=own_pin, core_manifest=CORE_PIN,
        study=study, progress=state,
        registered_work=[dict(role=v["role"], report=v["work"].report()) for v in registry],
        inputs=None if inputs is None else inputs.report(),
        source_before_after_equal=before is not None and before == after,
        runtime_before_after_equal=runtime_before is not None and runtime_before == runtime_after,
        runtime_audit=None if runtime_guard is None else runtime_guard.report(),
        metadata_reads_before_RESULT=book.report(), bootstrap=boot,
        metadata_writes_before_RESULT=dict(reserved_bytes=metadata.reserved, events=list(metadata.events)),
        output=None if output is None else output.report(),
        import_time_legacy_Fraction_constants=1 if "exact_cost" in sys.modules else 0,
        scope="Read-only saved three selected endpoints or explicitly synthetic finite oracles; no policy selection change.",
        new_model_calls=0, new_AD_calls=0, new_LP_calls=0, new_exp_log_calls=0,
        parameter_curvature=None, AD_error=None, actual_H_terminal_required=True,
        wall_before_RESULT_seconds=time.monotonic()-start, cpu_before_RESULT_ns=time.process_time_ns()-cpu)
    import json
    try:
        result_pin = metadata.write(run/"RESULT.json", result)
    except BaseException as error:
        latch(error, True)
        fallback = dict(passed=False, complete=False, stage=stage, result=None,
            primary_failure=state["primary_failure"], result_save_failure=failure(error),
            registered_work=result["registered_work"], cleanup_failures=state["cleanup_failures"],
            metadata_returned_bytes=book.bytes,
            original_input_returned_bytes=0 if reader is None else reader.actual["input_bytes_read"],
            metadata_reserved_bytes=metadata.reserved,
            output_written_bytes=0 if output is None else output.written,
            actual_H_terminal_required=True)
        print(json.dumps(fallback, sort_keys=True, separators=(",", ":"), allow_nan=False), flush=True)
        return 1
    if deadline_failed:
        print(json.dumps(dict(passed=False, complete=False, primary_failure=state["primary_failure"],
            result=result_pin, deadline_failed=True, final_inventory=None,
            actual_H_terminal_required=True), sort_keys=True, separators=(",", ":")), flush=True)
        return 1
    final_start = len(book.events)
    try:
        found = inventory(run, final_checkpoint)
        files = {name: book.read(run/name, limit=64 << 20) for name in sorted(found["files"])}
        manifest_pin = metadata.write(run/"MANIFEST.json", dict(
            schema="hepta.e96.saved-pixel-decomposition.files.v1", files=files))
        book.read(run/"MANIFEST.json", manifest_pin, 1 << 20)
        last = inventory(run, final_checkpoint)
        if passed:
            expected = {"AUTHORIZATION_COPY.json", "SOURCE_BEFORE.json", "SOURCE_AFTER.json",
                        "RUNTIME_BEFORE.json", "RUNTIME_AFTER.json", "RESULT.json", "MANIFEST.json"}
            if stage == "qualification":
                expected.add("ORACLES.json")
            else:
                for value in study["selected_endpoints"]:
                    expected.update((value["diagnostic"], value["row_stream"]))
            need(set(last["files"]) == expected and len(expected) == (8 if stage == "qualification" else 13),
                 "final_complete_output_set_including_RESULT_and_MANIFEST")
            for event in metadata.events:
                if event["complete"] and Path(event["path"]).name != "MANIFEST.json":
                    name = Path(event["path"]).name
                    need(files[name] == {k:event[k] for k in ("bytes", "sha256")},
                         "final_metadata_bytes_equal_original_write:"+name)
            need(files["RESULT.json"] == result_pin, "final_RESULT_bytes_equal_prior_write")
        final_checkpoint()
        terminal = dict(schema="hepta.e96.saved-pixel-decomposition.terminal.v1", stage=stage,
            passed=passed, primary_failure=state["primary_failure"], result=result_pin,
            manifest=manifest_pin, final_inventory=last, final_read_events=book.events[final_start:],
            metadata_returned_bytes=book.bytes,
            original_input_returned_bytes=0 if reader is None else reader.actual["input_bytes_read"],
            runtime_maps_returned_bytes=0 if runtime_guard is None else runtime_guard.special["maps_bytes_returned"],
            bootstrap_returned_bytes=sum(v["returned_bytes"] for v in boot),
            metadata_reserved_bytes=metadata.reserved,
            total_output_bytes_written=metadata.reserved+(0 if output is None else output.written),
            wall_before_stdout_seconds=time.monotonic()-start, actual_H_terminal_required=True)
        raw = json.dumps(terminal, sort_keys=True, separators=(",", ":"), allow_nan=False)
        need(len(raw.encode()) <= 65536, "bounded_final_stdout_64KiB")
        print(raw, flush=True)
        final_checkpoint()
        return 0 if passed else 1
    except BaseException as error:
        latch(error, True)
        late = dict(passed=False, complete=False, primary_failure=state["primary_failure"],
                    late_failure=failure(error), cleanup_failures=state["cleanup_failures"],
                    final_read_events=book.events[final_start:], result=result_pin,
                    metadata_returned_bytes=book.bytes,
                    original_input_returned_bytes=0 if reader is None else reader.actual["input_bytes_read"])
        try:
            metadata.write(run/"TERMINAL_ERROR.json", late)
        except BaseException as save_error:
            late["terminal_error_save_failure"] = failure(save_error)
        print(json.dumps(late, sort_keys=True, separators=(",", ":"), allow_nan=False), flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
