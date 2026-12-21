"""Isolated byte bootstrap and one owned finite qualification; no retries."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import time
import traceback

OPTIONS = ("freeze-sha256", "publication", "publication-receipt", "publication-receipt-sha256")


def demand(condition, message):
    if not condition:
        raise ValueError(message)


def byte_identity(path):
    demand(path.is_file() and not path.is_symlink(), "Regular bootstrap member")
    data = path.read_bytes()
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def bootstrap(args):
    demand(sys.flags.isolated == 1 and sys.flags.optimize == 0 and sys.dont_write_bytecode,
           "Launch with -I -B, never an implicitly importable source directory")
    demand(not any(n == "torch" or n.startswith("torch.") or n == "numpy" or n.startswith("numpy.")
                   for n in sys.modules), "No scientific import before explicit byte gates")
    here = Path(__file__).absolute().parent
    demand(not any(p.is_symlink() for p in (here, *here.parents)), "Unlinked source path")
    freeze_path, receipt_path = here / "SOURCE_FREEZE.json", Path(args.publication_receipt)
    demand(byte_identity(freeze_path)["sha256"] == args.freeze_sha256
           and byte_identity(receipt_path)["sha256"] == args.publication_receipt_sha256, "Fixed freeze and root receipt bytes")
    freeze, receipt = json.loads(freeze_path.read_bytes()), json.loads(receipt_path.read_bytes())
    demand(freeze["schema"] == "hepta.omni.sampler.locality-freeze.v1", "Declared source freeze schema")
    local = {key[7:]: value for key, value in freeze["files"].items() if key.startswith("source/")}
    demand(len(local) == 17 and all(Path(name).name == name for name in local)
           and "outer_locality.py" in local and "locality_common.py" in local, "Complete flat source set")
    names = set(local) | {"SOURCE_FREEZE.json"}
    demand({p.name for p in here.iterdir()} == names, "No extra module, directory or bytecode entry")
    observed = {name: byte_identity(here / name) for name in names}
    demand(all(observed[name] == value for name, value in local.items()), "All local bytes before first candidate import")
    demand(len(args.publication) == 40 and all(c in "0123456789abcdef" for c in args.publication)
           and receipt["schema"] == "hepta.omni.sampler.locality-publication.v1"
           and receipt["publication"] == args.publication and receipt["source_freeze_sha256"] == args.freeze_sha256
           and receipt["remote_content_and_git_blobs_verified"] is True and receipt["files"] == observed,
           "Actual root Git content/blob readback for all eighteen files")
    sys.path.insert(0, str(here))
    import locality_common as common
    demand(common.HERE == here and set(common.SOURCES) == set(local), "Byte-verified common module")
    return common, dict(files=observed, receipt=byte_identity(receipt_path))


def owned(args, common, initial_byte_gate):
    c, output = common, Path(args.output).absolute()
    binding, prior = c.read_json(c.HERE / "ENVIRONMENT_BINDING.json"), c.read_json(c.HERE / "PRIOR_BINDING.json")
    c.require(output == c.HERE.parent / "qualification_v1", "Exactly the new owned qualification root")
    protected = [c.HERE, Path(binding["files"]["python"]["path"]).parent.parent]
    protected += [Path(v["path"]).parent for group in (binding, prior) for v in group["files"].values()]
    c.require(not any(p.is_symlink() for p in (output, *output.parents)) and all(
        not output.is_relative_to(p.resolve()) and not p.resolve().is_relative_to(output) for p in protected),
        "New unlinked output cannot overlap any retained source, runtime or evidence")
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    for key in c.THREADS:
        os.environ[key] = "1"
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    started, owner, failed, wait_confirmed = time.monotonic(), None, True, False
    record = dict(schema="hepta.omni.sampler.locality-outer.v1", source_publication=args.publication,
        source_freeze_sha256=args.freeze_sha256, phase=args.phase, initial_byte_gate=initial_byte_gate,
        started_utc=datetime.now(timezone.utc).isoformat(), automatic_retry=False,
        passed=False, exit_code=1, output_complete=False, timed_out=False, actual_popen_wait_return=None,
        external_runtime_terminal_required=True, wait_scope="180s leader wait, then owned cleanup; preflight I/O is outside this wait")
    c.write_json(output / "START.json", record)
    events, journal_errors, journal = [], [], None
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
            journal_errors.append(traceback.format_exc())  # Never escape into Owner cleanup.

    try:
        c.require(not journal_errors and sys.version_info[:3] == (3, 14, 4)
                  and Path(sys.executable).resolve() == Path(binding["files"]["python"]["path"]), "Fixed existing Python")
        c.require(shutil.disk_usage(output).free >= 512 << 20, "512 MiB free on the actual ROG output volume")
        record["publication_before"] = c.publication_gate(args.publication, args.publication_receipt,
            args.publication_receipt_sha256, args.freeze_sha256)
        record["identity_before"] = c.verify(args.freeze_sha256)
        record["prior_before"] = c.prior_gate()
        helper = Path(binding["files"]["owner"]["path"])
        c.require(c.identity(helper)["sha256"] == "a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372",
                  "Previously reviewed unchanged Owner")
        spec = importlib.util.spec_from_file_location("locality_owned_child", helper)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        owner = module.Owner(emit)
        owner.prepare()
        c.require(not journal_errors, "Ownership preparation journal healthy")
        command = [binding["files"]["python"]["path"], "-I", "-B", str(c.HERE / "outer_locality.py"),
            "--phase", "qualification", "--role", "child"]
        command += [item for name in OPTIONS for item in ("--" + name, getattr(args, name.replace("-", "_")))]
        command += ["--output", str(output / "inner")]
        record["command"] = command
        c.write_json(output / "COMMAND.json", command)
        with (output / "stdout.txt").open("xb") as stdout, (output / "stderr.txt").open("xb") as stderr:
            owner.launch(command, stdout, stderr)
            c.require(not journal_errors, "Actual launch journal healthy")
            record["timed_out"] = owner.wait_leader(180)
        failed = record["timed_out"]
    except BaseException:
        failed = True
        record["first_failure"] = traceback.format_exc()
        emit(dict(event="outer_failure", failure=record["first_failure"]))
    if owner is not None and owner.process is not None:
        try:
            owner.terminate_group_once()
        except BaseException:
            failed = True
            record["group_cleanup_failure"] = traceback.format_exc()
        terminal = None
        try:
            terminal, deadline = owner.observe_leader(), time.monotonic() + 5
            while terminal is None and time.monotonic() < deadline:
                time.sleep(0.01)
                terminal = owner.observe_leader()
        except BaseException:
            failed = True
            record["terminal_observation_failure"] = traceback.format_exc()
        finally:
            try:
                record["actual_popen_wait_return"] = owner.reap_leader()
                c.require(terminal is not None and terminal.si_pid == owner.process.pid
                    and terminal.si_code in (os.CLD_EXITED, os.CLD_KILLED, os.CLD_DUMPED), "Real WNOWAIT terminal")
                record["kernel_terminal"] = {k: getattr(terminal, k) for k in ("si_pid", "si_uid", "si_signo", "si_status", "si_code")}
                expected = terminal.si_status if terminal.si_code == os.CLD_EXITED else -terminal.si_status
                c.require(record["actual_popen_wait_return"] == expected, "Actual Popen.wait matches kernel terminal")
                record["kernel_expected_returncode"], wait_confirmed = expected, True
            except BaseException:
                failed = True
                record["wait_failure"] = traceback.format_exc()
        try:
            record["descendant_cleanup"] = owner.drain_adopted()
        except BaseException:
            failed = True
            record["descendant_failure"] = traceback.format_exc()
    else:
        record["no_child_created"] = True
    cleanup = record.get("descendant_cleanup", {})
    closed = wait_confirmed and cleanup.get("complete") is True and cleanup.get("final_waitid") == "ECHILD" and cleanup.get("observed") == []
    failed |= not closed or record["actual_popen_wait_return"] != 0
    streams_synced = False
    try:
        if closed:
            for name in ("stdout.txt", "stderr.txt"):
                with (output / name).open("rb") as source:
                    os.fsync(source.fileno())
            streams_synced = True
        record["identity_after"] = c.verify(args.freeze_sha256)
        record["publication_after"] = c.publication_gate(args.publication, args.publication_receipt,
            args.publication_receipt_sha256, args.freeze_sha256)
        record["prior_after"] = c.prior_gate()
        c.require(all(record[k + "_after"] == record.get(k + "_before") for k in ("identity", "publication", "prior")), "All explicit bytes unchanged")
        if not failed:
            record["child_manifest"] = c.manifest_gate(output / "inner")
            child = c.read_json(output / "inner/RESULT.json")
            c.require(child["schema"] == "hepta.omni.sampler.locality-inner.v1" and child["passed"] is True
                and child["exit_code"] == 0 and child["output_complete"] is True
                and child["source_publication"] == args.publication and child["source_freeze_sha256"] == args.freeze_sha256,
                "Closed actual child for the exact publication")
            expected = dict(cases=16, spy_forwards=30, complete_cases=13, incomplete_cases=3,
                completion_classifications=16, total_classify_function_invocations=32, require_complete_calls=16,
                require_complete_returns=13, require_complete_expected_errors=3, old_cases_rerun=0)
            c.require(all(child["observed"][k] == v for k, v in expected.items()) and child["complete_case_records"] == 16,
                      "Observed finite request/forward/completion budgets")
            record["observed"], record["child_result"] = child["observed"], c.identity(output / "inner/RESULT.json")
    except BaseException:
        failed = True
        record["postflight_failure"] = traceback.format_exc()
    emit(dict(event="outer_finalization", process_outputs_closed=closed, gates_passed_before_close=not failed))
    journal_closed = False
    try:
        if journal is not None:
            journal.close()
            journal_closed = journal.closed
    except BaseException:
        journal_errors.append(traceback.format_exc())
    failed |= bool(journal_errors) or not journal_closed or not streams_synced
    complete = closed and streams_synced and journal_closed and not journal_errors
    record.update(passed=not failed, exit_code=int(failed), output_complete=complete, snapshot_only=not complete,
        process_outputs_closed=closed, wait_confirmed=wait_confirmed, streams_synced=streams_synced,
        journal_events=events, journal_errors=journal_errors, journal_close_confirmed=journal_closed,
        elapsed_seconds=time.monotonic() - started, ended_utc=datetime.now(timezone.utc).isoformat())
    c.write_json(output / "RESULT.json", record)
    c.save_manifest(output, complete)
    print(json.dumps({k: record[k] for k in ("passed", "exit_code", "output_complete", "elapsed_seconds")}), flush=True)
    return record["exit_code"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (*OPTIONS, "output"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--phase", choices=("qualification",), required=True)
    parser.add_argument("--role", choices=("outer", "child"), default="outer")
    args = parser.parse_args()
    common, first_gate = bootstrap(args)
    if args.role == "child":
        common.require(Path(args.output).absolute() == common.HERE.parent / "qualification_v1/inner",
                       "Only the owned child output")
        from qualify_locality import main as qualify
        return qualify(args)
    return owned(args, common, first_gate)


if __name__ == "__main__":
    raise SystemExit(main())
