"""Dedicated OS driver for the fixed joint-owner qualification.

The notebook entry launches this file in a fresh process. The frozen subreaper
owns the scientific command; artifact reads begin only after ECHILD is proved.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import zipfile


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(path):
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=digest(raw))


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def archive(path, members):
    with zipfile.ZipFile(path, "x", zipfile.ZIP_DEFLATED, compresslevel=6) as bundle:
        for source, name in sorted(members, key=lambda item: item[1]):
            if not source.is_file() or source.is_symlink():
                raise ValueError("archive member must be a regular file")
            bundle.write(source, name)
    with zipfile.ZipFile(path) as bundle:
        if bundle.testzip() is not None:
            raise ValueError("archive CRC failure")
    if path.stat().st_size > 4 * 1024 * 1024:
        raise ValueError("artifact exceeds the predeclared 4 MiB cap; original retained")
    return identity(path)


def run(packet_path, output_root):
    began = time.perf_counter()
    os.umask(0o077)
    packet_raw = packet_path.read_bytes()
    packet = json.loads(packet_raw)
    if packet["schema"] != "hepta.joint-owner-public-transport.v1":
        raise ValueError("transport schema")
    work = output_root / "joint_state_ca8ebade3ce1_work_v1"
    work.mkdir(exist_ok=False)
    source = work / "source"
    logs = work / "logs"
    source.mkdir(); logs.mkdir()
    before = {}
    for item in packet["files"]:
        rel = Path(item["path"])
        if rel.is_absolute() or ".." in rel.parts or str(rel) in before:
            raise ValueError("source path")
        raw = item["text"].encode()
        expected = dict(bytes=item["bytes"], sha256=item["sha256"])
        if dict(bytes=len(raw), sha256=digest(raw)) != expected:
            raise ValueError("source identity")
        path = source / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
        before[str(rel)] = expected
    freeze_rel = "joint_state_v1/SOURCE_FREEZE.json"
    frozen = json.loads((source / freeze_rel).read_bytes())
    if before[freeze_rel]["sha256"] != packet["scientific_freeze_sha256"]:
        raise ValueError("scientific freeze identity")
    if len(frozen["files"]) != 14 or frozen["expected_records"] != 20:
        raise ValueError("fixed qualification input count")
    if {name: before[name] for name in frozen["files"]} != frozen["files"]:
        raise ValueError("frozen scientific source identities")
    if before["SUPERVISOR.py"]["sha256"] != "ff8dcce924dcb68d73e586d6c1f66b09059407e494f6e37f8f8a95b8fb81d403":
        raise ValueError("qualified subreaper identity")
    if len(before) != 16:
        raise ValueError("14 scientific files, freeze and supervisor required")
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
    public = work / "public"
    private = work / "private"
    bootstrap = ("import runpy,sys;sys.path.insert(0,sys.argv.pop(1));"
                 "runpy.run_module('joint_state_v1.qualify_joint',run_name='__main__')")
    argv = [sys.executable, "-I", "-S", "-B", "-c", bootstrap, str(source),
            "--public-output", str(public), "--private-output", str(private),
            "--source-freeze", str(source / freeze_rel),
            "--expected-freeze-sha256", packet["scientific_freeze_sha256"]]
    command = dict(schema="hepta.completion-supervisor-command.v1", argv=argv,
                   deadline_seconds=60, stdout=str(logs / "science.stdout.log"),
                   stderr=str(logs / "science.stderr.log"))
    write_json(work / "SUPERVISOR_COMMAND.json", command)
    spec = importlib.util.spec_from_file_location("qualified_subreaper", source / "SUPERVISOR.py")
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    supervision = helper.supervise(command)
    # On an unproved process-tree stop, record only the supervisor's own data.
    # Do not inspect, hash, or package scientific outputs or mutable logs.
    write_json(work / "SUPERVISOR_RECEIPT.json", supervision)
    if not supervision["complete_tree_quiescent"]:
        print(json.dumps(dict(passed=False, complete_tree_quiescent=False,
                              artifact_collection_attempted=False)), flush=True)
        return 2
    # Descendants are gone; archive work may now honor ordinary termination.
    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, signal.SIG_DFL)
    after = {name: identity(source / name) for name in before}
    unchanged = before == after
    report_path = public / "QUALIFICATION.json"
    report, report_error = None, None
    if report_path.is_file():
        try:
            report = json.loads(report_path.read_bytes())
            if not isinstance(report, dict):
                raise ValueError("qualification report must be a JSON object")
        except (OSError, UnicodeError, ValueError) as error:
            report = None
            report_error = dict(type=type(error).__name__, message=str(error)[:1024])
    qualification_passed = bool(report and report.get("passed") is True
                                and report.get("case_count") == 20)
    passed = supervision["passed"] and qualification_passed and unchanged
    receipt = dict(schema="hepta.joint-owner-public-execution.v1", passed=passed,
                   source_before=before, source_after=after, source_unchanged=unchanged,
                   source_freeze_sha256=packet["scientific_freeze_sha256"],
                   packet_sha256=digest(packet_raw), scientific_argv=argv,
                   scientific_exit_code=supervision["scientific_exit_code"],
                   scientific_timeout=supervision["scientific_timeout"],
                   complete_tree_quiescent=True, qualification_passed=qualification_passed,
                   qualification_read_error=report_error,
                   scientific_seconds=supervision["scientific_seconds"],
                   elapsed_before_archives_seconds=time.perf_counter()-began,
                   affinity=sorted(os.sched_getaffinity(0)),
                   per_process_rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
                   transport_driver_max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                   whole_tree_memory_enforcement="not claimed by this transport",
                   python=sys.version, model_calls=0, training_updates=0,
                   artifacts_collected_after_confirmed_process_tree_quiescence=True)
    write_json(work / "RUN_RECEIPT.json", receipt)
    public_members = [(source / name, "sources/" + name) for name in before]
    public_members += [(work / name, name) for name in
                       ("RUN_RECEIPT.json", "SUPERVISOR_COMMAND.json", "SUPERVISOR_RECEIPT.json")]
    public_members.append((Path(__file__), "transport/TRANSPORT_DRIVER.py"))
    for name in ("QUALIFICATION.json", "CASES.partial.jsonl", "RESOURCE_LIMITS.json"):
        path = public / name
        if path.exists():
            public_members.append((path, "results/" + name))
    for path in logs.iterdir():
        public_members.append((path, "logs/" + path.name))
    private_members = []
    if private.exists():
        for path in private.rglob("*"):
            if path.is_symlink():
                raise ValueError("private fixture symlink")
            if path.is_file():
                private_members.append((path, str(path.relative_to(private))))
    artifacts = {}
    for name, members, is_private in (
        ("joint_public_results.zip", public_members, False),
        ("joint_private_fixtures.zip", private_members, True)):
        artifacts[name] = dict(archive(output_root / name, members), is_private=is_private)
    bundle = dict(schema="hepta.joint-owner-artifacts.v1", scientific_passed=bool(passed),
                  artifacts=artifacts, complete_tree_quiescent=True,
                  elapsed_until_final_receipt_seconds=time.perf_counter()-began,
                  elapsed_scope="dedicated driver through final receipt construction; provider wall time separate",
                  public_source_only=True, private_inputs=False)
    write_json(output_root / "bundle_receipt.json", bundle)
    print(json.dumps(dict(passed=bool(passed), case_count=report.get("case_count") if report else None,
                          complete_tree_quiescent=True, artifacts=artifacts)), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--packet", required=True)
    parser.add_argument("--output-root", required=True)
    options = parser.parse_args()
    raise SystemExit(run(Path(options.packet), Path(options.output_root)))
