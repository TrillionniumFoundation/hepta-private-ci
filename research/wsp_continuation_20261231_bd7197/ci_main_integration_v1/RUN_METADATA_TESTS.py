"""Bounded synthetic metadata tests only; no compiler or native call."""
import hashlib, importlib.util, json, os, resource, signal, sys, time, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent
BOUND = [{"path":"hia/ndu_bridge_selfhost_custody.py","bytes":13839,"sha256":"8fc4a2d212039a02dda32683b20382fd4bb519e924f631af7a96a00a2b63fd15"},{"path":"hia/tests/test_ndu_bridge_selfhost_custody.py","bytes":15238,"sha256":"54fd157e1c43cb934a0f30ca76cfbf6bd778e10d145983088e1a6e0fdde187f6"},{"path":"hia/qualification_custody.py","bytes":14838,"sha256":"ea5861b42b006b7e84fef345018aedbedee8d6e2b6b351a9658ce31d7c5cb4af"}]
EXPECTED = ["test_valid_metadata_keeps_qualification_false","test_seed_or_selected_source_route_is_rejected_even_with_rehashed_report","test_rehashed_different_B2_bytes_do_not_pass_locked_fixed_point","test_missing_B3_is_rejected","test_changed_owned_receipt_is_rejected","test_rehashed_other_compiler_input_cannot_replace_bound_source","test_omitted_locked_module_is_rejected","test_changed_profile_helper_is_rejected","test_snapshot_detects_after_inventory_artifact_change","test_symlink_inventory_is_rejected_without_reading_target","test_capture_is_create_only_and_only_reads_git_metadata","test_original_frame_only_lock_remains_supported","test_forecast_locked_abi_is_checked","test_forecast_saved_row_abi_is_checked","test_forecast_missing_or_changed_profile_is_rejected","test_changed_forecast_owned_receipt_is_rejected","test_nonowned_module_cannot_claim_allocator_profile","test_duplicate_json_key_is_not_silently_overwritten"]
sys.dont_write_bytecode = True
def identities():
    rows = []
    for x in BOUND:
        b = (ROOT / x["path"]).read_bytes()
        assert len(b) == x["bytes"] and hashlib.sha256(b).hexdigest() == x["sha256"]
        rows.append(dict(x))
    return rows
def save(path, value):
    b = (json.dumps(value, indent=2, default=str) + "\n").encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        at = 0
        while at < len(b):
            n = os.write(fd, b[at:]); assert n > 0; at += n
        os.fsync(fd)
    finally:
        os.close(fd)

def main():
    start = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20, 8 << 20))
    signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
    signal.signal(signal.SIGXCPU, lambda *_: os._exit(152))
    signal.alarm(20)
    out = ROOT / "actual_once"; out.mkdir(mode=0o700)
    before = identities()
    save(out / "INTENT.json", {"expected": EXPECTED, "count": 18, "sources": before,
         "scope": "synthetic metadata only", "automatic_retry": False})
    denied = []
    def guard(event, args):
        if event in ("subprocess.Popen", "os.system", "os.exec", "os.posix_spawn") or event.startswith("socket."):
            denied.append(event)
            raise RuntimeError("EXTERNAL_EFFECT_REJECTED")
    sys.addaudithook(guard)
    sys.path.insert(0, str(ROOT / "hia"))
    spec = importlib.util.spec_from_file_location("fixed_custody_tests", ROOT / "hia/tests/test_ndu_bridge_selfhost_custody.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    names = unittest.defaultTestLoader.getTestCaseNames(module.CustodyTests)
    assert sorted(names) == sorted(EXPECTED)
    result = unittest.TextTestRunner(stream=sys.stderr, verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(module.CustodyTests))
    after = identities()
    ok = result.wasSuccessful() and result.testsRun == 18 and not denied and after == before
    report = {"schema": "hepta.pr8903.metadata-unit-result.v1", "pass": ok,
        "tests_run": result.testsRun, "names": names, "failures": result.failures, "errors": result.errors,
        "denied_external_attempts": denied, "source_before": before, "source_after": after,
        "python_executable": sys.executable, "python_version": sys.version,
        "wall_prefix_s": time.monotonic() - start, "process_cpu_prefix_s": time.process_time(),
        "compiler_calls": 0, "native_calls": 0, "SDK_calls": 0, "H_process_calls": 0,
        "model_or_science_calls": 0, "actual_CI_pass": False, "production_admitted": False}
    save(out / "RESULT.json", report)
    fd = os.open(out, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    print(json.dumps({"pass": ok, "tests_run": result.testsRun, "source_unchanged": before == after,
         "wall_prefix_s": report["wall_prefix_s"], "process_cpu_prefix_s": report["process_cpu_prefix_s"]}))
    raise SystemExit(0 if ok else 1)
if __name__ == "__main__":
    main()
