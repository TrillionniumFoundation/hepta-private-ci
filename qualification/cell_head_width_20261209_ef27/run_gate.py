"""Run 54 engineering contracts from a checkout or verified source projection.

Uses the original hepta_ci_exec bounded executor and result counter. Its full CI
run() requires a clean Git checkout and explicit CI identities, so it is not used
to pretend that a cloud source projection is a checkout. No package installation
or downloading is performed here.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback


ROOT = Path(__file__).resolve().parents[2]
MODULES = (
    "hepta_pred1.test_models",
    "hepta_cells.test_dependency_integration",
    "test_hepta_cells_population_plan",
    "test_hepta_cells_population_owner",
    "hepta_cells.test_head_width",
)
MINIMUM_TESTS = 54


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def projection_tree(files):
    tree = {}
    for item in files:
        parts = Path(item["path"]).parts
        node = tree
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = (item["mode"], item["git_blob_sha1"])

    def encode(node):
        entries = []
        for name, value in node.items():
            is_tree = isinstance(value, dict)
            mode, oid = ("40000", encode(value)) if is_tree else value
            order = name.encode() + (b"/" if is_tree else b"")
            entry = mode.encode() + b" " + name.encode() + b"\0" + bytes.fromhex(oid)
            entries.append((order, entry))
        data = b"".join(entry for _, entry in sorted(entries))
        return hashlib.sha1(b"tree " + str(len(data)).encode() + b"\0" + data).hexdigest()

    return encode(tree)


def source_identity():
    projection_path = ROOT / "SOURCE_PROJECTION.json"
    projection = json.loads(projection_path.read_text()) if projection_path.exists() else None
    if projection:
        paths = [ROOT / item["path"] for item in projection["files"]]
    else:
        paths = sorted(
            set((ROOT / "scripts/hepta_cells").glob("*.py"))
            | set((ROOT / "scripts/hepta_pred1").glob("*.py"))
            | {
                ROOT / "scripts/test_hepta_cells_population_plan.py",
                ROOT / "scripts/test_hepta_cells_population_owner.py",
                ROOT / "scripts/hepta_ci_exec.py",
                ROOT / "scripts/hepta_cells/requirements.txt",
                ROOT / "scripts/hepta_cells/fixtures/head_width_legacy_3ade.json.gz",
                Path(__file__).resolve(),
            }
        )
    files = []
    for path in paths:
        if not path.resolve().is_relative_to(ROOT) or path.is_symlink() or not path.is_file():
            raise ValueError("source path is outside the projection")
        data = path.read_bytes()
        name = path.relative_to(ROOT).as_posix()
        mode = "100755" if path.stat().st_mode & 0o111 else "100644"
        files.append(dict(path=name, mode=mode, bytes=len(data),
                          sha256=hashlib.sha256(data).hexdigest(), git_blob_sha1=git_blob(data)))
    files.sort(key=lambda item: item["path"])
    observed_tree = projection_tree(files)
    identity = dict(
        source_control_commit=None, source_control_tree=None, source_control_dirty=None,
        source_projection_commit=None, source_projection_tree=observed_tree,
        source_projection_dirty=None, files=files,
    )
    # A containing unrelated repository must not lend its HEAD to a projection.
    if (ROOT / ".git").exists():
        def git(*args):
            return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()
        if Path(git("rev-parse", "--show-toplevel")).resolve() != ROOT:
            raise ValueError("Git toplevel is not the source root")
        identity.update(source_control_commit=git("rev-parse", "HEAD"),
                        source_control_tree=git("rev-parse", "HEAD^{tree}"),
                        source_control_dirty=bool(git("status", "--porcelain", "--untracked-files=normal")))
    if projection:
        expected = sorted(
            [{key: item[key] for key in ("path", "mode", "bytes", "sha256", "git_blob_sha1")}
             for item in projection["files"]], key=lambda item: item["path"])
        if files != expected or observed_tree != projection["source_projection_tree"]:
            raise ValueError("source projection bytes differ from the frozen manifest")
        dirty = any(item["git_blob_sha1"] != item.get("base_git_blob_sha1")
                    or item["mode"] != item.get("base_mode")
                    for item in projection["files"])
        if dirty != projection["source_projection_dirty"]:
            raise ValueError("projection dirty status differs from the base comparison")
        identity.update(
            source_projection_commit=projection["source_projection_commit"],
            source_projection_commit_role="base of partial projection; not a tested checkout commit",
            source_projection_dirty=dirty,
            source_projection_manifest_sha256=hashlib.sha256(projection_path.read_bytes()).hexdigest(),
            candidate_files=projection["candidate_files"],
        )
    return identity


def write_record(path, value):
    pending = path.with_suffix(path.suffix + ".pending")
    with pending.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    pending.replace(path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout-seconds", type=float, default=90)
    parser.add_argument("--dependency-target", type=Path)
    parser.add_argument("--environment-policy", default="pinned-dependency",
                        choices=("pinned-dependency", "ci-reference", "cross-version-observation"))
    args = parser.parse_args(argv)
    if not 1 <= args.timeout_seconds <= 600:
        parser.error("timeout must be between 1 and 600 seconds")
    output = args.output.resolve()
    dependency_target = args.dependency_target.resolve() if args.dependency_target else None
    if output.is_relative_to(ROOT):
        parser.error("results must be outside the source tree")
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    record = dict(
        schema="hepta.cell.head-width-engineering-result.v1", status="running",
        started_at=datetime.now(timezone.utc).isoformat(), command_dispatched=False,
        minimum_tests=MINIMUM_TESTS, modules=list(MODULES), scientific_sample_count=0,
        environment_policy=args.environment_policy,
        claim="engineering contracts only; no task-benefit, RSI or checkout CI qualification",
        ci_approval_authority=False, merge_authority=False, adoption_authority=False, formal_ci_required=True,
        source_control_commit=None, source_projection_commit=None,
        source_projection_tree=None, source_projection_dirty=None,
    )
    write_record(output / "RESULT.json", record)
    exit_code = 2
    try:
        sys.dont_write_bytecode = True
        os.environ.update(PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
        preflight = dict(python=sys.version, python_executable=sys.executable,
                         python_version=list(sys.version_info[:3]), platform=platform.platform(),
                         required_python=">=3.10", required_numpy="2.3.5", numpy_version=None,
                         ci_reference_python="3.12", environment_policy=args.environment_policy,
                         numpy_file=None, package_installation_attempted=False)
        preflight["dependency_target"] = str(dependency_target) if dependency_target else None
        write_record(output / "PREFLIGHT.json", preflight)
        if dependency_target:
            sys.path.insert(0, str(dependency_target))
        try:
            import numpy
            preflight.update(numpy_version=numpy.__version__, numpy_file=numpy.__file__)
        except Exception as error:
            preflight["numpy_import_error"] = f"{type(error).__name__}: {error}"
        python_supported = sys.version_info[:2] >= (3, 10)
        preflight["pinned_dependency_satisfied"] = python_supported and preflight["numpy_version"] == "2.3.5"
        preflight["ci_reference_environment"] = (
            sys.version_info[:2] == (3, 12) and preflight["numpy_version"] == "2.3.5")
        preflight["compatible"] = {
            "pinned-dependency": preflight["pinned_dependency_satisfied"],
            "ci-reference": preflight["ci_reference_environment"],
            "cross-version-observation": python_supported and preflight["numpy_version"] is not None,
        }[args.environment_policy]
        if dependency_target:
            preflight["isolated_dependency_verified"] = (
                preflight["numpy_version"] == "2.3.5"
                and preflight["numpy_file"] is not None
                and Path(preflight["numpy_file"]).resolve().is_relative_to(dependency_target)
            )
            preflight["compatible"] = preflight["compatible"] and preflight["isolated_dependency_verified"]
        write_record(output / "PREFLIGHT.json", preflight)
        record["environment"] = preflight
        before = source_identity()
        record.update({key: value for key, value in before.items() if key != "files"})
        record["before"] = before
        write_record(output / "INPUT.json", before)
        if not preflight["compatible"]:
            record.update(status="rejected_environment", error="Python/NumPy do not match the selected environment policy")
            return exit_code
        spec = importlib.util.spec_from_file_location("hepta_ci_exec_projection", ROOT / "scripts/hepta_ci_exec.py")
        executor = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(executor)
        command = [sys.executable, "-B", "-m", "unittest", *MODULES, "-v"]
        record.update(command=command, timeout_seconds=args.timeout_seconds,
                      command_attempted=True, command_dispatched=None)
        write_record(output / "RESULT.json", record)
        previous_cwd = Path.cwd()
        previous_pythonpath = os.environ.get("PYTHONPATH")
        previous_evidence = os.environ.get("HEPTA_HEAD_WIDTH_EVIDENCE_ROOT")
        os.environ["PYTHONPATH"] = os.pathsep.join(
            ([str(dependency_target)] if dependency_target else []) + [str(ROOT / "scripts")])
        os.environ["HEPTA_HEAD_WIDTH_EVIDENCE_ROOT"] = str(output)
        try:
            os.chdir(ROOT)
            execution = executor.execute_logged(command, output / "stdout.log", timeout_seconds=args.timeout_seconds)
        finally:
            os.chdir(previous_cwd)
            if previous_evidence is None:
                os.environ.pop("HEPTA_HEAD_WIDTH_EVIDENCE_ROOT", None)
            else:
                os.environ["HEPTA_HEAD_WIDTH_EVIDENCE_ROOT"] = previous_evidence
            if previous_pythonpath is None:
                os.environ.pop("PYTHONPATH", None)
            else:
                os.environ["PYTHONPATH"] = previous_pythonpath
        record.update(execution, command_dispatched=True)
        after = source_identity()
        record["after"] = after
        exit_code = execution["returncode"] if execution["returncode"] >= 0 else 128 - execution["returncode"]
        if execution["timed_out"]:
            exit_code = 124
        elif (execution["output_limit_exceeded"] or execution["observed_failed_tests"]
              or execution["observed_passed_tests"] != MINIMUM_TESTS or after != before):
            exit_code = exit_code or 1
        record["status"] = ("observed_pass" if args.environment_policy == "cross-version-observation"
                            else "passed") if exit_code == 0 else "failed"
    except BaseException as error:
        exit_code = 130 if isinstance(error, KeyboardInterrupt) else 2
        record.update(status="failed", error=f"{type(error).__name__}: {error}")
        (output / "exception.txt").write_text(traceback.format_exc(), encoding="utf-8")
    finally:
        if not (output / "stdout.log").exists():
            (output / "stdout.log").write_text(
                f"No test log; command_dispatched={record['command_dispatched']!r}.\n",
                encoding="utf-8")
        record.update(exit_code=exit_code, elapsed_seconds=time.monotonic() - started,
                      finished_at=datetime.now(timezone.utc).isoformat())
        write_record(output / "RESULT.json", record)
        print(json.dumps(record, sort_keys=True), flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
