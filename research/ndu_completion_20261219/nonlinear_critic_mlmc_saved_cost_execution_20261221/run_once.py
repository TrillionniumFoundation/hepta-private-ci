"""One owned saved-data child; frozen inputs, nonce path and real kernel waits."""
import argparse
import ctypes
import errno
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import signal
import subprocess
import sys
import sysconfig
import time
import traceback

HERE = Path(__file__).resolve().parent
OWN = ("freeze_identity.py", "run_once.py", "PROTOCOL_ZH.md", "OWNER_BINDING.json")
SCIENCE = ("compare_saved.py", "PROTOCOL_ZH.md", "INPUT_BINDINGS.json")


def require(ok, text):
    if not ok:
        raise ValueError(text)


def identity(path):
    require(path.is_file() and not path.is_symlink(), "Regular file: " + str(path))
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def read(path):
    return json.loads(path.read_bytes())


def dump(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def capture(args):
    sf, ef = args.source / "SOURCE_FREEZE.json", HERE / "SOURCE_FREEZE.json"
    require(identity(sf)["sha256"] == args.freeze_sha256
            and identity(ef)["sha256"] == args.execution_freeze_sha256, "Two published freezes")
    science, execution = read(sf), read(ef)
    require(science["schema"] == "hepta.mlmc-saved-cost.freeze.v1"
            and execution["schema"] == "hepta.mlmc-saved-cost.execution-freeze.v1", "Freeze schemas")
    sources, own = {}, {}
    for root, names, target in ((args.source, SCIENCE, sources), (HERE, OWN, own)):
        require({p.name for p in root.iterdir()} == set(names) | {"SOURCE_FREEZE.json"}, "Exact source inventory")
        target.update({name: identity(root / name) for name in names})
    require(sources == science["sources"] and own == execution["sources"]
            and execution["scientific_freeze"] == identity(sf)
            and execution["child_wait_seconds"] == 60 and execution["cleanup_wait_seconds"] == 5, "Frozen contracts")
    binding = read(HERE / "OWNER_BINDING.json")
    owner = (HERE / binding["relative_path"]).resolve()
    require(identity(owner) == execution["owner"] == {k: binding[k] for k in ("bytes", "sha256")}, "Unchanged Owner")
    runtime, python = execution["runtime"], Path(sys.executable).resolve()
    require(sys.version == runtime["python"]["version"] and str(python) == runtime["python"]["resolved"]
            and sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 12, 16)
            and identity(python) == {k: runtime["python"][k] for k in ("bytes", "sha256")}, "Fixed interpreter")
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
            and not sys.flags.optimize and runtime["flags"] == ["-I", "-S", "-B"], "Isolated flags")
    base = Path(sysconfig.get_path("stdlib")).resolve()
    require(str(base) == runtime["stdlib_root"] and runtime["nonstdlib_modules"] == [], "Stdlib location")
    modules = {name: identity(base / name) for name in runtime["stdlib_files"]}
    require(modules == runtime["stdlib_files"], "Runtime file bytes")
    inputs, pins = {}, read(args.source / "INPUT_BINDINGS.json")
    for key, root in (("parent_source", args.parent_source), ("run", args.saved_run), ("execution", args.saved_execution)):
        for name, expected in pins[key].items():
            inputs[key + "/" + name] = identity(root / name)
            require(inputs[key + "/" + name] == expected, "Fixed input: " + name)
    manifest = read(args.saved_run / "MANIFEST.json")
    require({str(p.relative_to(args.saved_run)) for p in args.saved_run.rglob("*") if p.is_file()}
            == set(manifest) | {"MANIFEST.json"}, "Closed original run")
    for name, expected in manifest.items():
        inputs["run/" + name] = identity(args.saved_run / name)
        require(inputs["run/" + name] == expected, "Original member")
    require(identity(args.publication_receipt)["sha256"] == args.publication_receipt_sha256, "Actual publication receipt")
    receipt = read(args.publication_receipt)
    require(receipt["schema"] == "hepta.mlmc-saved-cost.publication.v1" and receipt["publication"] == args.publication
            and receipt["remote_content_and_git_blobs_verified"] is True and receipt["science"] == sources
            and receipt["execution"] == own and receipt["scientific_freeze"] == identity(sf)
            and receipt["execution_freeze"] == identity(ef), "Published bytes")
    return {"science": sources, "execution": own, "scientific_freeze": identity(sf), "execution_freeze": identity(ef),
            "owner": identity(owner), "python": identity(python), "stdlib": modules,
            "inputs": inputs, "publication_receipt": identity(args.publication_receipt)}


def validate_output(root, args):
    wanted = {"comparisons.jsonl", "COMPARISON.csv", "COUNTEREXAMPLES.json", "SUMMARY.json", "RESULTS_ZH.md", "RESULT.json"}
    manifest, result = read(root / "MANIFEST.json"), read(root / "RESULT.json")
    require(manifest["output_complete"] is True and set(manifest["files"]) == wanted
            and {p.name for p in root.iterdir()} == wanted | {"MANIFEST.json"}, "Closed child output")
    require({name: identity(root / name) for name in wanted} == manifest["files"], "All child output hashes")
    require(result["passed"] is True and result["intended_exit_code"] == 0 and result["completed_rows"] == 15
            and result["publication"] == args.publication and result["source_freeze_sha256"] == args.freeze_sha256
            and result["identity_before"] == result["identity_after"] and result["errors"] == [], "Child result binding")
    with (root / "comparisons.jsonl").open() as stream:
        rows = [json.loads(line) for line in stream]
    require(len(rows) == 15 and len({(v["profile"], v["p"]) for v in rows}) == 15
            and all(v["identity_exact"] is True for v in rows), "All fifteen saved comparisons")
    summary = read(root / "SUMMARY.json")
    require(summary["rows"] == 15 and summary["fine_atoms_read_for_moments"] == 1215
            and summary["new_atoms"] == summary["random_draws"] == summary["model_calls"] == 0, "Postprocessing scope")
    return {"manifest": identity(root / "MANIFEST.json"), "result": identity(root / "RESULT.json"), "rows": 15}


def main():
    parser = argparse.ArgumentParser()
    for name in ("source", "parent-source", "saved-run", "saved-execution", "output", "publication-receipt"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("freeze-sha256", "execution-freeze-sha256", "publication", "publication-receipt-sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    for name in ("source", "parent_source", "saved_run", "saved_execution", "output", "publication_receipt"):
        value = getattr(args, name)
        require(value.is_absolute(), "Absolute paths")
        setattr(args, name, value.resolve())
    require(re.fullmatch("[0-9a-f]{40}", args.publication), "Fixed publication")
    for root in (HERE, args.source, args.parent_source, args.saved_run, args.saved_execution, args.publication_receipt):
        require(not args.output.is_relative_to(root) and not root.is_relative_to(args.output), "Fresh disjoint output")
    args.output.mkdir(exist_ok=False)
    started, nonce = time.monotonic(), os.urandom(16).hex()
    child_output = args.output / ("aggregation-" + nonce)
    record = {"schema": "hepta.mlmc-saved-cost.execution.v1", "publication": args.publication,
              "nonce": nonce, "nonce_scope": "metadata identity only; no estimator RNG",
              "child_output": child_output.name, "actual_child_exit": None, "timed_out": False,
              "actual_processes_started": 0, "events": [], "failures": [], "io_failures": [], "passed": False}
    journal, stdout, stderr, owner, old_signals = None, None, None, None, {}

    def emit(value):
        try:
            record["events"].append(value)
            journal.write(json.dumps(value, sort_keys=True) + "\n")
            journal.flush()
            os.fsync(journal.fileno())
        except BaseException:
            record["io_failures"].append(traceback.format_exc())

    def interrupt(signum, frame):
        raise InterruptedError("Owned wrapper interrupted: " + str(signum))

    try:
        record["identity_before"] = capture(args)
        journal = (args.output / "OWNERSHIP.jsonl").open("x", encoding="utf-8")
        stdout, stderr = (args.output / "stdout.log").open("xb"), (args.output / "stderr.log").open("xb")
        binding = read(HERE / "OWNER_BINDING.json")
        path = (HERE / binding["relative_path"]).resolve()
        spec = importlib.util.spec_from_file_location("hepta_mlmc_saved_cost_owner", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        owner = module.Owner(emit)
        owner.prepare()
        require(not record["io_failures"], "Prelaunch journal succeeded")
        command = [sys.executable, "-I", "-S", "-B", str(args.source / "compare_saved.py"),
                   "--saved-run", str(args.saved_run), "--saved-execution", str(args.saved_execution),
                   "--parent-source", str(args.parent_source), "--output", str(child_output),
                   "--freeze-sha256", args.freeze_sha256, "--publication", args.publication]
        record["command"] = command
        dump(args.output / "START.json", record)
        require(time.monotonic() - started < 30, "Bounded prelaunch setup")
        for sig in (signal.SIGTERM, signal.SIGINT):
            old_signals[sig] = signal.signal(sig, interrupt)
        owner.launch(command, stdout, stderr)
        record["actual_processes_started"] = 1
        require(not record["io_failures"], "Launch event persisted")
        record["timed_out"] = owner.wait_leader(60)
        require(not record["timed_out"], "Child 60-second wait timed out")
    except BaseException:
        record["failures"].append(traceback.format_exc())
    finally:
        # The verified unreaped leader pins its PGID; no guessed PID is signalled.
        if owner is not None and owner.process is not None:
            record["actual_processes_started"] = 1
            try:
                owner.terminate_group_once()
            except BaseException:
                record["failures"].append(traceback.format_exc())
            try:
                require(not owner.wait_leader(5), "Owned cleanup terminal observation")
                info = owner.observe_leader()
                require(info is not None, "Kernel terminal status before actual waitpid")
                expected = info.si_status if info.si_code == os.CLD_EXITED else -info.si_status
                record["kernel_exit_observation"] = module.info_dict(info)
                record["actual_child_exit"] = owner.reap_leader()
                require(record["actual_child_exit"] == expected, "Popen.wait/waitpid agrees with WNOWAIT")
            except BaseException:
                record["failures"].append(traceback.format_exc())
            if owner.reaped:
                try:
                    record["final_children"] = owner.drain_adopted()
                except BaseException:
                    record["failures"].append(traceback.format_exc())
        for sig, previous in old_signals.items():
            try:
                signal.signal(sig, previous)
            except BaseException:
                record["failures"].append(traceback.format_exc())
        for stream in (journal, stdout, stderr):
            if stream is not None:
                try:
                    stream.flush()
                    os.fsync(stream.fileno())
                except BaseException:
                    record["io_failures"].append(traceback.format_exc())
                finally:
                    try:
                        stream.close()
                    except BaseException:
                        record["io_failures"].append(traceback.format_exc())
    try:
        record["identity_after"] = capture(args)
        require(record["identity_after"] == record.get("identity_before"), "Source/input/runtime identity stable")
        require(record["actual_child_exit"] == 0 and not record["timed_out"]
                and record.get("final_children", {}).get("complete") is True
                and record["final_children"]["final_waitid"] == "ECHILD"
                and record["final_children"]["observed"] == [], "One actual child and final ECHILD")
        record["postprocessing_output"] = validate_output(child_output, args)
    except BaseException:
        record["failures"].append(traceback.format_exc())
    record["passed"] = "postprocessing_output" in record and not record["failures"] and not record["io_failures"]
    code = 0 if record["passed"] else 1
    record.update(intended_wrapper_exit=code, wrapper_actual_exit_requires_external_observation=True,
                  wall_seconds=time.monotonic() - started, automatic_retry=False)
    dump(args.output / "RESULT.json", record)
    members = {str(p.relative_to(args.output)): identity(p) for p in sorted(args.output.rglob("*")) if p.is_file()}
    dump(args.output / "MANIFEST.json", members)
    print(json.dumps({"passed": record["passed"], "actual_child_exit": record["actual_child_exit"],
                      "intended_wrapper_exit": code, "nonce": nonce}), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
