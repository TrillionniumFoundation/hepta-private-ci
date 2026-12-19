"""Five frozen synthetic children; no HIA image or model execution."""
from pathlib import Path
import argparse
import errno
import hashlib
import json
import resource
import signal
import sys
import collector


def limits():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (3, 3))
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    base = Path(__file__).resolve().parent
    freeze = json.loads((base / "freeze_v2.json").read_text())
    for name, spec in freeze["files"].items():
        data = (base / name).read_bytes()
        if len(data) != spec["bytes"] or hashlib.sha256(data).hexdigest() != spec["sha256"]:
            raise ValueError("Frozen source changed: " + name)
    c = collector.Collector(output / "completed_cases")
    def run(name, code, **kw):
        return c.run(name, [sys.executable, "-c", code], preexec_fn=limits, **kw)
    good = run("success", "print('success-out',flush=True); import sys; print('success-err',file=sys.stderr,flush=True)")
    abort = run("expected_abort", "import os,sys; print('abort-before',file=sys.stderr,flush=True); os.abort()",
                expected_returncodes=(-signal.SIGABRT,))
    saved = {name: (c.directory / name / "result.json").read_bytes()
             for name in ("success", "expected_abort")}
    timeout = run("timeout", "import sys,time; print('timeout-out',flush=True); print('timeout-err',file=sys.stderr,flush=True); time.sleep(5)",
                  timeout=0.5)
    exception = run("exception_return", "import sys; print('exception-out',flush=True); print('exception-before',file=sys.stderr,flush=True); raise RuntimeError('synthetic-exception-marker')")
    complete = c.finish("Four synthetic child cases including expected failures; no HIA execution")
    fault = collector.Collector(output / "storage_failure_case")
    original_write_json = collector.write_json
    def injected_write_json(path, value):
        if Path(path).name == "result.json":
            raise collector.EvidenceStorageError("injected ENOSPC at result.json") from OSError(errno.ENOSPC, "synthetic full disk")
        return original_write_json(path, value)
    def invalid_json(stdout, stderr):
        return json.loads(stdout.read_text())
    storage_exception = None
    finalize_exception = None
    try:
        collector.write_json = injected_write_json
        fault.run("validator_and_storage", [sys.executable, "-c",
                  "import sys; print('not-json',flush=True); print('raw-stderr-kept',file=sys.stderr,flush=True)"],
                  preexec_fn=limits, validate=invalid_json)
    except collector.EvidenceStorageError as exc:
        storage_exception = str(exc)
    finally:
        collector.write_json = original_write_json
    try:
        fault.finish("This must be rejected")
    except collector.EvidenceStorageError as exc:
        finalize_exception = str(exc)
    def raw(name, stream):
        return (c.directory / name / (stream + ".bin")).read_bytes()
    f = fault.directory / "validator_and_storage"
    checks = {
        "normal_raw_streams_exact": good["passed"] and raw("success", "stdout") == b"success-out\n" and raw("success", "stderr") == b"success-err\n",
        "abort_raw_stderr_retained": abort["passed"] and abort["returncode"] == -signal.SIGABRT and raw("expected_abort", "stderr") == b"abort-before\n",
        "timeout_partial_both_streams": timeout["timed_out"] and timeout["partial_output"] and not timeout["passed"] and b"timeout-out" in raw("timeout", "stdout") and b"timeout-err" in raw("timeout", "stderr"),
        "timeout_terminal_observed": timeout["terminal_observed"] and timeout["returncode"] == -signal.SIGKILL,
        "unexpected_exit_and_traceback_retained": not exception["passed"] and exception["returncode"] == 1 and b"exception-before" in raw("exception_return", "stderr") and b"synthetic-exception-marker" in raw("exception_return", "stderr"),
        "previous_results_unchanged": all((c.directory / name / "result.json").read_bytes() == data for name, data in saved.items()),
        "four_incremental_result_events": sum(json.loads(line)["event"] == "result" for line in c.journal.read_text().splitlines()) == 4,
        "campaign_does_not_false_pass": complete["case_count"] == 4 and not complete["all_expected_outcomes"],
        "validator_exception_and_raw_output_retained": (f / "validation_exception.txt").is_file() and (f / "stdout.bin").read_bytes() == b"not-json\n" and (f / "stderr.bin").read_bytes() == b"raw-stderr-kept\n",
        "injected_storage_error_propagates": storage_exception is not None and "ENOSPC" in storage_exception and fault.storage_failed,
        "incomplete_campaign_refuses_finalize": finalize_exception is not None and not (fault.directory / "campaign.json").exists() and not (f / "result.json").exists(),
    }
    result = {"schema": "pft-collector-v2-synthetic-result", "checks": checks,
              "all_passed": all(checks.values()), "synthetic_children": 5,
              "injected_storage_failure": "result.json write raises simulated ENOSPC; no actual filesystem was filled",
              "storage_exception": storage_exception, "finalize_exception": finalize_exception,
              "hia_native_images_loaded": 0, "full_native_success_set_rerun": False,
              "freeze_sha256": hashlib.sha256((base / "freeze_v2.json").read_bytes()).hexdigest()}
    collector.write_json(output / "regression_summary.json", result)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["all_passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
