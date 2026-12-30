"""Bounded Linux child supervision; provider limits are inherited unchanged."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback

from execution_budget import MAX_FINAL, MAX_RSS, MAX_WORK, MIB
from execution_budget import PROVIDER_WORK_DEADLINE, file_bytes, write_json

SEEDS = (2941, 2942, 2943, 2944)
ARTIFACT_NAMES = ["quadratic_" + name for name in (
    "BOOTSTRAP.json", "QUALIFICATION.json", "PREFLIGHT.json", "RESULTS.json",
    "PROGRESS.json", "SUPERVISOR.json", "ARTIFACTS.json",
    "qualification.stdout.txt", "qualification.stderr.txt", "worker.stdout.txt", "worker.stderr.txt")]
ARTIFACT_NAMES += [f"quadratic_{seed}_{suffix}" for seed in SEEDS
                   for suffix in ("STATUS.json", "moments.npz", "readout.npz", "validation.npz")]


def child_rss(pid):
    try:
        rows = Path(f"/proc/{pid}/status").read_text().splitlines()
    except FileNotFoundError:
        return 0
    values = [int(row.split()[1]) * 1024 for row in rows if row.startswith(("VmHWM:", "VmRSS:"))]
    return max(values, default=0)


def run_child(command, cwd, output, label, started, env, *, deadline=PROVIDER_WORK_DEADLINE):
    began = time.monotonic()
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    record = dict(label=label, command=command, status="running", observed_child_peak_rss_bytes=0,
                  peak_working_file_bytes=0, inherited_affinity=sorted(os.sched_getaffinity(0)),
                  inherited_nice=os.nice(0), deadline_seconds=deadline, start_elapsed_seconds=began-started)
    child = None
    stdout = output / f"quadratic_{label}.stdout.txt"
    stderr = output / f"quadratic_{label}.stderr.txt"
    try:
        if began - started >= deadline:
            raise RuntimeError("work deadline already exhausted before child launch")
        with stdout.open("xb") as out, stderr.open("xb") as err:
            # Keep the provider's process group; the worker creates no processes.
            child = subprocess.Popen(command, cwd=cwd, env=env, stdout=out, stderr=err)
            while True:
                record["observed_child_peak_rss_bytes"] = max(record["observed_child_peak_rss_bytes"],
                                                              child_rss(child.pid))
                record["peak_working_file_bytes"] = max(record["peak_working_file_bytes"], file_bytes(output))
                if time.monotonic() - started >= deadline:
                    raise RuntimeError("tighter provider work deadline")
                if record["observed_child_peak_rss_bytes"] > MAX_RSS:
                    raise RuntimeError("child RSS limit")
                if record["peak_working_file_bytes"] > MAX_WORK:
                    raise RuntimeError("working file byte limit")
                if child.poll() is not None:
                    break
                time.sleep(0.05)
        record["status"] = "exited"
    except Exception as error:
        record.update(status="supervisor_rejected", error_type=type(error).__name__, error=str(error))
    finally:
        if child is not None:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait(timeout=1)
            record["exit_code"] = child.returncode
        usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        record.update(wall_seconds=time.monotonic()-began, end_elapsed_seconds=time.monotonic()-started,
                      measured_children_user_seconds=usage_after.ru_utime-usage_before.ru_utime,
                      measured_children_system_seconds=usage_after.ru_stime-usage_before.ru_stime,
                      maximum_reaped_child_rss_bytes=int(usage_after.ru_maxrss)*1024,
                      supervisor_maximum_rss_bytes=int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)*1024)
        if record["maximum_reaped_child_rss_bytes"] > MAX_RSS or record["supervisor_maximum_rss_bytes"] > MAX_RSS:
            record.update(status="supervisor_rejected", error="reaped child or supervisor RSS limit")
        record["accepted"] = record["status"] == "exited" and record.get("exit_code") == 0
    return record


def artifact_inventory(output):
    entries, total = [], 0
    for name in ARTIFACT_NAMES:
        if name == "quadratic_ARTIFACTS.json":
            continue
        path = output / name
        if not path.exists():
            entries.append(dict(file=name, present=False))
            continue
        if path.is_symlink() or not path.is_file():
            raise RuntimeError("artifact must be a regular file")
        raw = path.read_bytes()
        if len(raw) > 4*MIB:
            raise RuntimeError("artifact per-file size limit")
        total += len(raw)
        entries.append(dict(file=name, present=True, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()))
    if total > MAX_FINAL:
        raise RuntimeError("final artifact total size limit")
    return dict(schema="hepta.quadratic-artifact-inventory.v1", files=entries,
                total_bytes_excluding_this_inventory=total, excludes_provider_owned_attestations=True)


def main(repo, inputs, output, started):
    here = Path(__file__).resolve().parent
    report = dict(schema="hepta.quadratic-supervisor.v1", status="in_progress", stages=[],
                  science_started=False, complete_four_seed_comparison=False,
                  runtime_dependencies_installed=False, provider_limits_modified=False,
                  polling_seconds=0.05, rss_scope="each scientific child, supervisor separately; no cgroup claim")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUNBUFFERED="1",
               HEPTA_QUADRATIC_ORIGINAL_INPUTS=str(inputs), OMP_NUM_THREADS="2",
               OPENBLAS_NUM_THREADS="2", MKL_NUM_THREADS="2")
    try:
        if sys.platform != "linux":
            raise RuntimeError("Linux /proc and ru_maxrss units required")
        qualification = run_child([sys.executable, "-B", "-m", "unittest", "-v",
                                  "test_quadratic_readout", "test_replay_identity", "test_execution_contract"],
                                 here, output, "qualification", started, env)
        qualification.update(encoder_forward_calls=0, natural_text_quadratic_fits=0,
                             classification="finite numerical/input/resource controls")
        write_json(output / "quadratic_QUALIFICATION.json", qualification, exclusive=True)
        report["stages"].append(qualification)
        if not qualification["accepted"]:
            raise RuntimeError("target-runtime finite controls did not complete successfully")
        report["science_started"] = True
        write_json(output / "quadratic_SUPERVISOR.json", report)
        worker = run_child([sys.executable, "-B", str(here / "run_diagnostic.py"),
                           "--repo", str(repo), "--inputs", str(inputs), "--work", str(output),
                           "--output", str(output), "--started-monotonic", repr(started)],
                          here, output, "worker", started, env)
        report["stages"].append(worker)
        if not worker["accepted"]:
            raise RuntimeError("diagnostic worker did not complete successfully within resource bounds")
        result = json.loads((output / "quadratic_RESULTS.json").read_bytes())
        preflight = json.loads((output / "quadratic_PREFLIGHT.json").read_bytes())
        if not (result.get("status") == "complete" and result.get("complete_four_seed_comparison") is True
                and result.get("quadratic_fit_attempts") == 4 and len(result.get("runs", [])) == 4
                and preflight.get("all_four_passed_before_any_quadratic_fit") is True):
            raise RuntimeError("successful worker exit lacks complete protocol receipts")
        if any(not (output / name).is_file() for name in ARTIFACT_NAMES
               if name != "quadratic_ARTIFACTS.json"):
            raise RuntimeError("successful comparison lacks a required artifact")
        report.update(status="complete", complete_four_seed_comparison=True)
    except Exception as error:
        report.update(status="failed_not_complete", error_type=type(error).__name__, error=str(error),
                      traceback=traceback.format_exc(), complete_four_seed_comparison=False)
    report["elapsed_seconds"] = time.monotonic()-started
    write_json(output / "quadratic_SUPERVISOR.json", report)
    inventory = artifact_inventory(output)
    write_json(output / "quadratic_ARTIFACTS.json", inventory, exclusive=True)
    if inventory["total_bytes_excluding_this_inventory"] + (output / "quadratic_ARTIFACTS.json").stat().st_size > MAX_FINAL:
        report.update(status="failed_not_complete", error="final inventory crosses artifact total bound",
                      complete_four_seed_comparison=False)
        write_json(output / "quadratic_SUPERVISOR.json", report)
        write_json(output / "quadratic_ARTIFACTS.json", artifact_inventory(output))
    print(json.dumps({k:report[k] for k in ("status", "science_started", "complete_four_seed_comparison")}))
    return 0 if report["status"] == "complete" else 2
