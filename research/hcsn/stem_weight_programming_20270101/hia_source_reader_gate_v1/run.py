#!/usr/bin/env python3
"""Run the frozen source and parser groups once on an actual full Git checkout."""

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import time
import traceback


def identity(raw):
    return {
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "git_blob": hashlib.sha1(
            b"blob " + str(len(raw)).encode() + b"\0" + raw
        ).hexdigest(),
    }


def write_json(path, value):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def git(root, *arguments):
    result = subprocess.run(
        ["git", *arguments], cwd=root, capture_output=True, check=False
    )
    if result.returncode:
        raise RuntimeError(
            f"git {arguments!r} failed: {result.stderr.decode(errors='replace')}"
        )
    return result.stdout


def snapshot(root, output, label):
    index = git(root, "ls-files", "--stage", "-z")
    rows = []
    for entry in index.split(b"\0"):
        if not entry:
            continue
        header, name = entry.split(b"\t", 1)
        mode, indexed_blob, stage = header.decode("ascii").split()
        if stage != "0" or mode not in ("100644", "100755", "120000"):
            raise RuntimeError("unsupported staged entry or unresolved checkout input")
        relative = name.decode("utf-8")
        path = root / relative
        if mode == "120000":
            if not path.is_symlink():
                raise RuntimeError(f"missing tracked symlink: {relative}")
            raw = os.fsencode(os.readlink(path))
        else:
            if not path.is_file() or path.is_symlink():
                raise RuntimeError(f"missing tracked file: {relative}")
            raw = path.read_bytes()
        rows.append(
            {
                "path": relative,
                "mode": mode,
                "indexed_blob": indexed_blob,
                **identity(raw),
            }
        )
    document = {
        "head": git(root, "rev-parse", "HEAD").decode().strip(),
        "tree": git(root, "rev-parse", "HEAD^{tree}").decode().strip(),
        "tracked_files": len(rows),
        "tracked_bytes": sum(row["bytes"] for row in rows),
        "files": rows,
    }
    raw = (json.dumps(document, ensure_ascii=False, sort_keys=True) + "\n").encode()
    compressed = gzip.compress(raw, mtime=0)
    (output / f"{label}.tracked.json.gz").write_bytes(compressed)
    status = git(root, "status", "--porcelain=v1", "--untracked-files=all")
    (output / f"{label}.status.txt").write_bytes(status)
    return {
        "head": document["head"],
        "tree": document["tree"],
        "tracked_files": document["tracked_files"],
        "tracked_bytes": document["tracked_bytes"],
        "manifest": identity(raw),
        "compressed_manifest": identity(compressed),
        "status": identity(status),
        "clean": not status
        and all(row["git_blob"] == row["indexed_blob"] for row in rows),
    }


def run_group(root, output, group, environment):
    directory = output / group["name"]
    directory.mkdir()
    command = group["command"]
    write_json(
        directory / "COMMAND.json",
        {"argv": command, "cwd": str(root), "expected_tests": group["expected_tests"]},
    )
    started = time.monotonic_ns()
    with (directory / "stdout.txt").open("xb") as stdout:
        with (directory / "stderr.txt").open("xb") as stderr:
            result = subprocess.run(
                command,
                cwd=root,
                env=environment,
                stdout=stdout,
                stderr=stderr,
                check=False,
            )
    elapsed = time.monotonic_ns() - started
    raw_out = (directory / "stdout.txt").read_bytes()
    raw_err = (directory / "stderr.txt").read_bytes()
    text = raw_err.decode("utf-8", errors="replace")
    summaries = re.findall(r"(?m)^Ran (\d+) tests? in [^\r\n]+$", text)
    cases = []
    active = None
    for line in text.splitlines():
        match = re.match(r"^(test\S+ \([^\r\n]+?\))", line)
        if match:
            active = match.group(1)
        status = re.search(
            r" \.\.\. (ok|FAIL|ERROR|skipped.*|expected failure|unexpected success)$",
            line,
        )
        if active and status is None:
            status = re.fullmatch(
                r"(ok|FAIL|ERROR|skipped.*|expected failure|unexpected success)", line
            )
        if active and status:
            cases.append({"test": active, "status": status.group(1)})
            active = None
    expected = group["expected_tests"]
    count = int(summaries[0]) if len(summaries) == 1 else None
    passed = (
        result.returncode == 0
        and count == expected
        and len(cases) == expected
        and len({case["test"] for case in cases}) == expected
        and all(case["status"] == "ok" for case in cases)
        and re.search(r"(?m)^OK\r?$", text) is not None
        and re.search(r"(?m)^(FAILED|OK \()", text) is None
    )
    record = {
        "name": group["name"],
        "argv": command,
        "expected_tests": expected,
        "exit_code": result.returncode,
        "elapsed_ns": elapsed,
        "tests_run": count,
        "reported_cases": cases,
        "passed": passed,
        "stdout": identity(raw_out),
        "stderr": identity(raw_err),
        "verification": "Exact unittest summary, unique verbose cases, all ok, exit zero",
    }
    write_json(directory / "RESULT.json", record)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--expected-head", required=True)
    args = parser.parse_args()
    root = Path.cwd().resolve()
    output = args.output.resolve()
    if output == root or root in output.parents:
        raise RuntimeError("evidence directory must be outside the checkout")
    output.mkdir(parents=True, exist_ok=False)
    record = {
        "schema": "hepta.hia.source-reader.hosted.v1",
        "passed": False,
        "groups": [],
        "tests_requested": 86,
        "native_compilation_scheduled": False,
        "native_library_execution_scheduled": False,
        "source_qualification_only": True,
        "full_native_qualification": False,
    }
    try:
        if sys.flags.optimize or sys.version_info < (3, 12):
            raise RuntimeError(
                "Python 3.12 or newer with active assertions is required"
            )
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
        pull = event["pull_request"]
        if (
            os.environ.get("GITHUB_EVENT_NAME") != "pull_request"
            or event.get("action") != "synchronize"
            or event.get("number") != 8951
            or event.get("before") != "703718b8808df99c9e36f888d806ea12d1e6aa20"
            or os.environ.get("GITHUB_RUN_ATTEMPT") != "1"
            or pull["head"]["repo"]["full_name"] != os.environ["GITHUB_REPOSITORY"]
            or pull["head"]["sha"] != args.expected_head
        ):
            raise RuntimeError("event is not the frozen first source qualification")
        record["event"] = {
            "number": event["number"],
            "action": event["action"],
            "before": event["before"],
            "head": pull["head"]["sha"],
            "run_id": os.environ["GITHUB_RUN_ID"],
            "run_attempt": 1,
            "repository": os.environ["GITHUB_REPOSITORY"],
        }
        record["python"] = {
            "executable": sys.executable,
            "version": sys.version,
            "platform": platform.platform(),
            "executable_identity": identity(
                Path(sys.executable).resolve().read_bytes()
            ),
        }
        git_executable = shutil.which("git")
        if git_executable is None:
            raise RuntimeError("Git is required")
        record["git"] = {
            "version": git(root, "--version").decode().strip(),
            "executable": git_executable,
            "executable_identity": identity(
                Path(git_executable).resolve().read_bytes()
            ),
        }
        record["runner_image"] = {
            key: os.environ.get(key)
            for key in ("ImageOS", "ImageVersion", "RUNNER_OS", "RUNNER_ARCH")
        }
        plan_path = Path(__file__).with_name("PROTOCOL.json")
        raw_plan = plan_path.read_bytes()
        plan = json.loads(raw_plan)
        record["protocol"] = identity(raw_plan)
        if plan["schema"] != "hepta.hia.source-reader.protocol.v1":
            raise RuntimeError("unexpected protocol schema")
        if [group["name"] for group in plan["groups"]] != [
            "source_controls",
            "reader_parser",
        ]:
            raise RuntimeError("unexpected test groups")
        if [group["expected_tests"] for group in plan["groups"]] != [81, 5]:
            raise RuntimeError("unexpected test counts")
        lock_path = root / plan["source_lock"]["path"]
        raw_lock = lock_path.read_bytes()
        if identity(raw_lock) != plan["source_lock"]["identity"]:
            raise RuntimeError("source-control dependency lock changed")
        record["source_lock"] = identity(raw_lock)
        (output / "PROTOCOL.json").write_bytes(raw_plan)
        (output / "SOURCE_LOCK.json").write_bytes(raw_lock)
        lock = json.loads(raw_lock)
        if lock["schema"] != "hepta.hia.source-reader.input-lock.v1":
            raise RuntimeError("unexpected input lock schema")
        if lock["source_commit"] != "47054355a2590f50ec247c13a787afa886d7c58c":
            raise RuntimeError("unexpected science input basis")
        inputs = lock["inputs"]
        if not inputs or len(inputs) != plan["source_lock"]["input_count"]:
            raise RuntimeError("source-control input count changed")
        if len({item["path"] for item in inputs}) != len(inputs):
            raise RuntimeError("repeated source-control input")
        for item in inputs:
            relative = item["path"]
            parsed = Path(relative)
            if (
                parsed.is_absolute()
                or ".." in parsed.parts
                or parsed.as_posix() != relative
            ):
                raise RuntimeError("invalid locked source path")
            path = root / relative
            expected = {key: item[key] for key in ("bytes", "sha256", "git_blob")}
            if path.is_symlink() or identity(path.read_bytes()) != expected:
                raise RuntimeError(f"source input changed: {relative}")
        record["verified_input_count"] = len(inputs)
        raw_wrapper = Path(__file__).with_name("WRAPPER_FREEZE.json").read_bytes()
        wrapper = json.loads(raw_wrapper)
        if wrapper["schema"] != "hepta.hia.source-reader.wrapper-freeze.v1":
            raise RuntimeError("unexpected wrapper freeze schema")
        prefix = Path(__file__).resolve().parent.relative_to(root).as_posix()
        expected_paths = {
            f"{prefix}/{name}"
            for name in ("run.py", "PROTOCOL.json", "SOURCE_LOCK.json", "README.md")
        } | {".github/workflows/hia-current-source-reader-qualification.yml"}
        if (
            len(wrapper["files"]) != 5
            or {item["path"] for item in wrapper["files"]} != expected_paths
        ):
            raise RuntimeError("wrapper input roster changed")
        for item in wrapper["files"]:
            path = root / item["path"]
            expected = {key: item[key] for key in ("bytes", "sha256", "git_blob")}
            if path.is_symlink() or identity(path.read_bytes()) != expected:
                raise RuntimeError(f"wrapper input changed: {item['path']}")
        record["wrapper_freeze"] = identity(raw_wrapper)
        (output / "WRAPPER_FREEZE.json").write_bytes(raw_wrapper)
        record["before"] = snapshot(root, output, "before")
        if (
            record["before"]["head"] != args.expected_head
            or not record["before"]["clean"]
        ):
            raise RuntimeError("checkout does not match the clean requested head")
        environment = os.environ.copy()
        if environment.get("PYTHONOPTIMIZE"):
            raise RuntimeError("optimized Python would disable source assertions")
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        environment["PYTHONPATH"] = os.pathsep.join(
            (str(root / "hia"), str(root / "hia/tests"))
        )
        record["environment"] = {
            key: environment[key] for key in ("PYTHONDONTWRITEBYTECODE", "PYTHONPATH")
        }
        for group in plan["groups"]:
            record["groups"].append(run_group(root, output, group, environment))
        record["passed"] = all(group["passed"] for group in record["groups"])
    except Exception:
        record["error"] = traceback.format_exc()
        (output / "ERROR.txt").write_text(record["error"], encoding="utf-8")
    finally:
        try:
            record["after"] = snapshot(root, output, "after")
            (output / "worktree.diff").write_bytes(
                git(root, "diff", "--binary", "HEAD")
            )
            same = (
                "before" in record
                and record["before"] == record["after"]
                and record["after"]["clean"]
            )
            record["source_unchanged"] = same
            record["passed"] = record["passed"] and same and len(record["groups"]) == 2
        except Exception:
            record["after_error"] = traceback.format_exc()
            record["passed"] = False
        write_json(output / "RESULT.json", record)
        inventory = [
            {"path": path.relative_to(output).as_posix(), **identity(path.read_bytes())}
            for path in sorted(output.rglob("*"))
            if path.is_file()
        ]
        write_json(output / "ARTIFACTS.json", inventory)
    print(
        json.dumps(
            {
                "passed": record["passed"],
                "head": args.expected_head,
                "groups": [
                    {
                        key: group[key]
                        for key in ("name", "exit_code", "tests_run", "passed")
                    }
                    for group in record["groups"]
                ],
                "source_unchanged": record.get("source_unchanged", False),
            }
        )
    )
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
