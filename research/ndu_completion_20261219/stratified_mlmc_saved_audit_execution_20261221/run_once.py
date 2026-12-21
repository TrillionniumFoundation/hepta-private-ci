"""One bounded owned saved-audit child; the tool must separately observe our exit."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
OWN = ("run_once.py", "PROTOCOL_ZH.md", "EXECUTION_BINDINGS.json", "REQUEST_TEMPLATE.json")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(path):
    require(path.is_file() and not path.is_symlink(), "Regular fixed file: " + str(path))
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read(path):
    return json.loads(path.read_bytes())


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def capture(args):
    require({p.name for p in HERE.iterdir()} == set(OWN) | {"SOURCE_FREEZE.json"}, "Exact executor source inventory")
    own = {name: identity(HERE / name) for name in OWN}
    fid, frozen = identity(HERE / "SOURCE_FREEZE.json"), read(HERE / "SOURCE_FREEZE.json")
    require(fid["sha256"] == args.execution_freeze_sha256
            and frozen["schema"] == "hepta.stratified-saved-audit.execution-freeze.v1"
            and frozen["sources"] == own, "Reviewed executor freeze")
    pins = read(HERE / "EXECUTION_BINDINGS.json")
    require(pins["schema"] == "hepta.stratified-saved-audit.execution-bindings.v1"
            and str(args.source) == pins["science_source"]
            and args.freeze_sha256 == pins["science_freeze"]["sha256"]
            and args.publication == pins["science_publication"]
            and str(args.publication_receipt) == pins["publication_receipt"]["path"]
            and args.publication_receipt_sha256 == pins["publication_receipt"]["sha256"],
            "Fixed published scientific prefix, freeze and real receipt")
    require({p.name for p in args.source.iterdir()} == set(pins["science_files"]), "Seven and only seven scientific files")
    science = {name: identity(args.source / name) for name in pins["science_files"]}
    require(science == pins["science_files"], "Unchanged seven scientific bytes")
    py = pins["python"]
    require(sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 12, 16)
            and sys.version == py["version"] and str(Path(sys.executable).resolve()) == py["resolved"]
            and identity(Path(sys.executable).resolve()) == {k: py[k] for k in ("bytes", "sha256")}, "Fixed CPython executable")
    require(sys.flags.isolated == sys.flags.no_site == sys.flags.ignore_environment == sys.flags.no_user_site == 1
            and sys.flags.optimize == 0 and sys.dont_write_bytecode is True
            and sys.pycache_prefix == str(args.output / "outer_pycache")
            and not Path(sys.pycache_prefix).exists(), "Actual -I -S -B and fresh outer cache prefix")
    standard = {name: identity(Path(pins["stdlib_root"]) / name) for name in pins["stdlib_files"]}
    require(standard == pins["stdlib_files"], "Declared stdlib identities; OS/shared libraries remain a separate scope")
    owner, timeout = Path(pins["owner"]["path"]), Path(pins["timeout"]["path"])
    require(identity(owner) == {k: pins["owner"][k] for k in ("bytes", "sha256")}
            and identity(timeout) == {k: pins["timeout"][k] for k in ("bytes", "sha256")}, "Original Owner and external timeout binary")
    rid, receipt = identity(args.publication_receipt), read(args.publication_receipt)
    require(rid["sha256"] == args.publication_receipt_sha256
            and receipt["schema"] == "hepta.stratified-saved-audit.publication.v1"
            and receipt["publication"] == receipt["actual_remote_head"] == args.publication
            and receipt["source_freeze_sha256"] == args.freeze_sha256
            and receipt["actual_ls_remote_exit_code"] == 0, "Actual scientific publication receipt")
    rows = receipt["readback_checks"]
    require(len(rows) == len({v["name"] for v in rows}) == 7
            and {v["name"]: {k: v[k] for k in ("bytes", "sha256")} for v in rows} == science
            and all(v["content_equal"] is True and v["git_blob_equal"] is True for v in rows), "All seven actual published readbacks")
    return dict(executor=own, executor_freeze=fid, science=science, owner=identity(owner),
                python=identity(Path(sys.executable).resolve()), timeout=identity(timeout),
                stdlib=standard, publication_receipt=rid), pins


def validate_child(root, args, before):
    wanted = {"START.json", "LEVEL_RECHECK.json", "STATE_RECHECK.json", "COMPARISON_RECHECK.json", "AUDIT.json"}
    require({p.name for p in root.iterdir()} == wanted | {"MANIFEST.json"}, "Complete exact child output inventory")
    manifest, result = read(root / "MANIFEST.json"), read(root / "AUDIT.json")
    members = {name: identity(root / name) for name in wanted}
    require(manifest["output_complete"] is True and manifest["excludes_self"] is True
            and manifest["files"] == members, "Every actual child payload hash")
    require(result["schema"] == "hepta.stratified-saved-audit.result.v1" and result["passed"] is True
            and result["exit_code"] == 0 and result["stage"] == "completed" and result["failures"] == []
            and result["publication"] == args.publication and result["source_freeze_sha256"] == args.freeze_sha256,
            "Child's own completion is necessary but does not replace actual wait")
    require(result["source_before"] == result["source_after"]
            and result["source_before"]["source"] == before["science"]
            and result["input_before"] == result["input_after"]
            and sum(len(v) for v in result["input_before"].values()) == 51, "Child source and all saved-input identities stable")
    require(result["states"]["saved_states_loaded"] == result["states"]["saved_states_verified"] == 76035
            and result["comparisons"]["rows"] == 75 and result["comparisons"]["methods_per_row"] == 4
            and result["comparisons"]["affine_stratified_higher"] == 15, "Complete scope and negative rows retained")
    for key in ("newly_solved_dp_tables", "new_dp_optimum_values", "new_atoms", "new_random_draws",
                "new_native_calls", "new_model_calls", "optimizer_updates"):
        require(result[key] == 0, "Saved-data-only scope: " + key)
    return dict(manifest=identity(root / "MANIFEST.json"), audit=members["AUDIT.json"],
                saved_states=76035, comparisons=75, arithmetic_repeated_by_wrapper=False)


def main():
    started = time.monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "output", "publication-receipt"):
        parser.add_argument("--" + key, type=Path, required=True)
    for key in ("freeze-sha256", "execution-freeze-sha256", "publication", "publication-receipt-sha256"):
        parser.add_argument("--" + key, required=True)
    args = parser.parse_args()
    for key in ("source", "output", "publication_receipt"):
        p = getattr(args, key)
        require(p.is_absolute() and not p.is_symlink(), "Explicit absolute nonsymlink path")
        setattr(args, key, p.resolve())
    require(len(args.publication) == 40 and all(c in "0123456789abcdef" for c in args.publication), "Actual fixed publication")
    bindings = read(HERE / "EXECUTION_BINDINGS.json")
    immutable = [HERE, args.source, args.publication_receipt, Path(bindings["owner"]["path"])]
    immutable += [Path(v) for v in bindings["input_roots"].values()]
    require(not args.output.exists() and args.output.parent.is_dir()
            and all(not args.output.is_relative_to(p) and not p.is_relative_to(args.output) for p in immutable), "Fresh disjoint owned output")
    args.output.mkdir(mode=0o700)
    child = args.output / "audit"
    record = dict(schema="hepta.stratified-saved-audit.execution.v1", passed=False, publication=args.publication,
        source_freeze_sha256=args.freeze_sha256, execution_freeze_sha256=args.execution_freeze_sha256,
        actual_processes_started=0, actual_child_exit=None, timed_out=False, errors=[], io_errors=[], events=[],
        interrupted_signals=[], automatic_retry=False, child_output=child.name)
    journal = stdout = stderr = owner = module = None
    previous_signals, cleaning = {}, False

    def emit(value):
        try:
            value = dict(value, index=len(record["events"]) + 1)
            record["events"].append(value)
            journal.write(json.dumps(value, sort_keys=True) + "\n")
            journal.flush()
            os.fsync(journal.fileno())
        except BaseException:
            record["io_errors"].append(traceback.format_exc())

    def interrupt(signum, frame):
        record["interrupted_signals"].append(signum)
        if not cleaning:
            raise InterruptedError("Owned wrapper interrupted: " + str(signum))

    def close_stream(stream):
        if stream is not None:
            try:
                stream.flush()
                os.fsync(stream.fileno())
            except BaseException:
                record["io_errors"].append(traceback.format_exc())
            finally:
                try:
                    stream.close()
                except BaseException:
                    record["io_errors"].append(traceback.format_exc())

    try:
        record["identity_before"], pins = capture(args)
        journal = (args.output / "OWNERSHIP.jsonl").open("x", encoding="utf-8")
        stdout = (args.output / "child.stdout.log").open("xb")
        stderr = (args.output / "child.stderr.log").open("xb")
        spec = importlib.util.spec_from_file_location("hepta_saved_audit_pinned_owner", pins["owner"]["path"])
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        owner = module.Owner(emit)
        for sig in (signal.SIGTERM, signal.SIGINT):
            previous_signals[sig] = signal.signal(sig, interrupt)
        owner.prepare()
        require(not record["io_errors"], "Owner preparation event persisted")
        command = [sys.executable, "-I", "-S", "-B", "-X", "pycache_prefix=" + str(args.output / "child_pycache"),
                   str(args.source / "audit_saved.py"), "--output", str(child),
                   "--cache-prefix", str(args.output / "child_pycache"), "--freeze-sha256", args.freeze_sha256,
                   "--publication", args.publication, "--publication-receipt", str(args.publication_receipt),
                   "--publication-receipt-sha256", args.publication_receipt_sha256]
        for key, path in pins["input_roots"].items():
            command.extend(["--" + key.replace("_", "-"), path])
        record["command"] = command
        save(args.output / "START.json", record)
        require(time.monotonic() - started < 20, "Twenty-second prelaunch bound")
        owner.launch(command, stdout, stderr)
        record["actual_processes_started"] = 1
        require(not record["io_errors"], "Actual launch event persisted")
        record["timed_out"] = owner.wait_leader(300)
        require(not record["timed_out"], "Three-hundred-second child wait exceeded")
    except BaseException:
        record["errors"].append(traceback.format_exc())
    finally:
        cleaning = True
        if owner is not None and owner.process is not None:
            record["actual_processes_started"] = 1
            try:
                owner.terminate_group_once()
            except BaseException:
                record["errors"].append(traceback.format_exc())
            try:
                require(not owner.wait_leader(5), "Owned cleanup terminal observation")
            except BaseException:
                record["errors"].append(traceback.format_exc())
            try:
                terminal = owner.observe_leader()
                record["kernel_terminal"] = module.info_dict(terminal)
                record["actual_child_exit"] = owner.reap_leader()
                require(terminal is not None, "Kernel terminal observation precedes actual Popen.wait")
                expected = terminal.si_status if terminal.si_code == os.CLD_EXITED else -terminal.si_status
                require(record["actual_child_exit"] == expected, "Actual Popen.wait agrees with WNOWAIT")
            except BaseException:
                record["errors"].append(traceback.format_exc())
            if owner.reaped:
                try:
                    record["descendant_cleanup"] = owner.drain_adopted()
                except BaseException:
                    record["errors"].append(traceback.format_exc())
        close_stream(stdout)
        close_stream(stderr)
    try:
        record["identity_after"], _ = capture(args)
        require(record["identity_after"] == record.get("identity_before"), "All declared identities unchanged")
        require(record["actual_child_exit"] == 0 and not record["timed_out"]
                and record.get("kernel_terminal", {}).get("si_code") == os.CLD_EXITED
                and record.get("descendant_cleanup") == dict(complete=True, final_waitid="ECHILD", observed=[], live_polls=0),
                "True normal child exit and final ECHILD with no adopted child")
        record["child_output_validation"] = validate_child(child, args, record["identity_before"])
    except BaseException:
        record["errors"].append(traceback.format_exc())
    if journal is not None:
        emit(dict(event="execution_closed", validation_complete="child_output_validation" in record,
                  errors_before_close=len(record["errors"]), io_errors_before_close=len(record["io_errors"])))
    close_stream(journal)
    for sig, previous in previous_signals.items():
        try:
            signal.signal(sig, previous)
        except BaseException:
            record["errors"].append(traceback.format_exc())
    record["passed"] = "child_output_validation" in record and not any(record[k] for k in ("errors", "io_errors", "interrupted_signals"))
    code = 0 if record["passed"] else 1
    record.update(intended_exit_code=code, actual_external_exit_required=True, main_elapsed_seconds=time.monotonic() - started,
                  timing_scope="Owned audit orchestration, not estimator latency", child_deadline_seconds=240,
                  child_wait_seconds=300, external_term_seconds=350, external_kill_after_seconds=5)
    save(args.output / "RESULT.json", record)
    members = {p.relative_to(args.output).as_posix(): identity(p) for p in sorted(args.output.rglob("*")) if p.is_file()}
    save(args.output / "MANIFEST.json", dict(output_complete=record["passed"], excludes_self=True, files=members))
    print(json.dumps(dict(passed=record["passed"], actual_child_exit=record["actual_child_exit"], intended_exit_code=code)), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
