"""One owned 894-comparison qualification; actual child wait and ECHILD required."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
FILES = {"run_once.py", "ownership.py", "EXECUTION_PROTOCOL_ZH.md"}
OWNER_SHA = "a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372"
THREADS = {"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def identity(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def checked(path, expected):
    require(not path.is_symlink() and path.is_file(), "ordinary pinned file")
    actual = identity(path)
    require(actual == {k: expected[k] for k in ("bytes", "sha256")}, "pinned bytes differ: "+str(path))
    return actual


def closed_tree(root, rows, extra=()):
    require(root.is_dir() and not root.is_symlink(), "ordinary closed source root")
    paths = list(root.rglob("*"))
    require(all(not p.is_symlink() and (p.is_file() or p.is_dir()) for p in paths), "no special source members")
    require({str(p.relative_to(root)) for p in paths if p.is_file()} == set(rows) | set(extra), "exact closed tree")
    result = {}
    for name, row in rows.items():
        relative = PurePosixPath(name)
        require(not relative.is_absolute() and ".." not in relative.parts and str(relative) == name,
                "relative fixed member")
        result[str(root / name)] = checked(root / name, row)
    return result


def save(path, value):
    with path.open("xb") as stream:
        stream.write((json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)+"\n").encode())
        stream.flush(); os.fsync(stream.fileno())


def verify(args):
    require(args.freeze.resolve() == HERE / "EXECUTION_FREEZE.json" and not args.freeze.is_symlink(),
            "local execution freeze")
    require(identity(args.freeze)["sha256"] == args.freeze_sha256, "execution freeze SHA")
    freeze = json.loads(args.freeze.read_text())
    require(freeze["schema"] == "hepta.ndu.direct-preference.execution-freeze.v1"
            and set(freeze["files"]) == FILES, "execution freeze schema and inventory")
    before = closed_tree(HERE, freeze["files"], ("EXECUTION_FREEZE.json",))
    require(freeze["files"]["ownership.py"]["sha256"] == OWNER_SHA, "unchanged reviewed Owner")
    require(identity(args.publication_receipt)["sha256"] == args.publication_receipt_sha256,
            "actual execution publication receipt SHA")
    publication = json.loads(args.publication_receipt.read_text())
    require(publication["schema"] == "hepta.ndu.direct-preference.execution-publication.v1"
            and publication["commit"] == args.publication == publication["observed_commit"]
            and publication["source_freeze_sha256"] == args.freeze_sha256
            and publication["all_content_equal"] is True and publication["all_git_blob_equal"] is True
            and publication["actual_ref_exit_code"] == 0, "execution source actual readback")
    science = freeze["science"]
    for name in ("adapter", "base_core", "upstream", "qualification", "prior_run",
                 "prior_execution", "prior_freeze", "publication_receipt"):
        require(Path(science[name]).is_absolute(), "fixed absolute science locations")
    source_freeze = Path(science["qualification"]) / "SOURCE_FREEZE.json"
    require(not source_freeze.is_symlink() and identity(source_freeze)["sha256"] == science["freeze_sha256"],
            "fixed scientific freeze")
    sf = json.loads(source_freeze.read_text())
    require(sf["schema"] == "hepta.ndu.direct-preference.qualification-freeze.v1", "scientific schema")
    for group in ("adapter", "base_core", "qualification", "upstream"):
        before.update(closed_tree(Path(science[group]), sf[group],
                                  ("SOURCE_FREEZE.json",) if group == "qualification" else ()))
    for name in ("prior_run", "prior_execution"):
        prior_root = Path(science[name])
        manifest = prior_root/"MANIFEST.json"
        before[str(manifest)] = checked(manifest, sf[name+"_manifest"])
        before.update(closed_tree(prior_root, json.loads(manifest.read_text())["files"], ("MANIFEST.json",)))
    prior_freeze = Path(science["prior_freeze"])
    require(identity(prior_freeze)["sha256"] == "302f25be042802f833d86d1925f394761fcd485556da4d4b9ad348aa96c1afb6",
            "original 131 qualification freeze")
    before[str(prior_freeze)] = identity(prior_freeze)
    before[str(args.freeze)] = identity(args.freeze)
    before[str(args.publication_receipt)] = identity(args.publication_receipt)
    python = sf["runtime"]["python"]
    require(list(sys.version_info[:3]) == python["version"]
            and Path(sys.executable).resolve() == Path(python["path"]).resolve(), "same fixed Python")
    actual_python = identity(sys.executable)
    require(actual_python == {k: python[k] for k in ("bytes", "sha256")}, "fixed Python bytes")
    before[str(Path(sys.executable).resolve())] = actual_python
    for row in sf["runtime"]["packages"].values():
        entry = row["entry"]
        before[entry["path"]] = checked(Path(entry["path"]), entry)
    receipt = Path(science["publication_receipt"])
    require(identity(receipt)["sha256"] == science["publication_receipt_sha256"], "scientific receipt SHA")
    before[str(source_freeze)] = identity(source_freeze)
    before[str(receipt)] = identity(receipt)
    return freeze, before


def main():
    parser = argparse.ArgumentParser()
    for name in ("freeze", "publication-receipt", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    for name in ("freeze-sha256", "publication", "publication-receipt-sha256"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    started = time.monotonic()
    deadline = started+650
    require(sys.flags.isolated and sys.flags.dont_write_bytecode and not sys.flags.optimize, "fixed -I -B owner")
    require(all(os.environ.get(k) == v for k, v in THREADS.items()), "fixed thread environment")
    freeze, before = verify(args)
    output, science = args.output.resolve(), freeze["science"]
    require(output == Path(freeze["output"]) and not args.output.exists() and not args.output.is_symlink(),
            "fixed fresh output root")
    for source in (HERE, Path(science["prior_freeze"]).resolve().parent,
                   *(Path(science[k]).resolve() for k in ("adapter", "base_core", "qualification", "upstream",
                                                         "prior_run", "prior_execution"))):
        require(output != source and output not in source.parents and source not in output.parents, "no output/source overlap")
    output.mkdir(parents=True)
    cache = output / "fresh_pycache"; cache.mkdir()
    errors, io_failures, events = [], [], []
    log = (output / "EVENTS.jsonl").open("x")
    def emit(event):
        events.append(event)
        try:
            log.write(json.dumps(event, sort_keys=True)+"\n"); log.flush(); os.fsync(log.fileno())
        except BaseException as exc:
            io_failures.append(type(exc).__name__)
    owner = None
    code = kernel_code = None
    timed_out, adopted, science_result = False, None, None
    command = [sys.executable, "-I", "-B", "-X", "pycache_prefix="+str(cache),
               str(Path(science["qualification"]) / "qualify.py"), "--adapter", science["adapter"],
               "--base-core", science["base_core"], "--upstream", science["upstream"],
               "--prior-run", science["prior_run"], "--prior-execution", science["prior_execution"],
               "--prior-freeze", science["prior_freeze"], "--freeze",
               str(Path(science["qualification"]) / "SOURCE_FREEZE.json"),
               "--freeze-sha256", science["freeze_sha256"], "--publication", science["publication"],
               "--publication-receipt", science["publication_receipt"],
               "--publication-receipt-sha256", science["publication_receipt_sha256"],
               "--output", str(output / "science")]
    save(output / "BEFORE.json", before)
    save(output / "COMMAND.json", command)
    with (output / "stdout.log").open("xb") as stdout, (output / "stderr.log").open("xb") as stderr:
        try:
            spec = importlib.util.spec_from_file_location("direct_preference_fixed_owner", HERE / "ownership.py")
            module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
            owner = module.Owner(emit); owner.prepare()
            require(not io_failures and time.monotonic() < deadline, "prelaunch log/deadline")
            owner.launch(command, stdout, stderr)
            require(not io_failures, "launch event recorded")
            timed_out = owner.wait_leader(min(620, max(0, deadline-time.monotonic())))
            if timed_out:
                owner.terminate_group_once(); owner.wait_leader(5)
            info = owner.observe_leader()
            require(info is not None, "terminal leader observed before reap")
            kernel_code = info.si_status if info.si_code == os.CLD_EXITED else -info.si_status
            code = owner.reap_leader()
            require(code == kernel_code, "Popen.wait agrees with kernel terminal")
        except BaseException as exc:
            errors.append(dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc()))
        finally:
            if owner is not None and owner.process is not None and not owner.reaped:
                try:
                    if not owner.group_attempted:
                        owner.terminate_group_once()
                except BaseException as exc:
                    errors.append(dict(phase="owned_cleanup_signal", type=type(exc).__name__, message=str(exc)))
                try:
                    owner.wait_leader(5)
                    info = owner.observe_leader()
                    require(info is not None, "cleanup observed terminal")
                    kernel_code = info.si_status if info.si_code == os.CLD_EXITED else -info.si_status
                    code = owner.reap_leader()
                    require(code == kernel_code, "cleanup actual wait agrees")
                except BaseException as exc:
                    errors.append(dict(phase="owned_cleanup_wait", type=type(exc).__name__, message=str(exc)))
            if owner is not None and owner.reaped:
                try:
                    adopted = owner.drain_adopted()
                except BaseException as exc:
                    errors.append(dict(phase="owned_drain", type=type(exc).__name__, message=str(exc)))
    after = None
    try:
        _, after = verify(args)
        save(output / "AFTER.json", after)
        require(before == after, "all fixed source/runtime anchors unchanged")
    except BaseException as exc:
        errors.append(dict(phase="identity_after", type=type(exc).__name__, message=str(exc)))
    try:
        manifest_path = output / "science" / "MANIFEST.json"
        manifest = json.loads(manifest_path.read_text())
        require(manifest["schema"] == "hepta.ndu.direct-preference.outputs.v1", "scientific output schema")
        closed_tree(output / "science", manifest["files"], ("MANIFEST.json",))
        science_result = json.loads((output / "science" / "RESULT.json").read_text())
        require(science_result["schema"] == "hepta.ndu.direct-preference.qualification.v1"
                and science_result["source_freeze_sha256"] == science["freeze_sha256"]
                and science_result["source_publication"] == science["publication"], "scientific result binding")
        counts = science_result["counts"]
        require(counts["coordinate_comparisons"] == 840 and counts["state_direction_comparisons"] == 54
                and counts["forward_completed"] == 1799 and counts["reverse_completed"] == 6
                and counts["body_steps"] == 5397 and counts["structural_cases"] == 3
                and counts["zero_v_faces"] == 3 and counts["aliasing_forwards"] == 4 and counts["shift_forwards"] == 1
                and science_result["planned_difference_comparisons"] == 894 and science_result["old_model_reruns"] == 0
                and not science_result["errors"] and not science_result["failed_checks"] and not science_result["io_failures"]
                and science_result["source_identity_before_after_equal"] is True and science_result["optimizer_updates"] == 0
                and science_result["training_updates"] == 0 and science_result["passed"] is True,
                "complete fixed qualification passed")
    except BaseException as exc:
        errors.append(dict(phase="scientific_outputs", type=type(exc).__name__, message=str(exc)))
    emit(dict(event="outer_final", kernel_code=kernel_code, actual_popen_wait=code,
              timed_out=timed_out, adopted=adopted, errors=errors, io_failures=list(io_failures)))
    try:
        log.flush(); os.fsync(log.fileno()); log.close()
    except BaseException as exc:
        io_failures.append(type(exc).__name__)
    passed = bool(code == kernel_code == 0 and not timed_out and not errors and not io_failures
                  and adopted is not None and adopted["complete"] is True
                  and adopted["final_waitid"] == "ECHILD" and adopted["observed"] == []
                  and before == after and time.monotonic() < deadline)
    result = dict(schema="hepta.ndu.direct-preference.execution.v1", passed=passed,
                  actual_popen_wait=code, kernel_terminal_code=kernel_code, timed_out=timed_out,
                  adopted=adopted, errors=errors, io_failures=io_failures, events=len(events),
                  source_before_after_equal=before == after, science_result=science_result,
                  source_freeze_sha256=args.freeze_sha256, source_publication=args.publication,
                  elapsed_to_result_seconds=time.monotonic()-started,
                  outer_OS_exit_requires_external_tool_receipt=True)
    save(output / "RESULT.json", result)
    members = {str(p.relative_to(output)): identity(p) for p in sorted(output.rglob("*")) if p.is_file()}
    save(output / "MANIFEST.json", dict(schema="hepta.ndu.direct-preference.execution-outputs.v1", files=members))
    require(time.monotonic() < deadline, "final closure stayed within outer deadline")
    print(json.dumps(dict(passed=passed, actual_popen_wait=code, timed_out=timed_out), sort_keys=True), flush=True)
    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    main()
