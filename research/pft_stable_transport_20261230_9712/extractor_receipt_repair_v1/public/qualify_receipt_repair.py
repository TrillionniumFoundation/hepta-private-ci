"""Finite standard-library fault qualification, never a model qualification."""
import ast
import contextlib
import errno
import hashlib
import importlib.metadata
import io
import json
import os
from pathlib import Path
import resource
import sys
import tempfile
import time
import traceback
import types

SOURCE_SHA = "a71e425c7db438b4e1dca0b0f8409ee38dc152626b2d63663dc9696ea8231563"
ASSERTIONS = 0
CASES = []


def check(condition, label):
    global ASSERTIONS
    ASSERTIONS += 1
    if not condition:
        raise AssertionError(label)


@contextlib.contextmanager
def replace_attribute(owner, name, value):
    previous = getattr(owner, name)
    setattr(owner, name, value)
    try:
        yield
    finally:
        setattr(owner, name, previous)


def rejects(function, kind=Exception):
    try:
        function()
    except kind:
        return True
    return False


def main():
    source, output = map(Path, sys.argv[1:3])
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA:
        raise ValueError("Qualification source SHA differs")
    def audit(event, args):
        if event.startswith("socket.") or event in ("subprocess.Popen", "os.system", "os.posix_spawn", "os.exec"):
            raise RuntimeError("No network or subprocess is admitted in this qualification")
    sys.addaudithook(audit)
    module = types.ModuleType("frozen_receipt_repair")
    module.__file__ = str(source)
    exec(compile(raw, str(source), "exec"), module.__dict__)
    forbidden = ("numpy", "torch", "laya", "transformers", "safetensors", "tokenizers")
    check(not any(name in sys.modules for name in forbidden), "no initial scientific import")
    tree = ast.parse(raw, filename=str(source))

    def case(name, function):
        before = ASSERTIONS
        try:
            function()
            CASES.append({"name": name, "status": "PASSED", "assertions": ASSERTIONS-before})
        except BaseException as error:
            CASES.append({"name": name, "status": "FAILED", "assertions": ASSERTIONS-before,
                          "error_type": type(error).__name__, "error": str(error)[:2048],
                          "traceback": traceback.format_exc()[-4096:]})

    fixture_counts = {"model_load_attempts": 2, "model_loads": 2, "validated_model_loads": 1,
                      "full_forward_attempts": 9, "full_forwards": 8, "validated_full_forwards": 7}
    def receipt(root):
        root.mkdir()
        value = module.Receipt(root)
        value.data.update(fixture_counts)
        value.data.update(extractor_sha256=SOURCE_SHA, plan_sha256="b"*64)
        return value

    with tempfile.TemporaryDirectory(prefix="fault-cases-", dir=output) as temp:
        base = Path(temp)
        def nominal():
            r = receipt(base/"nominal")
            sink = io.StringIO()
            with contextlib.redirect_stderr(sink):
                ok = r.terminal("FAILED", {"type": "SyntheticValidationFailure", "message": "after API return"})
            saved = json.loads((r.output/"terminal.private.json").read_bytes())
            check(ok is True, "normal terminal persisted")
            check(saved["status"] == "FAILED", "failed science not relabelled")
            check(all(saved[k] == v for k, v in fixture_counts.items()), "six distinct observed counters")
            check(saved["error"]["type"] == "SyntheticValidationFailure", "original failure kept")
            check(sink.getvalue() == "", "no fallback on ordinary write")
        case("terminal_nominal_failed_snapshot", nominal)

        def fallback_case(name, configure, expect_type, before_file=None):
            r = receipt(base/name)
            if before_file is not None:
                (r.output/"terminal.private.json").write_bytes(before_file)
            configure(r)
            sink = io.StringIO()
            with contextlib.redirect_stderr(sink):
                ok = r.terminal("COMPLETED_FULL_BASELINE_FEATURE_EXTRACTION")
            encoded = sink.getvalue().encode()
            v = json.loads(encoded)
            check(ok is False, "file failure returns false")
            check(v["status"] == "TERMINAL_RECORDING_FAILED", "fallback failure status")
            check(v["requested_status"] == "COMPLETED_FULL_BASELINE_FEATURE_EXTRACTION", "request retained separately")
            check(v["observed_counters"] == fixture_counts, "partial cumulative counters retained")
            check(v["quality_or_execution_success_claimed"] is False, "fallback makes no success claim")
            check(v["terminal_file_success"] is False, "no artifact success claim")
            check(v["write_error"]["type"] == expect_type, "primary write error retained")
            check(len(encoded) <= module.FALLBACK_MAX_BYTES, "fallback byte bound")
            if before_file is not None:
                check((r.output/"terminal.private.json").read_bytes() == before_file, "partial original never overwritten")
            return r, v
        case("terminal_existing_partial_file", lambda: fallback_case("existing", lambda r: None, "FileExistsError", b'{"old_partial":'))
        case("terminal_json_encoding_failure", lambda: fallback_case("encoding", lambda r: r.data.update(unserializable={1, 2}), "TypeError"))
        case("terminal_total_artifact_budget_failure", lambda: fallback_case("budget", lambda r: r.data["artifacts"].append({"bytes": 8*module.MIB}), "ValueError"))

        def partial_write():
            original_open = Path.open
            calls = []
            holder = {}
            class PartialWriter:
                def __init__(self, path, mode, *args, **kwargs):
                    self.stream = original_open(path, mode, *args, **kwargs)
                def __enter__(self):
                    return self
                def write(self, data):
                    calls.append(len(data))
                    holder["partial"] = data[:17]
                    self.stream.write(holder["partial"])
                    self.stream.flush()
                    raise OSError(errno.ENOSPC, "injected after partial write")
                def __exit__(self, kind, value, trace):
                    self.stream.close()
            def fail_open(path, mode="r", *args, **kwargs):
                if path == base/"partial"/"terminal.private.json" and mode == "xb":
                    return PartialWriter(path, mode, *args, **kwargs)
                return original_open(path, mode, *args, **kwargs)
            with replace_attribute(Path, "open", fail_open):
                r, v = fallback_case("partial", lambda r: None, "OSError")
            check(len(calls) == 1, "one attempted exclusive terminal write")
            check((r.output/"terminal.private.json").read_bytes() == holder["partial"], "actual partial bytes retained")
        case("terminal_injected_enospc_after_partial_write", partial_write)

        def unicode_stages():
            def prepare(r):
                r.data["stages"] = [{"name": "测"*500, "status": "测"*40,
                                     "cpu_seconds": float("nan"), "wall_seconds": 0.5} for _ in range(150)]
                r.data["error"] = {"type": "测"*500, "message": "测"*4000}
            r, v = fallback_case("unicode", prepare, "ValueError")
            check(v["stage_count"] == 150, "observed original stage count")
            check(v["stage_records_omitted"]+len(v["last_stages"]) == 150, "omissions explicit")
            check(len(v["last_stages"]) <= 64, "bounded last-stage records")
            check(all(s["cpu_seconds"] is None for s in v["last_stages"]), "nonfinite fallback measurements not invented")
        case("terminal_unicode_and_nonfinite_fallback_bound", unicode_stages)

        def stderr_failure():
            r = receipt(base/"stderr_failure")
            (r.output/"terminal.private.json").write_bytes(b"partial")
            class RefusingStderr:
                def write(self, text):
                    raise OSError("injected stderr failure")
                def flush(self):
                    raise AssertionError("unreachable flush")
            with contextlib.redirect_stderr(RefusingStderr()):
                check(rejects(lambda: r.terminal("FAILED"), OSError), "stderr loss is an explicit exception")
            check(r.data["status"] == "TERMINAL_RECORDING_FAILED", "memory state preserves recording failure")
            check((r.output/"terminal.private.json").read_bytes() == b"partial", "stderr loss does not overwrite partial file")
            second_sink = io.StringIO()
            with contextlib.redirect_stderr(second_sink):
                check(r.terminal("DIFFERENT_REQUEST") is False, "failed terminal cannot retry")
            check(second_sink.getvalue() == "", "no repeated fallback bytes")
            check(r.data["terminal_requested_status"] == "FAILED", "original requested status preserved")
        case("terminal_stderr_failure_remains_failure", stderr_failure)

        def main_flush_failure_control():
            controlled = base/"main_flush_control"
            controlled.mkdir()
            plan_path, result_dir = controlled/"plan.json", controlled/"result"
            plan_path.write_text(json.dumps({"source_root": str(controlled/"source"),
                                            "base_directory": str(controlled/"base"), "baselines": {}}))
            held = {}
            def metadata_only_stub(plan, r):
                held["receipt"] = r
                r.data.update(fixture_counts)
                (r.output/"terminal.private.json").write_bytes(b"main-partial")
                return {}, {}, {}, {}
            class FlushFailingSink(io.StringIO):
                writes = 0
                flushes = 0
                def write(self, text):
                    self.writes += 1
                    return super().write(text)
                def flush(self):
                    self.flushes += 1
                    raise OSError("injected after fallback text write")
            sink = FlushFailingSink()
            argv = [str(source), "--plan", str(plan_path), "--output", str(result_dir), "--validate-only"]
            with replace_attribute(sys, "argv", argv), replace_attribute(module, "preflight", metadata_only_stub), contextlib.redirect_stderr(sink):
                exit_code = module.main()
            v = json.loads(sink.getvalue())
            check(exit_code == 1, "real main returns failure after flush exception")
            check(sink.writes == sink.flushes == 1, "one fallback write and flush attempt")
            check(len(sink.getvalue().encode()) <= module.FALLBACK_MAX_BYTES, "whole-control fallback transport byte bound")
            check(v["requested_status"] == "METADATA_VALIDATED_MODEL_NOT_EXECUTED", "original nominal request retained")
            check(held["receipt"].data["terminal_requested_status"] == v["requested_status"], "main exception does not relabel request")
            check(v["observed_counters"] == fixture_counts, "fixture counters retained through actual main control")
            check((result_dir/"terminal.private.json").read_bytes() == b"main-partial", "main never retries partial terminal artifact")
            check(not any(key in sys.modules for key in forbidden), "main control performed no scientific imports")
        case("actual_main_terminal_control_preflight_stub_flush_failure", main_flush_failure_control)

        versions = {name: "1.0.0" for name in module.DEPENDENCY_NAMES}
        bad_locks = [None, {}, {"torch": "1"}, {**versions, "extra": "1"},
                     {**versions, "numpy": True}, {**versions, "numpy": ""},
                     {**versions, "numpy": " 1"}, {**versions, "numpy": "1\n"},
                     {**versions, "numpy": "x"*129}]
        for i, lock in enumerate(bad_locks):
            case("version_lock_reject_"+str(i), lambda lock=lock: check(
                rejects(lambda: module.required_package_versions({"expected_package_versions": lock}), ValueError), "invalid lock rejected"))

        def valid_lock():
            out = module.required_package_versions({"expected_package_versions": versions})
            check(out == versions, "valid exact six-key lock")
            check(out is not versions, "independent lock snapshot")
        case("version_lock_accept_and_copy", valid_lock)

        def metadata_case(name, provider, status, success):
            r = receipt(base/name)
            seen = []
            def observed_provider(key):
                seen.append(key)
                return provider(key)
            with replace_attribute(importlib.metadata, "version", observed_provider):
                if success:
                    observed = module.admit_package_versions(versions, r)
                    check(observed == versions, "controlled metadata equality")
                else:
                    check(rejects(lambda: module.admit_package_versions(versions, r)), "controlled metadata failure rejects")
            check(r.data["dependency_admission"]["status"] == status, "metadata admission state")
            check(r.data["dependency_versions_validated"] is success, "validation flag follows exact result")
            check(r.data["dependency_admission"]["scientific_imports_started"] is False, "no scientific imports needed")
            check(not any(key in sys.modules for key in forbidden), "scientific modules absent")
            return r, seen
        case("metadata_control_equal", lambda: metadata_case("metadata_equal", lambda key: versions[key], "ADMITTED", True))
        def mismatch():
            r, seen = metadata_case("metadata_mismatch", lambda key: "different" if key == "numpy" else versions[key], "REJECTED", False)
            check(seen == list(module.DEPENDENCY_NAMES), "all actual metadata retained before mismatch decision")
            check(r.data["dependency_admission"]["mismatched"] == ["numpy"], "specific mismatch retained")
        case("metadata_control_mismatch", mismatch)
        def unavailable():
            def provider(key):
                if key == "transformers":
                    raise importlib.metadata.PackageNotFoundError(key)
                return versions[key]
            r, seen = metadata_case("metadata_unavailable", provider, "METADATA_UNAVAILABLE", False)
            check(seen == list(module.DEPENDENCY_NAMES)[:3], "metadata stopped at observed failure")
            check(set(r.data["dependency_admission"]["observed"]) == {"torch", "laya"}, "only actual observed prefix retained")
        case("metadata_control_partial_unavailable", unavailable)

        def structural_checks():
            functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
            def increments(function, key):
                return [n.lineno for n in ast.walk(function) if isinstance(n, ast.AugAssign)
                        and isinstance(n.target, ast.Subscript) and isinstance(n.target.slice, ast.Constant)
                        and n.target.slice.value == key]
            panel, loader = functions["collect_panel"], functions["execute_baseline"]
            pf, vf = increments(panel, "full_forwards"), increments(panel, "validated_full_forwards")
            ml, vl = increments(loader, "model_loads"), increments(loader, "validated_model_loads")
            check(len(pf) == len(vf) == len(ml) == len(vl) == 1, "one returned and validated increment per source path")
            check(pf[0] < vf[0] and ml[0] < vl[0], "validation follows API return")
            panel_raises = [n.lineno for n in ast.walk(panel) if isinstance(n, ast.Raise)]
            check(any(pf[0] < x < vf[0] for x in panel_raises), "forward rejection checks separate returned and validated")
            loader_raises = [n.lineno for n in ast.walk(loader) if isinstance(n, ast.Raise)]
            check(any(ml[0] < x < vl[0] for x in loader_raises), "loader rejection checks separate returned and validated")
            text = raw.decode()
            check('("full_forward_attempts", "full_forwards", "validated_full_forwards")' in text,
                  "final coverage covers all forward counters")
            check('("model_load_attempts", "model_loads", "validated_model_loads")' in text,
                  "final coverage covers all load counters")
            main_node = functions["main"]
            terminal_returns = [n for n in ast.walk(main_node) if isinstance(n, ast.Return)
                                and isinstance(n.value, ast.IfExp) and isinstance(n.value.test, ast.Call)
                                and isinstance(n.value.test.func, ast.Attribute) and n.value.test.func.attr == "terminal"]
            check(len(terminal_returns) == 2, "both nominal terminal paths control exit code")
            check(all(isinstance(n.value.body, ast.Constant) and n.value.body.value == 0
                      and isinstance(n.value.orelse, ast.Constant) and n.value.orelse.value == 1
                      for n in terminal_returns), "recording failure exits nonzero")
            metadata_line = next(n.lineno for n in ast.walk(main_node) if isinstance(n, ast.Call)
                                 and isinstance(n.func, ast.Name) and n.func.id == "admit_package_versions")
            scientific_lines = [n.lineno for n in ast.walk(main_node) if isinstance(n, ast.Import)
                                and any(a.name in ("numpy", "torch") for a in n.names)]
            check(all(metadata_line < line for line in scientific_lines), "complete version admission precedes scientific imports")
        case("static_source_counter_and_exit_connections", structural_checks)

    check(hashlib.sha256(source.read_bytes()).hexdigest() == SOURCE_SHA, "frozen extractor unchanged")
    check(not any(name in sys.modules for name in forbidden), "no final scientific import")
    result = {"schema": "pft.extractor-receipt-version-repair.qualification.v1",
              "passed": all(c["status"] == "PASSED" for c in CASES),
              "case_count": len(CASES), "assertions": ASSERTIONS, "cases": CASES,
              "source_sha256": SOURCE_SHA,
              "scope": "actual Receipt/version-admission functions with explicit fault injection; AST counter/exit review",
              "main_terminal_control_preflight_stub": True,
              "fixture_counters_are_not_model_calls": True,
              "real_environment_metadata_admission_executed": False,
              "actual_model_loads": 0, "actual_model_forwards": 0, "numpy_imported": False,
              "source_unchanged": True,
              "observed_process_limits": {
                  "cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
                  "as": list(resource.getrlimit(resource.RLIMIT_AS)),
                  "fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
                  "nofile": list(resource.getrlimit(resource.RLIMIT_NOFILE)),
                  "core": list(resource.getrlimit(resource.RLIMIT_CORE)),
                  "affinity": sorted(os.sched_getaffinity(0)), "nice": os.nice(0)},
              "body_cpu_seconds": time.process_time()-started_cpu,
              "body_wall_seconds": time.perf_counter()-started_wall}
    encoded = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    if len(encoded) > 256*1024:
        raise ValueError("Qualification result byte cap exceeded")
    with (output/"QUALIFICATION_RESULT.json").open("xb") as stream:
        stream.write(encoded)
    print(json.dumps({"passed": result["passed"], "case_count": len(CASES), "assertions": ASSERTIONS,
                      "result_sha256": hashlib.sha256(encoded).hexdigest()}, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
