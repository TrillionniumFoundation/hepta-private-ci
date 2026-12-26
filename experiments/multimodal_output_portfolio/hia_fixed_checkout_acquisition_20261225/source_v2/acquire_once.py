"""One normal, isolated Git acquisition; no Hepta import or scientific call."""
import argparse
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import signal
import stat
import subprocess
import sys
import time
import traceback

ENTERED = time.monotonic()
DEADLINE = ENTERED + 1800
HERE = Path(__file__).resolve().parent
TASK = Path("/home/qian-qi/work/ndu-hia-efc259-clean-29c21622-20261225-v2")
REPO = TASK / "Hepta"
OUTPUT = TASK / "first_acquisition_v2"
COMMIT = "efc25976cddc127aca6ec763aea404a723adc7e1"
TREE = "afcb128d7e718332bf4995105c331b1ed75b969c"
URL = "https://github.com/TrillionniumFoundation/Hepta.git"
BASE_PYTHON = "/usr/bin/python3.14"
BASE_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
CONFINED_ENV = frozenset((
    "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE",
    "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_QUARANTINE_PATH", "GIT_NAMESPACE", "GIT_SHALLOW_FILE",
    "GIT_REPLACE_REF_BASE"))
TRACE_ENV = frozenset((
    "GIT_TRACE", "GIT_TRACE_PACKET", "GIT_TRACE_CURL", "GIT_CURL_VERBOSE",
    "GIT_TRACE_PERFORMANCE", "GIT_TRACE_SETUP", "GIT_TRACE_SHALLOW",
    "GIT_TRACE2", "GIT_TRACE2_EVENT", "GIT_TRACE2_PERF"))

def remaining():
    value = DEADLINE - time.monotonic()
    if value <= 0:
        raise TimeoutError("acquisition work deadline expired")
    return value

def source_identity(expected):
    raw = (HERE / "SOURCE_MANIFEST.json").read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError("source manifest differs")
    manifest = json.loads(raw)
    for name, row in manifest["files"].items():
        path = HERE / name
        if path.is_symlink() or not path.resolve().is_relative_to(HERE):
            raise ValueError("unsafe source member")
        data = path.read_bytes()
        if len(data) != row["bytes"] or sha256(data).hexdigest() != row["sha256"]:
            raise ValueError("published acquisition source differs")
    return manifest, raw

def run_stage(root, label, argv, job, environment, roots, io, observe, same):
    started = time.monotonic()
    record = {"label": label, "argv": argv, "runtime_job": job,
              "spawn_attempts": 0, "spawn_succeeded": False}
    io.write_json(root / (label + ".INTENT.json"), record)
    process, streams, error, final_errors = None, {}, None, []
    try:
        for name in ("stdout", "stderr"):
            streams[name] = (root / (label + "." + name + ".bin")).open("xb", buffering=0)
        same(job, observe(os.environ))
        same(job, observe(environment))
        io.inventory(roots)
        remaining()
        record["spawn_attempts"] = 1
        process = subprocess.Popen(
            argv, stdin=subprocess.DEVNULL, stdout=streams["stdout"],
            stderr=streams["stderr"], env=environment, start_new_session=True)
        record.update(spawn_succeeded=True, pid=process.pid)
        while process.poll() is None:
            remaining()
            io.inventory(roots)
            try:
                process.wait(timeout=min(.5, remaining()))
            except subprocess.TimeoutExpired:
                pass
        record["returncode"] = process.returncode
    except BaseException as exc:
        error = exc
        record["error"] = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
                record["returncode"] = process.wait(timeout=5)
            except BaseException as exc:
                final_errors.append({"phase": "own_child_termination",
                                     "type": type(exc).__name__, "message": str(exc)})
        for name, stream in streams.items():
            for phase, action in (("fsync", lambda s=stream: os.fsync(s.fileno())),
                                  ("close", lambda s=stream: s.close())):
                try:
                    action()
                except BaseException as exc:
                    final_errors.append({"phase": name + "_" + phase,
                                         "type": type(exc).__name__, "message": str(exc)})
        for name in ("stdout", "stderr"):
            try:
                path = root / (label + "." + name + ".bin")
                record[name] = io.digest_file(path) if path.exists() else None
            except BaseException as exc:
                final_errors.append({"phase": name + "_identity",
                                     "type": type(exc).__name__, "message": str(exc)})
        record["finalization_errors"] = list(final_errors)
        record["wall_seconds_before_return_record"] = time.monotonic() - started
        try:
            io.write_json(root / (label + ".RETURNED.json"), record)
        except BaseException as exc:
            final_errors.append({"phase": "return_record",
                                 "type": type(exc).__name__, "message": str(exc)})
        for row in final_errors:
            print(json.dumps({"stage": label, **row}), file=sys.stderr, flush=True)
    if error is not None:
        raise error
    if record.get("returncode") != 0 or final_errors:
        raise RuntimeError("Git stage or returned-original preservation failed")
    same(job, observe(os.environ))
    io.inventory(roots, stable=True)
    return record

def read_small(root, label, limit=8 << 20):
    path = root / (label + ".stdout.bin")
    if path.stat().st_size > limit:
        raise ValueError("retained Git reply exceeds parse admission")
    return path.read_bytes()

def main(args):
    manifest, raw_manifest = source_identity(args.source_manifest)
    sys.path.insert(0, str(HERE))
    import acquisition_io as io
    import tracked_bytes
    from runtime_job_identity import observe_job, require_same_job
    root = Path(args.output)
    if root != OUTPUT or root.resolve(strict=False) != OUTPUT or REPO.resolve(strict=False) != REPO:
        raise ValueError("only the fixed nonsymlink destination is admitted")
    if os.path.lexists(root) or os.path.lexists(REPO):
        raise ValueError("fixed evidence or repository already exists; no retry")
    root.mkdir(exist_ok=False)
    roots = {"evidence": root, "repository": REPO}
    state = {"schema": "hepta.isolated-git-acquisition.v2", "source_commit": args.commit,
             "source_manifest_sha256": args.source_manifest, "repository": str(REPO),
             "target_commit": COMMIT, "target_tree": TREE, "url": URL,
             "work_completed": False, "retry_count": 0,
             "hepta_imports": 0, "z3_imports": 0, "solver_checks": 0, "hia_native_calls": 0,
             "existing_repository_mutations": 0, "credentials_inspected_or_copied": False}
    job, error, errors, archive = None, None, [], None
    try:
        if len(args.commit) != 40 or any(c not in "0123456789abcdef" for c in args.commit):
            raise ValueError("root must supply actual source publication commit")
        job = observe_job(os.environ)
        io.write_json(root / "RUNTIME_JOB_BEFORE.json", job)
        blocked = sorted(name for name in os.environ if name in CONFINED_ENV or name in TRACE_ENV)
        if blocked:
            raise ValueError("repository-relocating or trace environment names are present: " + ",".join(blocked))
        if (str(Path(sys.executable).resolve()) != BASE_PYTHON
                or io.digest_file(BASE_PYTHON)["sha256"] != BASE_SHA
                or platform.python_version() != "3.14.4"
                or platform.python_implementation() != "CPython"
                or platform.system() != "Linux"
                or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode):
            raise ValueError("base Python or invocation identity differs")
        if os.getpriority(os.PRIO_PROCESS, 0) != 15:
            raise ValueError("normal host request must use nice 15")
        if shutil.disk_usage(root).free < 1 << 30:
            raise ValueError("less than 1 GiB free before acquisition")
        executable = shutil.which("git")
        if executable is None:
            raise ValueError("normal Git executable unavailable")
        git = Path(executable).resolve(strict=True)
        git_identity = io.digest_file(git)
        io.write_json(root / "ADMISSION.json", {
            **state, "runtime_job": job, "git_executable": str(git),
            "git_identity": git_identity, "base_python_sha256": BASE_SHA,
            "actual_free_bytes": shutil.disk_usage(root).free,
            "requested_host_limits": {"timeout_seconds": 1860, "cpu_quota_percent": 100,
                                      "memory_max_bytes": 1 << 30, "nice": 15},
            "actual_process_rlimits": {name: list(resource.getrlimit(getattr(resource, name)))
                for name in ("RLIMIT_AS", "RLIMIT_CPU", "RLIMIT_FSIZE", "RLIMIT_NOFILE", "RLIMIT_CORE")},
            "normal_system_credential_helpers_disabled": False,
            "configuration_or_credential_values_read": False})
        for name in manifest["files"]:
            io.write_bytes(root / "source" / name, (HERE / name).read_bytes())
        io.write_bytes(root / "source" / "SOURCE_MANIFEST.json", raw_manifest)
        REPO.mkdir(exist_ok=False)
        environment = dict(os.environ)
        environment.update(GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0",
                           GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1",
                           GIT_TRACE_REDACT="1")
        common = [str(git), "--no-pager", "--no-optional-locks",
                  "--git-dir=" + str(REPO / ".git"), "--work-tree=" + str(REPO),
                  "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false",
                  "-c", "core.bare=false", "-c", "core.autocrlf=false",
                  "-c", "core.attributesFile=/dev/null", "-c", "gc.auto=0",
                  "-c", "maintenance.auto=false", "-c", "submodule.recurse=false",
                  "-c", "fetch.writeCommitGraph=false",
                  "-c", "protocol.allow=never", "-c", "protocol.https.allow=always",
                  "-c", "http.followRedirects=false"]
        def stage(label, command):
            return run_stage(root, label, common + command, job, environment,
                             roots, io, observe_job, require_same_job)
        stage("01_git_version", ["--version"])
        stage("02_init", ["init", "--template=", str(REPO)])
        gitdir = REPO / ".git"
        if gitdir.is_symlink() or not gitdir.is_dir() or gitdir.resolve() != gitdir:
            raise ValueError("new Git directory is not confined")
        stage("03_fetch", ["fetch", "--no-tags", "--depth=1", "--no-recurse-submodules", URL, COMMIT])
        stage("04_checkout", ["checkout", "--detach", COMMIT])
        stage("05_commit", ["cat-file", "commit", COMMIT])
        commit_raw = read_small(root, "05_commit", 1 << 20)
        if (sha1(b"commit " + str(len(commit_raw)).encode() + b"\0" + commit_raw).hexdigest() != COMMIT
                or commit_raw.splitlines()[0] != ("tree " + TREE).encode()):
            raise ValueError("fetched commit raw identity differs")
        stage("06_head", ["rev-parse", "--verify", "HEAD"])
        if read_small(root, "06_head", 128) != (COMMIT + "\n").encode():
            raise ValueError("detached HEAD differs")
        stage("07_tree", ["rev-parse", "HEAD^{tree}"])
        if read_small(root, "07_tree", 128) != (TREE + "\n").encode():
            raise ValueError("checkout tree identity differs")
        stage("08_ls_tree", ["ls-tree", "-r", "-z", "--full-tree", "HEAD"])
        io.write_json(root / "TRACKED_VERIFICATION_INTENT.json", {
            "tree": TREE, "files": 4515, "bytes": 133077868})
        verified = tracked_bytes.verify(REPO, read_small(root, "08_ls_tree"), remaining)
        io.write_json(root / "TRACKED_BYTE_MANIFEST.json", verified)
        expected_base = json.loads((HERE / "BASE_SOURCE_IDENTITIES.json").read_bytes())
        base = tracked_bytes.base_sources(verified["files"], expected_base["files"])
        io.write_json(root / "HIA_BASE_SOURCE_CHECK.json", {"passed": True, "files": base})
        stage("09_status", ["status", "--porcelain=v1", "-z", "--untracked-files=all", "--ignore-submodules=none"])
        status_bytes = read_small(root, "09_status")
        io.write_json(root / "STATUS_VALIDATION.json", {
            "bytes": len(status_bytes), "sha256": sha256(status_bytes).hexdigest(),
            "empty": not status_bytes})
        if status_bytes:
            raise ValueError("new worktree is not clean")
        if io.digest_file(git) != git_identity:
            raise ValueError("Git executable changed during acquisition")
        state.update(work_completed=True, tracked_files=verified["tracked_files"],
                     tracked_bytes=verified["tracked_bytes"], empty_status=True,
                     git_executable=str(git), git_identity=git_identity)
        io.write_json(root / "RESULT.json", state)
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
        state["error"] = error
    finally:
        def after():
            current = observe_job(os.environ)
            io.write_json(root / "RUNTIME_JOB_AFTER.json", current)
            require_same_job(job, current)
            if io.digest_file(BASE_PYTHON)["sha256"] != BASE_SHA:
                raise ValueError("base interpreter changed")
        for label, action in (
            ("runtime_job_after", after),
            ("failure", lambda: io.write_json(root / "FAILURE.json", error) if error else None),
            ("execution", lambda: io.write_json(root / "EXECUTION.json", {
                **state, "error": error, "finalization_errors": list(errors),
                "wall_seconds_before_archive": time.monotonic() - ENTERED})),
            ("manifest", lambda: io.write_json(root / "FILE_MANIFEST.json", {
                **io.inventory(roots, hashes=True, stable=True), "finalization_errors": list(errors)}))):
            try:
                action()
            except BaseException as exc:
                row = {"phase": label, "type": type(exc).__name__, "message": str(exc)}
                errors.append(row)
                print(json.dumps(row), file=sys.stderr, flush=True)
        try:
            archive = io.archive(roots, TASK / "first_acquisition_v2.original.zip")
        except BaseException as exc:
            row = {"phase": "archive", "type": type(exc).__name__, "message": str(exc)}
            errors.append(row)
            print(json.dumps(row), file=sys.stderr, flush=True)
        passed = state["work_completed"] and error is None and not errors
        receipt = {"passed": bool(passed), "execution": state, "error": error,
                   "finalization_errors": list(errors), "archive": archive,
                   "wall_seconds_before_receipt": time.monotonic() - ENTERED,
                   "scientific_qualification_or_overlay_authorized": False}
        try:
            io.write_json(TASK / "first_acquisition_v2.receipt.json", receipt)
        except BaseException as exc:
            row = {"phase": "receipt", "type": type(exc).__name__, "message": str(exc)}
            errors.append(row)
            print(json.dumps(row), file=sys.stderr, flush=True)
        print(json.dumps({"passed": bool(passed and not errors), "repository": str(REPO),
                          "output": str(root), "archive": archive,
                          "finalization_errors": errors}), flush=True)
    return 0 if state["work_completed"] and error is None and not errors else 1

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("commit", "source-manifest", "output"):
        parser.add_argument("--" + key, required=True)
    raise SystemExit(main(parser.parse_args()))
