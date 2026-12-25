"""Small direct-entry helpers; reuse the previously executed metadata Book and runtime gate."""
import hashlib
import os
from pathlib import Path
import stat
import sys
import time
import types

HELPERS = {
 "e96_qual_owner_io": (5778, "656e704aa666710d5d0bca32b2fe8a92719f738d423d798911d85a451193a5e3"),
 "e96_qual_owner_gate": (7354, "b85a7183ac0cbbceb077430c455c66fd8837fa7855f1c66fe61a0853ef7cc566")}
QUAL = Path("/home/qian-qi/.cache/ndu-e96-reference-projection-source-282018167c22-v1/qualification_owner_review_v2")


def bootstrap(events):
    for name, (size, sha) in HELPERS.items():
        path, fd, primary = QUAL/(name+".py"), None, None
        event = dict(path=str(path), bytes=0, complete=False, close_failure=None,
                     close_attempted=False, close_returned=False)
        events.append(event)
        start, cpu = time.perf_counter_ns(), time.process_time_ns()
        try:
            if path.resolve(strict=True) != path: raise ValueError("bootstrap_canonical")
            fd = os.open(path, os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size != size:
                raise ValueError("bootstrap_fixed_regular")
            parts = []
            while True:
                block = os.read(fd, size+1-event["bytes"])
                event["bytes"] += len(block)
                if event["bytes"] > size: raise ValueError("bootstrap_read_cap")
                if not block: break
                parts.append(block)
            after = os.fstat(fd)
            if any(getattr(before,k) != getattr(after,k) for k in
                   ("st_dev","st_ino","st_size","st_nlink","st_mtime_ns","st_ctime_ns")):
                raise ValueError("bootstrap_open_changed")
            raw = b"".join(parts)
            if len(raw) != size or hashlib.sha256(raw).hexdigest() != sha:
                raise ValueError("bootstrap_source_pin")
            closing, fd = fd, None
            event["close_attempted"] = True
            try:
                os.close(closing)
                event["close_returned"] = True
            except BaseException as error:
                event["close_failure"] = dict(type=type(error).__name__, message=str(error))
                raise
            module = types.ModuleType(name)
            module.__file__ = str(path)
            sys.modules[name] = module
            exec(compile(raw, str(path), "exec"), module.__dict__)
            event.update(complete=True, sha256=sha)
        except BaseException as error:
            primary = error
            event["failure"] = dict(type=type(error).__name__, message=str(error))
            raise
        finally:
            try:
                if fd is not None:
                    event["close_attempted"] = True
                    try:
                        os.close(fd)
                        event["close_returned"] = True
                    except BaseException as error:
                        event["close_failure"] = dict(type=type(error).__name__, message=str(error))
                        if primary is None: raise
            finally:
                event.update(wall_ns=time.perf_counter_ns()-start, cpu_ns=time.process_time_ns()-cpu)


def source(book, roots, dependencies):
    from e96_qual_owner_io import inventory, need
    result = {}
    for root, pin in roots:
        manifest, observed = book.json(root/"SOURCE_MANIFEST.json", pin)
        expected = {n:{k:v[k] for k in ("bytes","sha256")} for n,v in manifest["files"].items()}
        expected["SOURCE_MANIFEST.json"] = observed
        current = inventory(root, book.checkpoint, 1 << 20, 64)
        need(set(current["files"]) == set(expected), "closed_published_source_tree")
        for name, wanted in sorted(expected.items()):
            need("/" not in name and name not in (".",".."), "flat_source_name")
            result[str(root/name)] = book.read(root/name, wanted)
    for item in dependencies:
        result[item["path"]] = book.read(Path(item["path"]), item)
    return result


class Metadata:
    def __init__(self):
        self.reserved, self.pins = 0, {}

    def write(self, path, value):
        import json
        from e96_qual_owner_io import need
        raw = (json.dumps(value, sort_keys=True, separators=(",",":"), allow_nan=False)+"\n").encode()
        need(self.reserved+len(raw) <= 8 << 20, "all_metadata_reservations_cap")
        self.reserved += len(raw)
        item = dict(bytes_reserved=len(raw), complete=False)
        self.pins[str(path)] = item
        stream, primary = None, None
        try:
            stream = path.open("xb")
            written = stream.write(raw)
            item["bytes_written"] = written
            need(written == len(raw), "full_metadata_write")
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException as error:
            primary = error
            item["failure"] = dict(type=type(error).__name__, message=str(error))
            raise
        finally:
            if stream is not None:
                item["close_attempted"] = True
                try:
                    stream.close()
                    item["close_returned"] = True
                except BaseException as error:
                    item["close_failure"] = dict(type=type(error).__name__, message=str(error))
                    if primary is not None: primary.add_note(str(error))
                    else: raise
        pin = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        item.update(complete=True, **pin)
        return pin

CORE = Path("/home/qian-qi/.cache/ndu-e96-per-input-mac-vertices-source-282018167c22-v1/core_review_v1")
ROOT = Path("/home/qian-qi/.cache/ndu-e96-per-input-mac-vertices-source-282018167c22-v1/execution_review_v2")
RUN = Path("/home/qian-qi/.cache/ndu-e96-per-input-mac-vertices-result-282018167c22-v1")
CORE_PIN = dict(bytes=1690, sha256="297506049c45c56c3445be1403c6d175ba1e2410ba503967a362429176756da5")
KEY = "ndu-e96-per-input-mac-vertices-282018167c22-v1"


def main():
    import json
    import traceback
    start, cpu = time.monotonic(), time.process_time_ns()
    phase = ["study"]
    def checkpoint():
        if time.monotonic()-start >= (840 if phase[0] == "study" else 880):
            raise TimeoutError("saved_vertex_"+phase[0]+"_deadline")
    def final_checkpoint():
        if time.monotonic()-start >= 880:
            raise TimeoutError("saved_vertex_final_deadline")
    bootstrap_events = []
    bootstrap(bootstrap_events)
    from e96_qual_owner_io import Book, inventory, need
    import e96_qual_owner_gate as gate
    need(len(sys.argv) == 3 and Path(__file__).resolve(strict=True) == ROOT/"run_mac_vertices.py",
         "fixed_entry_arguments")
    auth_path, auth_sha = Path(sys.argv[1]), sys.argv[2]
    need(len(auth_sha) == 64 and all(c in "0123456789abcdef" for c in auth_sha), "authorization_sha256")
    book = Book(checkpoint)
    auth, auth_pin = book.json(auth_path)
    need(set(auth) == {"schema","stage","idempotency_key","run_root","new_model_or_AD_or_LP_authorized",
                       "source_manifest","publications","actual_E96_H"}
         and set(auth["publications"]) == {"entry","core","vertex"}
         and auth_pin["sha256"] == auth_sha
         and auth["schema"] == "hepta.e96.saved-MAC-vertices.authorization.v1"
         and auth["stage"] == "saved_per_input_MAC_and_fixed_robust_vertices"
         and auth["idempotency_key"] == KEY and auth["run_root"] == str(RUN)
         and auth["new_model_or_AD_or_LP_authorized"] is False, "one_fixed_saved_math_authorization")
    own, own_pin = book.json(ROOT/"SOURCE_MANIFEST.json", auth["source_manifest"])
    gate.publication(auth["publications"]["entry"], own_pin["sha256"])
    gate.publication(auth["publications"]["core"], CORE_PIN["sha256"])
    gate.publication(auth["publications"]["vertex"], "0e4f3d9f076e28c7cd6eea607a80a8512e5ba84c3f5508a77d6c25bd41bd8645",
                     "dc410a5049324b88a81560c16e1bb227b8ca867d")
    prior = auth["actual_E96_H"]
    need(set(prior) == {"job_id","request_digest","exit_code","complete","durable",
                        "terminal_confirmed","stdout_eof","stderr_eof"}
         and prior["job_id"] == "1a2a77b5a06-d253-1a98f"
         and prior["request_digest"] == "5a2d1b4cdeaaa8d20c7303231bc4faf66adf13ea0e76d4c6dd25c88bb65f58f9"
         and type(prior["exit_code"]) is int and prior["exit_code"] == 0
         and all(prior[k] is True for k in ("complete","durable","terminal_confirmed","stdout_eof","stderr_eof")),
         "previous_actual_E96_terminal_projection")
    bindings, _ = book.json(ROOT/"DEPENDENCIES.json", own["files"]["DEPENDENCIES.json"])
    need(RUN.parent.resolve(strict=True) == RUN.parent and not RUN.exists() and not RUN.is_symlink(),
         "new_exclusive_saved_math_root")
    RUN.mkdir()
    metadata = Metadata()
    state, science, output, reader, primary = {}, None, None, None, None
    before = after = runtime_before = runtime_after = modules_before = modules_after = None
    source_roots = [(ROOT, own_pin), (CORE, CORE_PIN)]
    try:
        metadata.write(RUN/"AUTHORIZATION_COPY.json", auth)
        before = source(book, source_roots, bindings["files"])
        metadata.write(RUN/"SOURCE_BEFORE.json", before)
        retained, _ = book.json(Path(bindings["retained"]["path"]), bindings["retained"])
        extra, _ = book.json(Path(bindings["extra"]["path"]), bindings["extra"])
        runtime_before = gate.runtime(book, retained, extra)
        metadata.write(RUN/"RUNTIME_BEFORE.json", runtime_before)
        expected_paths = [str(p) for p in (ROOT,CORE,bindings["old_core_root"],bindings["old_driver_root"],
                         bindings["vertex_root"],QUAL,gate.STDLIB,gate.STDLIB/"lib-dynload",gate.SITE)]
        sys.path[:] = expected_paths
        import numpy
        from e96_input_io import ReadSet
        from mac_vertex_output import VertexOutput
        from mac_vertex_study import execute
        module_roots = [str(p) for p in (ROOT,CORE,bindings["old_core_root"],bindings["old_driver_root"],
                                        bindings["vertex_root"],QUAL)]
        modules_before = gate.modules(module_roots, expected_paths)
        plan, _ = book.json(CORE/"INPUT_PLAN.json", bindings["input_plan"])
        need(len(plan["pins"]) == 33 and sum(p["bytes"] for p in plan["pins"].values()) == 33292532,
             "fixed_33_input_budget")
        reader, output = ReadSet(plan["pins"], checkpoint), VertexOutput(RUN)
        science = execute(plan, reader, output, checkpoint, final_checkpoint, state)
    except BaseException as error:
        primary = error
        state["failure"] = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
    finally:
        phase[0] = "final"
        if output is not None:
            output.close()
            if output.errors and primary is None:
                primary = ValueError("saved_output_close_failure")
        if before is not None:
            try:
                after = source(book, source_roots, bindings["files"])
                metadata.write(RUN/"SOURCE_AFTER.json", after)
                need(before == after, "all_sources_same_after")
            except BaseException as error:
                state.setdefault("cleanup_failures", []).append(dict(type=type(error).__name__, message=str(error)))
                if primary is None: primary = error
        if runtime_before is not None:
            try:
                runtime_after = gate.runtime(book, retained, extra)
                metadata.write(RUN/"RUNTIME_AFTER.json", runtime_after)
                need(runtime_before == runtime_after, "declared_runtime_same_after")
                if modules_before is not None:
                    modules_after = gate.modules(module_roots, expected_paths)
            except BaseException as error:
                state.setdefault("cleanup_failures", []).append(dict(type=type(error).__name__, message=str(error)))
                if primary is None: primary = error
    deadline_failure = False
    try:
        final_checkpoint()
    except BaseException as error:
        deadline_failure = True
        state.setdefault("cleanup_failures", []).append(dict(type=type(error).__name__, message=str(error)))
        if primary is None: primary = error
    passed = primary is None and science is not None and science["passed"] is True
    failure = None if primary is None else dict(type=type(primary).__name__, message=str(primary))
    progress = {k:v for k,v in state.items() if k not in ("base_arithmetic","row_arithmetic")}
    for key in ("base_arithmetic","row_arithmetic"):
        if key in state: progress[key] = state[key].report()
    result = dict(schema="hepta.e96.saved-MAC-vertices.direct-result.v1", passed=passed,
        failure=failure, science=science, progress=progress,
        inputs=None if reader is None else reader.report(), output=None if output is None else output.report(),
        bootstrap=bootstrap_events, metadata_reads_before_RESULT=book.report(),
        metadata_writes_before_RESULT=dict(reserved_bytes=metadata.reserved, files=metadata.pins),
        modules_before=modules_before, modules_after=modules_after,
        source_before_after_equal=before is not None and before == after,
        runtime_before_after_equal=runtime_before is not None and runtime_before == runtime_after,
        wall_before_RESULT_seconds=time.monotonic()-start, cpu_before_RESULT_ns=time.process_time_ns()-cpu,
        new_model_calls=0, new_AD_calls=0, new_LP_solves=0, formed_parameter_candidates=0,
        feasibility_solved=False, actual_H_terminal_required=True, upstream_cost_not_erased=True)
    metadata.write(RUN/"RESULT.json", result)
    if deadline_failure:
        print(json.dumps(dict(schema="hepta.e96.saved-MAC-vertices.terminal.v1", passed=False,
            complete=False, failure=failure, result=metadata.pins[str(RUN/"RESULT.json")],
            final_inventory=None, deadline_failure=True, actual_H_final_evidence_required=True),
            sort_keys=True, separators=(",",":")), flush=True)
        return 1
    found = inventory(RUN, final_checkpoint, 192 << 20, 32)
    files = {name:book.read(RUN/name, limit=64 << 20) for name in sorted(found["files"])}
    metadata.write(RUN/"MANIFEST.json", dict(schema="hepta.e96.saved-MAC-vertices.files.v1", files=files))
    book.read(RUN/"MANIFEST.json", metadata.pins[str(RUN/"MANIFEST.json")], 1 << 20)
    final = inventory(RUN, final_checkpoint, 192 << 20, 32)
    if passed:
        expected = {str(seed)+"/"+name for seed in (7103,8207,9301)
                    for name in ("MAC_ROWS.jsonl.gz","VERTEX_ROWS.jsonl.gz","SUMMARY.json")}
        expected |= {"AUTHORIZATION_COPY.json","SOURCE_BEFORE.json","SOURCE_AFTER.json",
                     "RUNTIME_BEFORE.json","RUNTIME_AFTER.json","RESULT.json","MANIFEST.json"}
        need(set(final["files"]) == expected and final["file_count"] == 16,
             "complete_output_inventory_includes_final_metadata")
    final_checkpoint()
    print(json.dumps(dict(schema="hepta.e96.saved-MAC-vertices.terminal.v1", passed=passed,
        result=metadata.pins[str(RUN/"RESULT.json")], manifest=metadata.pins[str(RUN/"MANIFEST.json")],
        final_inventory=final, explicit_read_bytes=book.bytes+(0 if reader is None else reader.bytes),
        metadata_reserved=metadata.reserved, elapsed_before_stdout_seconds=time.monotonic()-start,
        original_sources_unchanged=before is not None and before == after,
        actual_H_final_evidence_required=True), sort_keys=True, separators=(",",":")), flush=True)
    final_checkpoint()
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
