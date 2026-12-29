#!/usr/bin/env python3
"""Execute one reviewed real-Rust stage; preserve original failures and source identity."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import time
import xml.etree.ElementTree as ET


def sha(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(part)
    return value.hexdigest()


def retain(path, data):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def snapshot(files):
    return [{"path": row["path"], "sha256": sha(Path(row["path"]))} for row in files]


def link_snapshot(rows):
    return [{"path": row["path"], "target": os.readlink(row["path"]),
             "resolved": str(Path(row["path"]).resolve(strict=True))} for row in rows]


def controls(junit_raw, registered):
    observed = {}
    for case in ET.fromstring(junit_raw).iter("testcase"):
        name = case.attrib.get("name", "")
        for control in registered:
            if name == control or name.endswith("::" + control):
                if control in observed:
                    raise ValueError("duplicate registered control receipt")
                observed[control] = {"time_seconds": float(case.attrib.get("time", 0)),
                    "failed": case.find("failure") is not None or case.find("error") is not None,
                    "skipped": case.find("skipped") is not None}
    return observed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--stage", choices=("tests", "fix", "fmt"), required=True)
    args = parser.parse_args()
    frozen = json.loads(args.freeze.read_text())
    protocol_path = Path(frozen["execution_protocol"]["path"])
    if sha(protocol_path) != frozen["execution_protocol"]["sha256"]:
        raise ValueError("execution protocol differs from reviewed freeze")
    protocol = json.loads(protocol_path.read_text())
    repo = Path(protocol["repo"])
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    if head != frozen["base_commit"]:
        raise ValueError("base HEAD changed before reviewed execution")
    root = Path(protocol["evidence_root"])
    stage = protocol["stages"][args.stage]
    before = snapshot(frozen["source_inputs"])
    expected = [{"path": row["path"], "sha256": row["sha256"]} for row in frozen["source_inputs"]]
    if args.stage != "tests":
        previous = "fix" if args.stage == "fmt" else "tests"
        prior = json.loads((root / protocol["stages"][previous]["directory"] / "command.finish.json").read_text())
        if prior["exit_code"] != 0 or prior.get("exception") is not None:
            raise ValueError("previous stage failed")
        if previous == "tests" and not prior.get("registered_controls_complete"):
            raise ValueError("finite control gate did not complete")
        if args.stage == "fmt":
            expected = prior["source_after"]
    if before != expected:
        raise ValueError("actual source differs from reviewed predecessor")
    for row in frozen["build_inputs"]:
        if sha(Path(row["path"])) != row["sha256"]:
            raise ValueError("build input changed: " + row["path"])
    if link_snapshot(frozen["build_links"]) != frozen["build_links"]:
        raise ValueError("actual Cargo source-directory mapping changed")
    if args.stage == "tests" and Path(protocol["env"]["CARGO_TARGET_DIR"]).exists():
        raise ValueError("reviewed first test stage requires its new isolated target directory")
    if args.stage == "tests":
        junit = Path(protocol["junit"])
        if junit.exists() or junit.is_symlink():
            raise ValueError("reviewed test stage requires a new JUnit receipt")
    destination = root / stage["directory"]
    destination.mkdir()
    if args.stage == "tests":
        (destination / "cases").mkdir()
    env = os.environ.copy()
    env.update(protocol["env"])
    receipt = {"schema": "hepta-provider-recovery-command-v1",
        "stage": args.stage, "argv": stage["argv"], "cwd": str(repo), "env_overrides": protocol["env"],
        "base_commit": head, "tested_source_commit": None,
        "tested_source": "exact frozen base plus working overlay; never backfill a later commit",
        "source_before": before, "freeze_sha256": sha(args.freeze),
        "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "timeout_seconds": stage["timeout_seconds"],
        "consensus_or_release_or_reward_authority": False}
    retain(destination / "command.start.json", receipt)
    child = None
    usage = None
    failure = None
    timed_out = False
    started = time.monotonic_ns()
    with (destination / "stdout.log").open("xb") as out, (destination / "stderr.log").open("xb") as err:
        try:
            child = subprocess.Popen(stage["argv"], cwd=repo, env=env, stdin=subprocess.DEVNULL,
                stdout=out, stderr=err, start_new_session=True)
            while True:
                pid, status, usage = os.wait4(child.pid, os.WNOHANG)
                if pid == child.pid:
                    break
                if time.monotonic_ns()-started >= stage["timeout_seconds"]*1_000_000_000:
                    timed_out = True
                    os.killpg(child.pid, signal.SIGKILL)
                    _, status, usage = os.wait4(child.pid, 0)
                    break
                time.sleep(0.05)
            child.returncode = os.waitstatus_to_exitcode(status)
        except BaseException as error:
            failure = repr(error)
            if child is not None and child.returncode is None:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                    _, status, usage = os.wait4(child.pid, 0)
                    child.returncode = os.waitstatus_to_exitcode(status)
                except (OSError, ChildProcessError) as cleanup:
                    failure += "; cleanup=" + repr(cleanup)
        out.flush()
        err.flush()
        os.fsync(out.fileno())
        os.fsync(err.fileno())
    receipt.update(ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        elapsed_wall_nanoseconds=time.monotonic_ns()-started, child_pid=child.pid if child else None,
        exit_code=child.returncode if child else None, timed_out=timed_out, exception=failure)
    if usage is not None:
        receipt["owned_process_cpu"] = {"user_seconds": usage.ru_utime, "system_seconds": usage.ru_stime,
            "total_seconds": usage.ru_utime+usage.ru_stime,
            "scope": "whole just command and waited descendants, including any compilation"}
    for name in ("stdout", "stderr"):
        path = destination / (name + ".log")
        receipt[name] = {"bytes": path.stat().st_size, "sha256": sha(path)}
    try:
        receipt["source_after"] = snapshot(frozen["source_inputs"])
        receipt["build_after"] = snapshot(frozen["build_inputs"])
        receipt["build_links_after"] = link_snapshot(frozen["build_links"])
        receipt["build_unchanged"] = (
            receipt["build_after"] == [{"path": row["path"], "sha256": row["sha256"]}
                                      for row in frozen["build_inputs"]]
            and receipt["build_links_after"] == frozen["build_links"])
        receipt["source_unchanged"] = before == receipt["source_after"]
        if args.stage == "tests":
            junit = Path(protocol["junit"])
            receipt["registered_controls_complete"] = False
            if junit.is_file():
                junit_raw = junit.read_bytes()
                with (destination / "junit.xml").open("xb") as stream:
                    stream.write(junit_raw)
                    stream.flush()
                    os.fsync(stream.fileno())
                receipt["junit"] = {"path": str(junit), "bytes": len(junit_raw),
                    "sha256": hashlib.sha256(junit_raw).hexdigest()}
                observed = controls(junit_raw, protocol["registered_test_names"])
                receipt["registered_controls"] = observed
                duration = sum(row["time_seconds"] for row in observed.values())
                receipt["registered_control_summed_seconds"] = duration
                receipt["registered_controls_complete"] = (
                    set(observed) == set(protocol["registered_test_names"])
                    and not any(row["failed"] or row["skipped"] for row in observed.values())
                    and duration <= 180)
    except BaseException as error:
        receipt["exception"] = (receipt["exception"] or "") + "; readback=" + repr(error)
    retain(destination / "command.finish.json", receipt)
    print(json.dumps({"stage": args.stage, "exit_code": receipt["exit_code"],
        "registered_controls_complete": receipt.get("registered_controls_complete"),
        "source_unchanged": receipt.get("source_unchanged"), "authority": False}))
    if timed_out or receipt["exception"] is not None or not receipt.get("build_unchanged"):
        return 2
    if args.stage == "tests" and (not receipt.get("registered_controls_complete") or not receipt.get("source_unchanged")):
        return 2
    return 0 if receipt["exit_code"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
