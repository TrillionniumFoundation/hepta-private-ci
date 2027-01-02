"""Single locked-source build, independent admission, and cold qualification."""
import argparse
import datetime
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import traceback

BASE = "research/hcsn/stem_weight_programming_20270101/point_native_v2"
COMPILER = "dc7c2d68440cc030426054e19665b6f20a85290a"
COMPILER_TREE = "4d61e95c141b8bfe27dc668a64954e0be8e26a41"
PROFILE = "hepta.object-task.hia-point-binary64.v1"


def need(value, message):
    if not value:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
    return raw


def git(root, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1",
               GIT_NO_REPLACE_OBJECTS="1", GIT_TERMINAL_PROMPT="0")
    return subprocess.check_output(
        ["git", "--no-optional-locks", "-c", "core.fsmonitor=false",
         "-c", "core.hooksPath=/dev/null", "-C", str(root), *args], env=env, timeout=60)


def clean(root, head):
    need(git(root, "rev-parse", "HEAD").decode().strip() == head, "actual HEAD mismatch")
    need(not git(root, "status", "--porcelain", "--untracked-files=all"),
         "checkout has changes or untracked files")
    need(not git(root, "ls-files", "--others", "--ignored", "--exclude-standard"),
         "checkout has ignored extra/cache files")


def file_bytes(root, relative):
    path = root / relative
    need(not Path(relative).is_absolute() and ".." not in Path(relative).parts,
         "input path is not repository relative")
    need(path.is_file() and not path.is_symlink()
         and path.resolve().is_relative_to(root), "input is not an owned regular file")
    return path.read_bytes()


def snapshot(repo, compiler, source_sha, audit_path):
    clean(repo, source_sha)
    clean(compiler, COMPILER)
    need(git(compiler, "rev-parse", "HEAD^{tree}").decode().strip() == COMPILER_TREE,
         "compiler tree mismatch")
    relative = BASE + "/INPUTS.json"
    raw = file_bytes(repo, relative)
    need(raw == git(repo, "show", source_sha + ":" + relative), "INPUTS differs from committed bytes")
    inputs = json.loads(raw)
    need(inputs["schema"] == "hepta.object-point.qualification-inputs.v1"
         and inputs["compiler_commit"] == COMPILER, "input profile mismatch")
    actual = {}
    for p in inputs["files"]:
        try:
            actual[p] = sha(file_bytes(repo, p))
        except (OSError, ValueError) as error:
            actual[p] = {"error": repr(error)}
    present = [p for p in inputs["namespace_absent"] if os.path.lexists(repo / p)]
    observed = {"source_sha": source_sha, "inputs_sha256": sha(raw), "files": actual,
                "compiler_commit": COMPILER, "compiler_tree": COMPILER_TREE,
                "unexpected_namespace_initializers": present}
    write(audit_path, observed)
    need(actual == inputs["files"], "complete input hash mismatch; see saved snapshot")
    need(not present, "an undeclared namespace initializer appeared")
    return inputs, observed


def tree_hashes(root):
    return {p.relative_to(root).as_posix(): {"bytes": p.stat().st_size,
            "sha256": sha(p.read_bytes())} for p in sorted(root.rglob("*")) if p.is_file()}


def stage(name, argv, cwd, output, timeout):
    started = time.monotonic_ns()
    record = {"name": name, "argv": argv, "cwd": str(cwd), "timeout_seconds": timeout,
              "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "status": "starting"}
    stdout, stderr = output / (name + ".stdout"), output / (name + ".stderr")
    process = None
    try:
        with stdout.open("xb") as out, stderr.open("xb") as err:
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
            process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                       stdout=out, stderr=err, start_new_session=True)
            record["pid"] = process.pid
            try:
                code = process.wait(timeout=timeout)
                record["status"] = "completed"
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                code = process.wait()
                record["status"] = "timed_out"
            record["exit_code"] = code
    except BaseException as error:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
        if process is not None:
            record["exit_code"] = process.returncode
        record.update(status="launcher_failed", error=repr(error), traceback=traceback.format_exc())
        raise
    finally:
        record["elapsed_ns"] = time.monotonic_ns() - started
        record["streams"] = {p.name: {"bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
                             for p in (stdout, stderr) if p.exists()}
        write(output / (name + ".PROCESS.json"), record)
    need(record["status"] == "completed" and record["exit_code"] == 0, name + " did not succeed")
    return record


def admit(repo, compiler, build, inputs, before, build_process):
    """Admit this captured successful build; never trust an arbitrary package."""
    manifest = (build / "build.json").read_bytes()
    record = json.loads(manifest)
    image = (build / "binary64_affine.so").read_bytes()
    core = (build / "checked_core.json").read_bytes()
    kernel = (build / "binary64_affine.hepta").read_bytes()
    runtime = "tools/hcsn/program_cell_20261231/"
    sources = {name: inputs["files"][runtime + ("numeric.py" if name == "numeric.py"
                else "object_tasks/" + name)] for name in
               ("hia_point.py", "hia_point_build.py", "policy.py", "objects.py", "numeric.py")}
    expected_recipe = {"schema": PROFILE, "compiler_repository": "TrillionniumFoundation/Hepta",
                       "compiler_commit": COMPILER, "target": "x86_64-unknown-linux-gnu",
                       "kernel_sha256": inputs["files"]["hia/binary64_affine.hepta"],
                       "kernel_bytes": 35002, "source_module": "binary64_affine", "symbol": "f0",
                       "foreign_buffer_exports": [["f0", 1048576]],
                       "abi": "borrowed-bytes-u64-status-upper32-core-u32-lower32",
                       "consumer_sources": sources}
    need(record["schema"] == PROFILE + ".build" and record["recipe"] == expected_recipe,
         "fresh build recipe differs from independently locked inputs")
    actual, origin = record["build"], record["compiler"]
    need(origin["head"] == COMPILER and origin["tree"] == COMPILER_TREE
         and origin["repository"] == "TrillionniumFoundation/Hepta"
         and origin["tracked_clean"] is True and origin["unselected_fresh_process"] is True,
         "actual compiler origin differs")
    inventory = {}
    for row in git(compiler, "ls-tree", "-r", "-z", COMPILER).split(b"\0"):
        if row:
            meta, path = row.split(b"\t", 1)
            mode, kind, blob = meta.split()
            if kind == b"blob":
                inventory[path.decode()] = blob.decode()
    names = set()
    for row in origin["loaded_sources"]:
        raw = file_bytes(compiler, row["path"])
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        need(blob == row["git_blob"] == inventory[row["path"]]
             and sha(raw) == row["sha256"] and len(raw) == row["bytes"],
             "loaded compiler file is not the pinned Git blob")
        names.add(row["module"])
    need({"hepta.hia_agent_assembly", "hepta.hia_program_native"} <= names,
         "missing actual compiler module identities")
    need(kernel == file_bytes(repo, "hia/binary64_affine.hepta")
         and sha(core) == record["checked_core_sha256"] == actual["core_sha256"]
         and sha(image) == record["artifact_sha256"] == actual["artifact_sha256"]
         and len(image) == record["artifact_bytes"] == actual["artifact_bytes"]
         and actual["implementation_sha256"] == origin["implementation_sha256"]
         and actual["status"] == "native_emitted_not_executed"
         and actual["kind"] == "shared" and actual["target"] == expected_recipe["target"]
         and actual["exports"] == ["f0"]
         and actual["foreign_buffer_exports"] == [["f0", 1048576]],
         "fresh binary/Core/source receipt mismatch")
    return {"schema": "hepta.object-point.independent-build-admission.v1",
            "source_sha": before["source_sha"], "inputs_sha256": before["inputs_sha256"],
            "compiler_commit": COMPILER, "compiler_tree": COMPILER_TREE,
            "build_sha256": sha(manifest), "artifact_sha256": sha(image),
            "checked_core_sha256": sha(core), "recipe": expected_recipe,
            "captured_build_process": build_process,
            "authority": "one successful locked-source build independently checked by run.py",
            "native_qualification_completed": False}


def github_source(source_sha):
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return {"site": "local-without-GitHub-event"}
    raw = Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes()
    event, name = json.loads(raw), os.environ["GITHUB_EVENT_NAME"]
    need(os.environ.get("GITHUB_RUN_ATTEMPT") == "1", "automatic/manual reruns are outside this one-shot entry")
    if name == "pull_request":
        need(event["action"] == "opened"
             and event["pull_request"]["head"]["sha"] == source_sha
             and event["pull_request"]["head"]["repo"]["full_name"] == os.environ["GITHUB_REPOSITORY"],
             "qualification must use the actual same-repository opened PR head")
    else:
        need(name == "workflow_dispatch" and event["inputs"]["source_commit"] == source_sha,
             "dispatch source mismatch")
    return {"site": "GitHub Actions", "event_sha256": sha(raw), "event": name,
            "run_id": os.environ["GITHUB_RUN_ID"], "run_attempt": os.environ["GITHUB_RUN_ATTEMPT"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "source-sha", "compiler", "output", "execution-id"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    repo, compiler = Path(args.repo).resolve(), Path(args.compiler).resolve()
    output = Path(args.output).resolve()
    need(not output.is_relative_to(repo) and not output.is_relative_to(compiler),
         "evidence output must be outside both checkouts")
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    started = time.monotonic_ns()
    report = {"schema": "hepta.object-point.one-shot-run.v1", "status": "running",
              "execution_id": args.execution_id, "automatic_retries": 0,
              "application_runs": 0, "source_sha": args.source_sha}
    before, admission_raw, build_before = None, None, None
    try:
        need(re.fullmatch("[0-9a-f]{40}", args.source_sha) is not None, "exact source SHA required")
        need(Path(__file__).resolve() == repo / BASE / "run.py", "runner escaped source checkout")
        report["execution"] = github_source(args.source_sha)
        need(importlib.metadata.version("numpy") == "2.3.5", "numpy must equal 2.3.5")
        report["numpy"], report["python"] = "2.3.5", sys.version
        inputs, before = snapshot(repo, compiler, args.source_sha, output / "INPUTS_BEFORE.json")
        build = output / "build"
        process = stage("build", [sys.executable, "-B", "-m",
            "tools.hcsn.program_cell_20261231.object_tasks.hia_point_build",
            "--compiler", str(compiler), "--kernel", str(repo / "hia/binary64_affine.hepta"),
            "--output", str(build)], repo, output, inputs["timeouts"]["build_seconds"])
        _, after_build = snapshot(repo, compiler, args.source_sha, output / "INPUTS_AFTER_BUILD.json")
        need(after_build == before, "inputs changed during the captured build")
        admission = admit(repo, compiler, build, inputs, before, process)
        build_before = tree_hashes(build)
        write(output / "BUILD_BEFORE.json", build_before)
        admission_raw = write(output / "ADMISSION.json", admission)
        os.chmod(output / "ADMISSION.json", 0o444)
        report["admission_sha256"] = sha(admission_raw)
        report["build_artifact_sha256"] = admission["artifact_sha256"]
        qualifier = repo / BASE / "independent/qualify.py"
        stage("qualification", [sys.executable, "-B", str(qualifier),
            "--runtime", str(repo), "--build", str(build),
            "--admission", str(output / "ADMISSION.json"),
            "--protocol", str(repo / BASE / "independent/PROTOCOL_V2.json"),
            "--parent", str(repo / inputs["parent_model"]),
            "--child", str(repo / inputs["child_model"]),
            "--output", str(output / "qualification")],
            repo, output, inputs["timeouts"]["qualification_seconds"])
        result_raw = (output / "qualification/RESULT.json").read_bytes()
        result = json.loads(result_raw)
        need(result["status"] == "passed", "qualifier did not report success")
        report.update(status="passed", qualification_result_sha256=sha(result_raw),
                      totals=result["totals"])
    except BaseException as error:
        report.update(status="failed", error_type=type(error).__name__, error=str(error),
                      traceback=traceback.format_exc())
    finally:
        try:
            if before is not None:
                _, after = snapshot(repo, compiler, args.source_sha, output / "INPUTS_AFTER.json")
                need(before == after, "inputs changed by build/qualification/failure")
            if build_before is not None:
                build_after = tree_hashes(output / "build")
                write(output / "BUILD_AFTER.json", build_after)
                need(build_after == build_before, "original build package changed during qualification")
            if admission_raw is not None:
                need((output / "ADMISSION.json").read_bytes() == admission_raw,
                     "independent admission changed after freezing")
        except BaseException as error:
            report.update(status="failed", final_identity_error=repr(error),
                          final_identity_traceback=traceback.format_exc())
        report["elapsed_ns"] = time.monotonic_ns() - started
        write(output / "RUN_RESULT.json", report)
        inventory = tree_hashes(output)
        write(output / "ARTIFACTS.json", {"schema": "hepta.object-point.run-artifacts.v1",
                                        "excludes": ["ARTIFACTS.json"], "files": inventory})
    print(json.dumps(report, sort_keys=True, allow_nan=False))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
