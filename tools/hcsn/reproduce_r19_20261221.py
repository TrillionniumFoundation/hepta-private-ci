"""Replay pinned R19 evidence in a fresh external directory; retain failed gates.

POSIX profile: the historical audits use resource, and wait4 meters each child.
Git may fetch missing objects from the configured origin; no branch is checked out.
"""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tarfile
import time


SOURCE_COMMIT = "95db28a351a65fe6b274d38c3eac8ad2213c71f8"
BASE_COMMIT = "b25601c9bae257ffb651c8f9354fc380d8333f38"
COMPONENTS = {
    "continuous": "tools/hcsn/continuous_task_r19_20261101",
    "unknown": "experiments/hcsn_unknown_generator_r19_20261101",
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def git(repository, *arguments):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    result = subprocess.run(["git", "-C", str(repository), *arguments],
                            capture_output=True, env=env, check=False)
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors="replace").strip())
    return result.stdout


def archive(repository, commit, paths):
    # These are full fixed commit IDs, never branch names or caller-supplied refs.
    try:
        git(repository, "cat-file", "-e", commit + "^{commit}")
    except RuntimeError:
        git(repository, "fetch", "--no-tags", "--depth=1", "--filter=blob:none",
            "origin", commit)
    raw = git(repository, "archive", "--format=tar", commit, "--", *paths)
    if len(raw) > 32 * 1024**2:
        raise ValueError("pinned source archive exceeds 32 MiB")
    result = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as bundle:
        for member in bundle:
            name = PurePosixPath(member.name)
            if name.is_absolute() or ".." in name.parts or "\\" in member.name:
                raise ValueError("unsafe Git archive path")
            if member.isdir():
                continue
            if not member.isfile() or member.name in result:
                raise ValueError("non-regular or duplicate Git source")
            if not any(member.name == p or member.name.startswith(p + "/") for p in paths):
                raise ValueError("unexpected Git archive member")
            stream = bundle.extractfile(member)
            if stream is None:
                raise ValueError("missing Git archive member")
            data = stream.read()
            if len(data) != member.size:
                raise ValueError("truncated Git archive member")
            result[member.name] = data
    return result


def prepare(repository, source, mode):
    component = COMPONENTS[mode]
    files = archive(repository, SOURCE_COMMIT, [component])
    freeze = json.loads(files[component + "/SOURCE_FREEZE.json"])
    if mode == "continuous":
        identities = json.loads(files[component + "/INPUT_IDENTITIES.json"])
        if identities["commit"] != BASE_COMMIT or freeze["base_commit"] != BASE_COMMIT:
            raise ValueError("unexpected historical baseline")
        expected = {x["path"]: x for x in identities["files"]}
        frozen = {component + "/" + x["path"]: x["sha256"] for x in freeze["files"]}
    else:
        identities = json.loads(files[component + "/DEPENDENCY_IDENTITIES.json"])
        if identities["baseline_commit"] != BASE_COMMIT or freeze["baseline_commit"] != BASE_COMMIT:
            raise ValueError("unexpected historical baseline")
        expected = {"experiments/hcsn_unknown_generator_r18_20261101/" + name:
                    {"git_blob": item["git_blob_sha"], "sha256": item["sha256"]}
                    for name, item in identities["exact_dependencies"].items()}
        frozen = {}
        for name, digest in freeze["files"].items():
            # Only the exact sibling names retained by this fixed source are admitted.
            if name.startswith("../hcsn_unknown_generator_r18_20261101/"):
                path = "experiments/" + name[3:]
            elif "/" not in name and name not in (".", ".."):
                path = component + "/" + name
            else:
                raise ValueError("unsupported frozen source path")
            frozen[path] = digest
    dependencies = archive(repository, BASE_COMMIT, list(expected))
    if set(dependencies) != set(expected):
        raise ValueError("historical dependency set mismatch")
    verified = []
    for name, data in dependencies.items():
        identity = expected[name]
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        if blob != identity["git_blob"] or len(data) != identity.get("size", len(data)):
            raise ValueError("historical Git blob mismatch: " + name)
        if "sha256" in identity and sha256(data) != identity["sha256"]:
            raise ValueError("historical SHA256 mismatch: " + name)
        verified.append(dict(path=name, git_blob=blob, sha256=sha256(data), bytes=len(data)))
    files.update(dependencies)
    for name, digest in frozen.items():
        if name not in files or sha256(files[name]) != digest:
            raise ValueError("frozen source mismatch: " + name)
    for name, data in files.items():
        target = source / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(data)
    return dict(source_commit=SOURCE_COMMIT, baseline_commit=BASE_COMMIT,
                component=component, source_files=len(files), frozen_files=len(frozen),
                verified_dependencies=verified)


def run_command(arguments, source, output, label):
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
               MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1",
               PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(source))
    started = time.perf_counter()
    with (output / (label + ".stdout")).open("xb") as stdout:
        with (output / (label + ".stderr")).open("xb") as stderr:
            child = subprocess.Popen(arguments, cwd=source, env=env,
                                     stdout=stdout, stderr=stderr)
            _, status, usage = os.wait4(child.pid, 0)
            child.returncode = os.waitstatus_to_exitcode(status)
    return dict(label=label, argv=arguments, returncode=child.returncode,
                wall_seconds=time.perf_counter() - started,
                user_cpu_seconds=usage.ru_utime, system_cpu_seconds=usage.ru_stime,
                maximum_rss_native_units=usage.ru_maxrss,
                maximum_rss_unit="bytes" if sys.platform == "darwin" else "KiB")


def replay(args, source, output, receipt):
    component = COMPONENTS[args.mode]
    commands = receipt["commands"]
    if args.mode == "continuous":
        result_path = output / "CONFIRMATION.json"
        commands.append(run_command([args.python, "-m", component.replace("/", ".") + ".audit",
                                     "--mode", "confirmation", "--out", str(result_path)],
                                    source, output, "confirmation"))
        if not result_path.is_file():
            raise RuntimeError("original audit did not produce its result; inspect stderr")
        result = json.loads(result_path.read_bytes())
        expected_exit = 0 if result["passed"] else 1
        if commands[-1]["returncode"] != expected_exit or len(result["records"]) != 156:
            raise RuntimeError("original confirmation protocol or exit mismatch")
        receipt.update(replay_completed=True, scientific_gate_passed=result["passed"],
                       records=len(result["records"]), result_sha256=sha256(result_path.read_bytes()),
                       maximum_scaled_error=max(x["maximum_scaled_error"] for x in result["records"]))
        return commands[-1]["returncode"]
    for label, arguments in [
        ("restore", [args.python, str(source / component / "restore_evidence.py")]),
        ("reference", [args.python, "-m", component.replace("/", ".") + ".audit_reference"]),
        ("statistics", [args.python, "-m", component.replace("/", ".") + ".audit_statistics"]),
    ]:
        commands.append(run_command(arguments, source, output, label))
        if commands[-1]["returncode"] != 0:
            raise RuntimeError("original " + label + " audit failed; inspect retained stderr")
    reference = json.loads((output / "reference.stdout").read_bytes())
    statistics = json.loads((output / "statistics.stdout").read_bytes())
    if reference.get("raw_owner_prediction_checks") != 22528 or statistics.get("numerical_statistic_checks") != 136:
        raise RuntimeError("incomplete retained-raw audit coverage")
    acceptance = json.loads((source / component / "ACCEPTANCE.json").read_bytes())
    receipt.update(replay_completed=True, archival_audits_passed=True,
                   scientific_gate_passed=acceptance["unseen_family_gate"],
                   reference=reference, statistics=statistics, original_acceptance=acceptance)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=COMPONENTS, required=True)
    parser.add_argument("--destination", type=Path, required=True,
                        help="new external directory; existing paths are never overwritten")
    parser.add_argument("--repository", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--python", default=sys.executable)
    args = parser.parse_args()
    if not hasattr(os, "wait4"):
        parser.error("the retained scientific audit requires a POSIX runtime")
    destination = args.destination.expanduser().absolute()
    repository = args.repository.resolve()
    if destination.resolve().is_relative_to(repository):
        parser.error("destination must be outside the source repository")
    destination.mkdir(parents=True, exist_ok=False)
    source, output = destination / "source", destination / "output"
    source.mkdir()
    output.mkdir()
    receipt = dict(schema="hepta.hcsn.r19.isolated-replay.v1", mode=args.mode,
                   replay_completed=False, scientific_gate_passed=None,
                   commands=[], new_training=False, new_independent_samples=False,
                   all_blockers_closed=False, production_activation=False)
    started = time.perf_counter()
    exit_code = 2
    try:
        receipt["preparation"] = prepare(repository, source, args.mode)
        receipt["setup_wall_seconds"] = time.perf_counter() - started
        exit_code = replay(args, source, output, receipt)
    except Exception as error:
        receipt["error"] = str(error)
    receipt["runner_wall_seconds"] = time.perf_counter() - started
    receipt["replayed_command_cpu_seconds"] = sum(
        x["user_cpu_seconds"] + x["system_cpu_seconds"] for x in receipt["commands"])
    receipt["runner_exit_code"] = exit_code
    with (output / "REPLAY_RECEIPT.json").open("x") as stream:
        json.dump(receipt, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(receipt, indent=2, allow_nan=False))
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
