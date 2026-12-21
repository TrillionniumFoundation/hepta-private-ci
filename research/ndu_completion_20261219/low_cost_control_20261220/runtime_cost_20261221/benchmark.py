"""Run the predeclared 48 fresh workers serially, without retries or scoring."""
import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

from benchmark_common import (HERE, SEEDS, POLICIES, ROUNDS, COUNT, THREADS,
    digest, read_json, write_json, verify_inputs, software_snapshot, require)


def now():
    return datetime.now(timezone.utc).isoformat()


def run(args, out):
    for name in THREADS:
        os.environ[name] = "1"
    os.environ["PYTHONHASHSEED"] = "0"
    freeze_sha = digest(HERE / "SOURCE_FREEZE.json")
    frozen = verify_inputs(args.package, args.cohort, args.reference)
    require(digest(HERE / "SOURCE_FREEZE.json") == freeze_sha, "Freeze changed during admission")
    began, started = now(), time.perf_counter_ns()
    plan = []
    for repeat in range(ROUNDS):
        for position in range(len(SEEDS)):
            seed_index = (position + repeat) % len(SEEDS)
            for slot in range(len(POLICIES)):
                policy = POLICIES[(slot + repeat + seed_index) % len(POLICIES)]
                plan.append(dict(round=repeat, seed=SEEDS[seed_index], policy=policy,
                                 seed_position=position, policy_position=slot))
    initial = dict(schema="hepta.ndu.runtime-cost.run.v1", started_at=began,
                   source_freeze_sha256=freeze_sha,
                   parameters=frozen["parameters"], plan=plan,
                   worker_timeout_seconds=180, software=software_snapshot())
    write_json(out / "STARTED.json", initial)
    jobs, success = [], True
    for index, item in enumerate(plan):
        name = f"{index:02d}_r{item['round']}_{item['seed']}_{item['policy']}"
        destination = out / name
        destination.mkdir(exist_ok=False)
        command = [sys.executable, str(HERE / "benchmark_worker.py"),
                   "--package", str(Path(args.package).resolve()),
                   "--cohort", str(Path(args.cohort).resolve()),
                   "--reference", str(Path(args.reference).resolve()),
                   "--output", str(destination / "result"),
                   "--seed", str(item["seed"]), "--policy", item["policy"],
                   "--round", str(item["round"])]
        write_json(destination / "STARTED.json", dict(**item, started_at=now(), argv=command))
        before = time.perf_counter_ns()
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        timeout, code = False, None
        with (destination / "stdout.log").open("xb") as stdout, (destination / "stderr.log").open("xb") as stderr:
            try:
                code = subprocess.run(command, stdout=stdout, stderr=stderr, timeout=180,
                                      env=os.environ.copy(), check=False).returncode
            except subprocess.TimeoutExpired:
                timeout = True
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        job = dict(**item, directory=name, ended_at=now(), returncode=code, timed_out=timeout,
                   process_lifecycle_wall_ns=time.perf_counter_ns() - before,
                   child_user_seconds=after.ru_utime - usage.ru_utime,
                   child_system_seconds=after.ru_stime - usage.ru_stime,
                   stdout_sha256=digest(destination / "stdout.log"),
                   stderr_sha256=digest(destination / "stderr.log"), retry_performed=False)
        summary = destination / "result/summary.json"
        if summary.is_file():
            value = read_json(summary)
            job.update(summary_sha256=digest(summary), worker_passed=value["passed"])
        write_json(destination / "FINISHED.json", job)
        jobs.append(job)
        print(f"{index + 1}/48 {name}: exit={code}, timeout={timeout}", flush=True)
        if code != 0 or timeout or not job.get("worker_passed"):
            success = False
            break
    require(verify_inputs(args.package, args.cohort, args.reference) == frozen
            and digest(HERE / "SOURCE_FREEZE.json") == freeze_sha, "Freeze changed during run")
    result = dict(**initial, ended_at=now(), observed_jobs=jobs, expected_workers=len(plan),
                  completed_workers=len(jobs), complete=success and len(jobs) == len(plan),
                  actual_worker_measured_paths=sum(COUNT for j in jobs if j.get("worker_passed")),
                  total_wall_ns=time.perf_counter_ns() - started, parameter_updates=0,
                  labels_read=False, retry_performed=False, inputs_unchanged=True)
    write_json(out / "RUN.json", result)
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("package", "cohort", "reference", "output"):
        parser.add_argument("--" + key, required=True)
    arguments = parser.parse_args()
    output = Path(arguments.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    try:
        exit_code = run(arguments, output)
    except Exception as error:
        write_json(output / "FAILURE.json", dict(error_type=type(error).__name__, error=str(error),
                   retry_performed=False, ended_at=now()))
        raise
    raise SystemExit(exit_code)
