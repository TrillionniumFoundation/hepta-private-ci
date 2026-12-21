"""Own exactly one frozen saved-margin analysis child; never import its helpers."""
import argparse
import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
MEMBERS = ("supervise.py", "PLAN.json", "EXECUTION_PROTOCOL.md", "SCIENTIFIC_PUBLICATION_RECEIPT.json")


def need(condition, why):
    if not condition:
        raise ValueError(why)


def identity(path):
    path = Path(path)
    need(path.is_file() and not path.is_symlink(), "Ordinary bound file: " + str(path))
    value = path.read_bytes()
    return {"bytes": len(value), "sha256": hashlib.sha256(value).hexdigest()}


def read(path):
    return json.loads(Path(path).read_bytes())


def put(path, value):
    data = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def own_sources(expected):
    need({p.name for p in HERE.iterdir()} == set(MEMBERS) | {"CANDIDATE_MANIFEST.json"}, "Closed outer directory")
    need(identity(HERE / "CANDIDATE_MANIFEST.json")["sha256"] == expected, "Externally pinned outer candidate")
    declared = read(HERE / "CANDIDATE_MANIFEST.json")
    actual = {n: identity(HERE / n) for n in MEMBERS}
    need(declared["files"] == actual, "Every outer source before helper import")
    return actual


def snapshot(plan, own_hash):
    own = own_sources(own_hash)
    source, raw, execution = (Path(plan[k]) for k in ("source", "raw", "original_execution"))
    need(all(p.is_dir() and not p.is_symlink() for p in (source, raw, execution)), "Ordinary bound roots")
    need({p.name for p in source.iterdir()} == set(plan["science_files"]), "Exactly nine published scientific files")
    science = {n: identity(source / n) for n in plan["science_files"]}
    need(science == plan["science_files"], "All scientific bytes before child creation")
    frozen, runtime, pins = (read(source / n) for n in ("SOURCE_FREEZE.json", "RUNTIME_BINDINGS.json", "INPUT_BINDINGS.json"))
    need(frozen["sources"] == {n: v for n, v in science.items() if n != "SOURCE_FREEZE.json"}, "Scientific freeze closure")
    need(sys.flags.isolated and sys.flags.no_site and sys.flags.ignore_environment and sys.dont_write_bytecode
         and not sys.flags.optimize and sys.version == runtime["python"]["version"]
         and sys.implementation.name == "cpython" and sys.implementation.cache_tag == "cpython-312", "Fixed Python and I/S/B")
    python = Path(sys.executable).resolve()
    need(str(python) == runtime["python"]["resolved"] == plan["python"]
         and identity(python) == {k: runtime["python"][k] for k in ("bytes", "sha256")}, "Fixed executable bytes")
    cache = Path(plan["cache_prefix"])
    need(sys.pycache_prefix == str(cache) and not cache.exists() and not cache.is_symlink(), "Same fresh absent cache")
    stdlib = {n: identity(Path(runtime["stdlib_root"]) / n) for n in runtime["stdlib_files"]}
    need(len(stdlib) == 67 and stdlib == runtime["stdlib_files"], "Declared scientific stdlib identities")
    extra = {p: identity(p) for p in plan["ownership_runtime_files"]}
    need(extra == plan["ownership_runtime_files"] and identity(plan["owner"]) == plan["owner_identity"], "Original Owner and declared extra imports")
    timeout = identity(plan["external_timeout"]["path"])
    need(timeout == plan["external_timeout"]["identity"], "Declared external timeout executable")
    need(not {"numpy", "torch", "input_gate", "saved_records", "exact_margin"}.intersection(sys.modules),
         "Supervisor never imports scientific helpers or array libraries")
    loader = {k: os.environ[k] for k in ("LD_PRELOAD", "LD_LIBRARY_PATH", "LD_AUDIT") if k in os.environ}
    need(not loader, "No undeclared loader environment; do not clear it to pass")
    receipt = read(HERE / "SCIENTIFIC_PUBLICATION_RECEIPT.json")
    need(identity(HERE / "SCIENTIFIC_PUBLICATION_RECEIPT.json") == plan["publication_receipt_identity"]
         and receipt["schema"] == "hepta.ordered-f64-margin.publication.v1"
         and receipt["publication"] == receipt["actual_remote_head"] == plan["publication"]
         and receipt["actual_ls_remote_exit_code"] == 0
         and receipt["source_freeze_sha256"] == science["SOURCE_FREEZE.json"]["sha256"], "Actual scientific publication receipt")
    checks = receipt["readback_checks"]
    need(len(checks) == 9 and {r["name"]: {k: r[k] for k in ("bytes", "sha256")} for r in checks} == science
         and all(r["content_equal"] is True and r["git_blob_equal"] is True for r in checks), "All nine real Git readbacks")
    paths = list(raw.rglob("*"))
    need(not raw.is_symlink() and all(not p.is_symlink() and (p.is_file() or p.is_dir()) for p in paths), "Ordinary raw tree")
    old_raw = {str(p.relative_to(raw)): identity(p) for p in paths if p.is_file()}
    old_tools = {n: identity(execution / n) for n in pins["execution_files"]}
    need(old_raw == pins["raw_files"] and old_tools == pins["execution_files"], "All 48 raw files and four original tool receipts")
    return {"own": own, "science": science, "python": identity(python), "stdlib": stdlib,
            "ownership_runtime": extra, "owner": identity(plan["owner"]), "raw": old_raw,
            "original_tools": old_tools, "external_timeout": timeout,
            "cache_absent": True, "loader_environment": loader}


def check_child(output, plan):
    paths = list(output.rglob("*"))
    need(output.is_dir() and not output.is_symlink()
         and all(not p.is_symlink() and (p.is_file() or p.is_dir()) for p in paths), "Ordinary child outputs")
    manifest = read(output / "MANIFEST.json")
    actual = {str(p.relative_to(output)): identity(p) for p in paths
              if p.is_file() and p != output / "MANIFEST.json"}
    need(manifest["output_complete"] is True and actual == manifest["files"], "Complete child output manifest")
    need(set(actual) == {"START.json", "CASES.jsonl", "CASES.csv", "SUMMARY.json", "RESULT.json"}, "Complete success output set")
    result, summary = read(output / "RESULT.json"), read(output / "SUMMARY.json")
    need(result["passed"] is True and result["exit_code"] == 0 and result["completed_cases"] == 60
         and result["failures"] == [] and result["pending"] is None
         and result["publication"] == plan["publication"]
         and result["source_freeze_sha256"] == plan["science_files"]["SOURCE_FREEZE.json"]["sha256"]
         and result["source_before"] == result["source_after"] and result["input_before"] == result["input_after"], "Actual successful saved-data analysis")
    need(all(result[k] == 0 for k in ("new_native_calls", "new_actor_calls", "new_model_calls", "new_random_draws", "optimizer_updates")), "No scientific execution beyond saved analysis")
    with (output / "CASES.jsonl").open("rb") as stream:
        cases = [json.loads(line) for line in stream]
    with (output / "CASES.csv").open(newline="") as stream:
        csv_rows = list(csv.DictReader(stream))
    need(len(cases) == len(csv_rows) == summary["all"]["cases"] == 60
         and len({r["name"] for r in cases}) == 60
         and summary["all"]["mathematical_failures"] == 0, "All saved cases, including inconclusive margins and differences")
    need(result["saved_ledger"]["calls"] == 532 and result["saved_ledger"]["record_rows"] == 1064,
         "Original saved call ledger was fully consumed")
    return {"manifest": identity(output / "MANIFEST.json"), "result": identity(output / "RESULT.json"),
            "cases": 60, "saved_ledger": result["saved_ledger"], "summary": summary}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate-sha256", required=True)
    args = parser.parse_args()
    own_sources(args.candidate_sha256)
    plan = read(HERE / "PLAN.json")
    need(plan["schema"] == "hepta.ordered-f64-margin.execution-plan.v1", "Exact execution-plan schema")
    root = Path(plan["task_root"])
    protected = [HERE, Path(plan["source"]), Path(plan["raw"]), Path(plan["original_execution"]), Path(plan["owner"])]
    need(root.is_absolute() and root == root.resolve() and not root.exists() and not root.is_symlink()
         and all(not root.is_relative_to(p) and not p.is_relative_to(root) for p in protected), "Fresh owned root disjoint from all retained files")
    need(Path(plan["cache_prefix"]) == root / "cache_v1", "Predeclared cache path")
    space = os.statvfs(root.parent)
    need(space.f_bavail * space.f_frsize >= 16 * 1024**2, "Actual output filesystem allowance")
    root.mkdir(mode=0o700)
    journal = (root / "ownership.jsonl").open("x", encoding="utf-8")
    started, errors, io_errors, events, streams = time.monotonic(), [], [], [], []
    owner = before = after = actual_exit = cleanup = output_check = kernel = None
    timed_out = None

    def emit(event):
        event = {"index": len(events) + 1, **event}
        events.append(event)
        try:
            journal.write(json.dumps(event, sort_keys=True) + "\n"); journal.flush(); os.fsync(journal.fileno())
        except Exception as error:
            io_errors.append({"stage": "journal", "type": type(error).__name__, "detail": str(error)})

    def failure(stage):
        errors.append({"stage": stage, "traceback": traceback.format_exc()})
        emit({"event": "failure", "stage": stage})

    try:
        before = snapshot(plan, args.candidate_sha256)
        command = [plan["python"], "-I", "-S", "-B", "-X", "pycache_prefix=" + plan["cache_prefix"],
                   str(Path(plan["source"]) / "analyze.py"), "--raw", plan["raw"], "--execution", plan["original_execution"],
                   "--output", str(root / "analysis"), "--cache-prefix", plan["cache_prefix"],
                   "--freeze-sha256", plan["science_files"]["SOURCE_FREEZE.json"]["sha256"],
                   "--publication", plan["publication"], "--publication-receipt", str(HERE / "SCIENTIFIC_PUBLICATION_RECEIPT.json"),
                   "--publication-receipt-sha256", plan["publication_receipt_identity"]["sha256"]]
        put(root / "START.json", {"command": command, "candidate_sha256": args.candidate_sha256,
            "plan": identity(HERE / "PLAN.json"), "publication": plan["publication"],
            "free_bytes_at_start": space.f_bavail * space.f_frsize, "limits": plan["limits"],
            "upstream_actual_exit_required": True})
        spec = importlib.util.spec_from_file_location("margin_ownership", plan["owner"])
        ownership = importlib.util.module_from_spec(spec); spec.loader.exec_module(ownership)
        owner = ownership.Owner(emit)
        owner.prepare()
        need(not io_errors, "Durable prepare journal")
        for name in ("stdout.log", "stderr.log"):
            streams.append((root / name).open("xb"))
        owner.launch(command, *streams)
        need(not io_errors, "Durable launch journal")
        timed_out = owner.wait_leader(150)
        if timed_out:
            errors.append({"stage": "wait", "error": "Owned child exceeded 150 seconds"})
    except BaseException:
        failure("execute")
    finally:
        if owner is not None and owner.process is not None:
            if not owner.group_attempted and not owner.reaped:
                try: owner.terminate_group_once()
                except BaseException: failure("owned_group_cleanup")
            if not owner.reaped:
                try: actual_exit = owner.reap_leader()
                except BaseException: failure("actual_wait")
            if owner.reaped:
                try: cleanup = owner.drain_adopted()
                except BaseException: failure("final_owned_children")
        for stream in streams:
            try: stream.flush(); os.fsync(stream.fileno())
            except Exception as error: io_errors.append({"stage": "stream_sync", "detail": str(error)})
            try: stream.close()
            except Exception as error: io_errors.append({"stage": "stream_close", "detail": str(error)})
    try:
        after = snapshot(plan, args.candidate_sha256)
        need(before is not None and before == after, "Complete source/runtime/input before and after")
        observed = [e["info"] for e in events if e["event"] == "leader_observed_unreaped" and e.get("info") is not None]
        kernel = observed[-1] if observed else None
        need(actual_exit == 0 and timed_out is False and kernel is not None
             and kernel["si_pid"] == owner.process.pid and kernel["si_code"] == os.CLD_EXITED
             and kernel["si_status"] == 0, "Kernel terminal and actual Popen wait zero")
        need(cleanup is not None and cleanup["complete"] is True and cleanup["final_waitid"] == "ECHILD"
             and cleanup["observed"] == [], "Owned child set completely closed")
        output_check = check_child(root / "analysis", plan)
    except BaseException:
        failure("closure_validation")
    emit({"event": "closed", "actual_child_exit": actual_exit, "timed_out": timed_out,
          "cleanup": cleanup, "output_checked": output_check is not None})
    try: journal.flush(); os.fsync(journal.fileno())
    except Exception as error: io_errors.append({"stage": "journal_final_sync", "detail": str(error)})
    try: journal.close()
    except Exception as error: io_errors.append({"stage": "journal_close", "detail": str(error)})
    passed = not errors and not io_errors and output_check is not None
    put(root / "CHILD_WAIT.json", {"actual_popen_wait_exit": actual_exit, "kernel_terminal": kernel,
        "timed_out": timed_out, "descendant_cleanup": cleanup,
        "actual_children_started": int(owner is not None and owner.process is not None)})
    put(root / "RESULT.json", {"schema": "hepta.ordered-f64-margin.owned-execution.v1", "passed": passed,
        "intended_exit_code": 0 if passed else 1, "upstream_actual_exit_required": True,
        "publication": plan["publication"], "actual_child_exit": actual_exit, "timed_out": timed_out,
        "kernel_terminal": kernel, "descendant_cleanup": cleanup, "events": events,
        "errors": errors, "io_errors": io_errors, "identity_before": before, "identity_after": after,
        "scientific_output": output_check, "wall_seconds": time.monotonic() - started, "automatic_retry": False})
    files = {str(p.relative_to(root)): identity(p) for p in sorted(root.rglob("*")) if p.is_file()}
    put(root / "MANIFEST.json", {"output_complete": passed, "files": files})
    print(json.dumps({"passed": passed, "actual_child_exit": actual_exit, "timed_out": timed_out}), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
