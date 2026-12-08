"""One pre-frozen new world, real public learning and two cold stateful tasks."""

import argparse
import io
import json
import os
from pathlib import Path
import resource
import secrets
import signal
import subprocess
import sys
import time
import traceback
import zipfile

from experiments.stateful_tool_cas_v2 import store
from .common import canonical, sha
from .loop_checks import inspect
from .loop_io import ROOT, identity, make_plan
from .public_process import copy_public, save_raw, write


BOOTSTRAP = "import runpy,sys; sys.path.insert(0,sys.argv.pop(1)); runpy.run_module('experiments.stateful_tool_loop_v2.owner_worker',run_name='__main__')"


def source_archive(root):
    repo = ROOT.parents[1]
    selected = []
    for package in ("stateful_tool_dev1", "stateful_tool_cas_v2", "stateful_tool_loop_v2"):
        selected.extend(sorted((repo / "experiments" / package).rglob("*.py")))
    selected.extend(sorted((repo / "qualification/cell-continuation-20261208/stateful-tool-loop-v2").glob("*.md")))
    raw, manifest = io.BytesIO(), []
    with zipfile.ZipFile(raw, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in selected:
            if path.is_symlink() or not path.resolve().is_relative_to(repo):
                raise ValueError("source/protocol link or escape")
            content, name = path.read_bytes(), path.relative_to(repo).as_posix()
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, content)
            manifest.append(dict(path=name, bytes=len(content), sha256=sha(content)))
    payload = raw.getvalue()
    save_raw(root / "FROZEN-SOURCES.zip", payload)
    return dict(sha256=sha(payload), bytes=len(payload), files=manifest)


def launch_owner(root, number, plan_sha):
    folder = root / f"worker-{number:02}"
    folder.mkdir()
    argv = [sys.executable, "-I", "-S", "-B", "-c", BOOTSTRAP, str(ROOT.parents[1]),
        "--root", str(root.resolve()), "--worker", str(number), "--plan-sha256", plan_sha]
    environment = dict(LANG="C.UTF-8", LC_ALL="C.UTF-8")
    write(folder / "LAUNCH.json", dict(argv=argv, environment=environment, plan_sha256=plan_sha,
        fresh_owned_process_group=True, actual_tool_budget=4 if number == 1 else 5))
    before, wall = resource.getrusage(resource.RUSAGE_CHILDREN), time.perf_counter()
    record = dict(worker=number, pid=None, returncode=None, timed_out=False, response_status="UNKNOWN")
    try:
        process = subprocess.Popen(argv, env=environment, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, start_new_session=True)
    except OSError as error:
        record.update(error_type=type(error).__name__, wall_seconds=time.perf_counter()-wall,
            cpu_seconds=None, response_status="LAUNCH_FAILED_UNKNOWN")
        write(folder / "PROCESS.json", record)
        return record
    record["pid"] = process.pid
    try:
        stdout, stderr = process.communicate(timeout=45)
    except subprocess.TimeoutExpired:
        record["timed_out"] = True
        os.killpg(process.pid, signal.SIGKILL)
        stdout, stderr = process.communicate()
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    record.update(returncode=process.returncode, wall_seconds=time.perf_counter()-wall,
        cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
        stdout_sha256=save_raw(folder / "STDOUT.bin", stdout), stderr_sha256=save_raw(folder / "STDERR.bin", stderr),
        cost_scope="OS reaped owner subtree includes its waited public children; do not add nested CPU again")
    try:
        value = json.loads(stdout)
        if (type(value) is dict and process.returncode == 0 and not record["timed_out"] and value["status"] == "COMPLETED"
                and value["pid"] == process.pid and value == json.loads((folder / "RESULT.json").read_bytes())):
            record["response_status"] = "COMPLETED"
    except (ValueError, KeyError, OSError):
        pass
    write(folder / "PROCESS.json", record)
    return record


def run(root):
    root.mkdir()
    wall = time.perf_counter()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    owners, gates, details, failure, plan_sha = [], {}, {}, None, None
    try:
        for name in ("owner", "public", "artifacts"):
            (root / name).mkdir()
        pinned = identity()
        child_pin = copy_public(root / "public-code")
        info = store.create_database(root / "world.sqlite", "public_loop_v2", "loop_revision_v2",
            dict(zip((f"k{i}" for i in range(8)), store.FUNCTIONS, strict=True)), secrets.token_bytes(32), dict(a=13))
        plan = make_plan(info)
        plan["frozen_sources"] = source_archive(root)
        if plan["identity"] != pinned or identity() != pinned or child_pin != pinned["public_child_identity"]:
            raise ValueError("source/runtime changed before the original plan was frozen")
        plan_sha = write(root / "PLAN.json", plan)
        for number in range(1, 4):
            record = launch_owner(root, number, plan_sha)
            owners.append(record)
            if record["response_status"] != "COMPLETED":
                raise RuntimeError("original owner stage failed; remaining task budget is not retried")
        gates, details = inspect(root, plan, owners)
        gates["source_runtime_unchanged"] = identity() == pinned
    except Exception as error:
        failure = dict(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    root_cpu, child_cpu = time.process_time(), after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
    result = dict(schema="hepta.public-stage-cas-loop-result.v2", status="BOUNDARY_PASS" if failure is None and gates and all(gates.values()) else "FAILED",
        plan_sha256=plan_sha, failure=failure, gates=gates, owner_processes=owners, details=details,
        actual_attempt_files=len(list(root.glob("worker-*/ATTEMPT-*.json"))),
        actual_public_process_receipts=len(list(root.glob("worker-*/child-*/PROCESS.json"))),
        root_process_cpu_seconds_at_accounting_point=root_cpu, complete_reaped_subtree_cpu_seconds=child_cpu,
        total_observed_cpu_seconds=root_cpu+child_cpu, wall_seconds=time.perf_counter()-wall,
        cost_scope="root process CPU includes imports up to accounting point before final report construction/write; child rusage includes all waited descendants; nested costs already included",
        complete_owner_subtree_cost=all(p["response_status"] == "COMPLETED" for p in owners) and len(owners) == 3,
        actual_tool_budget=14, native_authority=False, qualified_risk=None, adoption_status="NO_ADOPTION",
        independent_science_n=0, neural_forwards=0, fixed_public_mapping=True, strong_ordinary_has_identical_abi=True)
    write(root / "RESULT.json", result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.root)
    sys.stdout.write(canonical(result)+"\n")
    return 0 if result["status"] == "BOUNDARY_PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
