"""SOURCE ONLY: finite module-rejection diagnostics; no real package/model execution."""
import argparse
import ast
from contextlib import contextmanager
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback
from types import SimpleNamespace

PINS = {
    "loaded_closure.py": (21871, "33d5a85050ffc0f99b3bda2752d976d2fe2a26a9f05b6a78da824d82f16831d9"),
    "worker.py": (20381, "2a68d58ddc6aa9a9c1ed5ae4b87a331c859edb4e3f1353aa74ac929d55519974"),
    "official_wheels.py": (13249, "7b0262cc361d4e61835fbee27df70ff44d62d45b6e4db4d091eb38de91f9b811"),
    "torch_overlay.py": (9468, "de35313ebb911d415120fa5faa9af138b7e4a18e7c0c7c1a8a12a2a4a06bb67c"),
}
CASES = ("trusted", "virtual", "unowned", "missing", "symlink",
         "trusted_mismatch", "bytecode", "snapshot_io", "rejection_io",
         "close_failure", "budget", "unicode")
CHECKS = 0


def need(ok, name):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise AssertionError(name)


def identity(path):
    before = path.stat()
    raw = path.read_bytes()
    after = path.stat()
    if ((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) !=
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)):
        raise AssertionError("read_identity_stable")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def pack(value):
    return (json.dumps(value, sort_keys=True, allow_nan=False,
                       separators=(",", ":"), ensure_ascii=True) + "\n").encode()


def write(path, value):
    with path.open("xb") as stream:
        stream.write(pack(value))
        stream.flush()
        os.fsync(stream.fileno())


def verify_source(root):
    need(root.is_dir() and not root.is_symlink(), "ordinary_source_root")
    need(set(p.name for p in root.iterdir()) == set(PINS), "exact_four_source_members")
    result = {}
    for name, (size, sha) in PINS.items():
        path = root / name
        need(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1,
             "ordinary_source_member")
        result[name] = identity(path)
        need(result[name] == {"bytes": size, "sha256": sha}, "fixed_source:" + name)
    return result


def worker_order(source):
    tree = ast.parse((source / "worker.py").read_bytes())
    run = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "run")
    blocks = [node for node in ast.walk(run) if isinstance(node, ast.If) and
              ast.unparse(node.test) == "action == 'closure' and closure is not None"]
    need(len(blocks) == 1, "one_worker_closure_cleanup")
    body = [ast.unparse(node) for node in blocks[0].body]
    need(body[0] == "diagnostics = closure.diagnostics()" and
         body[1] == "result['loaded_closure_diagnostics'] = diagnostics" and
         body[-1] == "result['loaded_closure'] = closure.close()", "attach_before_close")
    need("result['passed'] = False" in body[2], "permanent_rejection_failure")
    return {"method": "AST only; worker not imported or executed", "statements": body}


def load_candidate(source):
    need(not any(name in sys.modules for name in ("loaded_closure", "official_wheels", "torch_overlay")),
         "candidate_first_import")
    sys.path.insert(0, str(source))
    try:
        spec = importlib.util.spec_from_file_location("loaded_closure", source / "loaded_closure.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
    finally:
        need(sys.path.pop(0) == str(source), "restore_source_path")
    return module


def blank(module, directory, trusted):
    # The constructor and whole-wheel preimport are explicitly outside this fixture.
    closure = module.LoadedClosure.__new__(module.LoadedClosure)
    closure.output = directory / "closure"
    closure.output.mkdir()
    closure.deadline = time.monotonic() + 30
    closure.wheels = SimpleNamespace(wire_bytes=0, requests=[], cache={})
    closure.known, closure.checked, closure.distributions, closure.observations = {}, {}, {}, []
    closure.trusted, closure.provider_system, closure.provider_devices = trusted, {}, {}
    closure.owner_index, closure.native_versions, closure.expected_base = {}, {}, {}
    closure.observation_bytes = closure.diagnostic_reserved_bytes = 0
    closure.module_snapshots, closure.module_rejections, closure.diagnostic_errors = [], [], []
    closure.events = []
    closure.emit = closure.events.append
    return closure


@contextmanager
def fixtures(module, modules, io_fault):
    original_sys, original_path, original_write = module.sys, module.Path, module.write_new
    map_reads = []
    def path(*args):
        if args == ("/proc/self/maps",):
            def empty():
                map_reads.append("synthetic_empty")
                return ""
            return SimpleNamespace(read_text=empty)
        return Path(*args)
    def injected(path, raw):
        snapshot = path.name.endswith(".modules.json")
        rejection = path.name.endswith(".rejection.json")
        if rejection and io_fault in {"rejection", "fsync"}:
            raise OSError("injected_rejection_write")
        if snapshot and io_fault in {"write", "flush", "fsync"}:
            with path.open("xb") as stream:
                if io_fault == "write":
                    raise OSError("injected_snapshot_write")
                stream.write(raw)
                if io_fault == "flush":
                    raise OSError("injected_snapshot_flush")
                stream.flush()
                raise OSError("injected_snapshot_fsync")
        return original_write(path, raw)
    module.sys, module.Path, module.write_new = SimpleNamespace(modules=modules), path, injected
    try:
        yield map_reads
    finally:
        module.sys, module.Path, module.write_new = original_sys, original_path, original_write


def check_records(directory, closure, raw_modules, expected, captured, map_reads):
    diag = closure.diagnostics()
    need(len(diag["module_snapshots"]) == 1, "one_attempt_snapshot")
    snapshot = diag["module_snapshots"][0]
    if snapshot["persisted"]:
        path = directory / "closure" / snapshot["file"]
        need(identity(path) == snapshot["identity"], "snapshot_full_byte_identity")
        observed = json.loads(path.read_bytes())
        need(observed == {"label": "fixture", "stage": "modules_precheck",
                          "modules": raw_modules, "admission_checked": False}, "snapshot_exact_raw_mapping")
    if expected is None:
        need(captured is None and not diag["module_rejections"] and not diag["io_or_budget_errors"],
             "accepted_without_rejection")
        need(closure.observations == ["fixture"] and map_reads == ["synthetic_empty"], "accepted_observation")
    else:
        need(captured is not None and captured["type"] == expected[0] and
             captured["message"].startswith(expected[1]), "original_expected_exception")
        need(len(diag["module_rejections"]) == 1 and not closure.observations and not map_reads,
             "rejected_before_maps_and_no_success")
        rejection = diag["module_rejections"][0]
        need(rejection["failure_type"] == captured["type"] and
             rejection["failure_rule"] == captured["message"] and
             rejection["module_snapshot"] == snapshot, "original_failure_and_snapshot")
        if rejection["rejection_record_persisted"]:
            p = directory / "closure" / "fixture.rejection.json"
            need(identity(p) == rejection["rejection_record_identity"], "rejection_full_byte_identity")
            expected_content = {k: v for k, v in rejection.items()
                                if k not in {"rejection_record_identity", "rejection_record_persisted"}}
            need(json.loads(p.read_bytes()) == expected_content, "no_self_referential_receipt")
    return diag


def attempt(module, case, directory, io_fault=None):
    directory.mkdir()
    dynamic = directory / ("动态.py" if case == "unicode" else "fixture.py")
    dynamic.write_text("# fixture bytes only; never imported\n", encoding="utf-8")
    file_name, module_name = str(dynamic), "módulo.诊断" if case == "unicode" else "fixture"
    trusted, raw_modules, link, link_receipt = {}, {}, None, None
    expected = ("ValueError", "unowned_loaded_file_outside_declared_system_roots")
    if case == "trusted":
        trusted[str(dynamic.resolve())] = identity(dynamic)
        expected = None
    elif case == "virtual":
        raw_modules = {"none": None, "virtual": "<synthetic>"}
        expected = None
    elif case == "missing":
        file_name = str(directory / "absent.py")
        expected = ("FileNotFoundError", "[Errno 2]")
    elif case == "symlink":
        link = directory / "link.py"
        link.symlink_to(dynamic)
        file_name = str(link)
    elif case == "trusted_mismatch":
        trusted[str(dynamic.resolve())] = {"bytes": dynamic.stat().st_size, "sha256": "0" * 64}
        expected = ("ValueError", "official_distribution_member_bytes:")
    elif case == "bytecode":
        file_name = str(directory / "absent.pyc")
        expected = ("ValueError", "no_unbound_loaded_bytecode")
    elif case == "snapshot_io":
        expected = ("OSError", "injected_snapshot_" + io_fault)
    elif case == "budget":
        expected = ("ValueError", "complete_loaded_observations_fit_artifact_contract")
    if not raw_modules:
        raw_modules = {module_name: file_name}
    modules = {name: SimpleNamespace(__file__=value) for name, value in raw_modules.items()}
    closure = blank(module, directory, trusted)
    if case == "budget":
        closure.observation_bytes = 32 << 20
    close_file = directory / "known_before_close.py"
    if case == "close_failure":
        close_file.write_text("# unchanged-at-registration\n", encoding="utf-8")
        closure._remember(close_file, identity(close_file), "synthetic_fixture")
    captured = None
    try:
        with fixtures(module, modules, io_fault) as map_reads:
            try:
                closure.observe("fixture", fetch=False)
            except BaseException as exc:
                captured = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        if link is not None:
            link_receipt = {"name": str(link), "target": os.readlink(link),
                            "resolved": str(link.resolve(strict=True)), "fixture_only": True}
            link.unlink()  # Remove only the just-created test link; retain its complete target and receipt.
            link_receipt["removed_after_observation"] = not link.is_symlink() and not link.exists()
    diag = check_records(directory, closure, raw_modules, expected, captured, map_reads)
    if expected is not None:
        rejection = diag["module_rejections"][0]
        if case in {"snapshot_io", "budget"}:
            need(rejection["stage"] == "modules_snapshot" and rejection["module_name"] is None and
                 rejection["original_filename"] is None and rejection["resolved_path"] is None,
                 "preloop_failure_scope")
            need(not diag["module_snapshots"][0]["persisted"] and not closure.checked, "no_admission_after_io")
        else:
            need(rejection["stage"] == "module_loop" and rejection["module_name"] == module_name and
                 rejection["original_filename"] == file_name, "exact_rejected_module")
            resolved = None if case in {"missing", "bytecode"} else str(dynamic.resolve())
            need(rejection["resolved_path"] == resolved, "actual_resolve_or_unavailable")
        logging_failed = case in {"rejection_io", "budget"} or (case == "snapshot_io" and io_fault == "fsync")
        need(bool(diag["io_or_budget_errors"]) == logging_failed, "logging_failure_permanent_latch")
        if case == "snapshot_io" and io_fault == "fsync":
            need(diag["io_or_budget_errors"] == [{"label": "fixture", "failure_type": "OSError",
                 "message": "injected_rejection_write"}] and captured["message"] == "injected_snapshot_fsync",
                 "primary_snapshot_error_survives_secondary_logging_failure")
    cleanup = None
    if case == "close_failure":
        result = {"passed": False, "loaded_closure_diagnostics": diag}
        close_file.write_text("# changed after original rejection\n", encoding="utf-8")
        try:
            closure.close()
        except ValueError as exc:
            cleanup = str(exc)
        need(cleanup == "loaded_closure_changed_at_close", "real_close_identity_failure")
        need(result["loaded_closure_diagnostics"]["module_rejections"] == diag["module_rejections"],
             "attached_diagnostics_survive_close")
    need(not any(name == "torch" or name.startswith(("torch.", "numpy")) for name in sys.modules),
         "no_tensor_model_import")
    return {"case": case, "io_fault": io_fault, "accepted": expected is None, "expected": expected,
            "actual": captured, "diagnostics": diag, "close_error": cleanup,
            "maps_fixture_reads": map_reads, "owned_fixture_link": link_receipt}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    need(sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 14, 4) and
         sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode and
         not sys.flags.optimize, "fixed_offline_interpreter_flags")
    cache = Path(sys.pycache_prefix or "/invalid-missing-cache")
    need(cache.is_dir() and not cache.is_symlink() and not list(cache.rglob("*")), "new_empty_pycache")
    source = args.source.resolve(strict=True)
    before = verify_source(source)
    order = worker_order(source)
    output = args.output.absolute()
    need(not output.exists() and not output.is_symlink() and not output.is_relative_to(source), "new_owned_output")
    output.mkdir(parents=False)
    def reject_runtime(event, arguments):
        if event in {"socket.connect", "subprocess.Popen", "os.posix_spawn", "os.exec", "os.system"}:
            raise RuntimeError("offline_fixture_forbids:" + event)
    sys.addaudithook(reject_runtime)
    result = {"schema": "hepta.omni.r8.diagnostic-fixtures.v1", "passed": False,
              "planned_cases": 12, "planned_observe_calls": 14, "model_calls": 0, "GPU_allocations": 0,
              "source_before": before, "worker_AST_order": order, "records": []}
    started = time.monotonic()
    try:
        module = load_candidate(source)
        for case in CASES:
            variants = ("write", "flush", "fsync") if case == "snapshot_io" else (
                "rejection" if case == "rejection_io" else None,)
            row = {"case": case, "attempts": []}
            result["records"].append(row)
            for variant in variants:
                result["active_attempt"] = {"case": case, "io_fault": variant}
                row["attempts"].append(attempt(module, case,
                    output / (case + ("_" + variant if variant else "")), variant))
            write(output / (case + ".json"), row)
        result["active_attempt"] = None
        attempts = [row for case in result["records"] for row in case["attempts"]]
        need([x["case"] for x in result["records"]] == list(CASES) and len(attempts) == 14, "fixed_complete_plan")
        need(sum(x["accepted"] for x in attempts) == 2, "two_accept_twelve_failed_attempts")
        result.update(passed=True, cases=12, observe_calls=14, accepted_cases=2, rejected_or_fault_cases=10)
    except BaseException as exc:
        result.update(passed=False, failure_type=type(exc).__name__, failure=str(exc),
                      traceback=traceback.format_exc())
    finally:
        try:
            result["source_after"] = verify_source(source)
            need(result["source_after"] == before, "source_unchanged")
            need(not list(cache.rglob("*")), "cache_remains_empty")
        except BaseException:
            result.update(passed=False, final_error=traceback.format_exc())
        result.update(checks=CHECKS, elapsed_seconds=time.monotonic() - started,
                      actual_exit_requires_owned_parent=True)
        write(output / "RESULT.json", result)
        files = {str(p.relative_to(output)): identity(p) for p in sorted(output.rglob("*")) if p.is_file()}
        write(output / "MANIFEST.json", {"files": files})
    print(json.dumps({k: result.get(k) for k in ("passed", "cases", "observe_calls", "accepted_cases",
                                               "rejected_or_fault_cases", "checks")}, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
