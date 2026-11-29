"""Sequential cold-process runner. Never replay an observed or unknown case."""
import argparse
import hashlib
import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
THREAD_KEYS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS")


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def source_check():
    raw = (ROOT / "HARNESS_MANIFEST.json").read_bytes()
    manifest = json.loads(raw)
    for item in manifest["files"]:
        actual = hashlib.sha256((ROOT / item["path"]).read_bytes()).hexdigest()
        if actual != item["sha256"]:
            raise ValueError("harness source changed: " + item["path"])
    return hashlib.sha256(raw).hexdigest()


def launch(case_id, arguments, out):
    RESULTS.mkdir(exist_ok=True)
    logs = RESULTS / "process_logs"
    logs.mkdir(exist_ok=True)
    log = logs / f"{case_id}.log"
    claims = RESULTS / "claims"
    claims.mkdir(exist_ok=True)
    claim_path = claims / f"{case_id}.json"
    if log.exists() or out.exists() or claim_path.exists():
        raise ValueError("case already exists or has an unknown outcome; refusing replay: " + case_id)
    environment = dict(os.environ)
    environment.update({key: "1" for key in THREAD_KEYS})
    command = [sys.executable, *arguments, "--out", str(out)]
    claim_start, claim_cpu_start = time.perf_counter_ns(), time.process_time_ns()
    claim = encoded({
        "case_id": case_id, "argv": command, "harness_manifest_sha256": source_check(),
        "state": "claimed before spawn; not proof of start or completion",
    })
    with claim_path.open("xb") as stream:
        stream.write(claim)
        stream.flush()
        os.fsync(stream.fileno())
    descriptor = os.open(claims, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    claim_wall_ns = time.perf_counter_ns() - claim_start
    claim_cpu_ns = time.process_time_ns() - claim_cpu_start
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    wall, parent_cpu = time.perf_counter_ns(), time.process_time_ns()
    completed = subprocess.run(command, cwd=ROOT, env=environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
    parent_cpu_ns = time.process_time_ns() - parent_cpu
    parent_wall_ns = time.perf_counter_ns() - wall
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    child_user_ns = round((after.ru_utime - before.ru_utime) * 1e9)
    child_system_ns = round((after.ru_stime - before.ru_stime) * 1e9)
    with log.open("xb") as stream:
        stream.write(completed.stdout)
        stream.flush()
        os.fsync(stream.fileno())
    report_path = out / "observation.json"
    observation = json.loads(report_path.read_bytes()) if report_path.exists() else None
    result = {
        "case_id": case_id, "argv": command, "returncode": completed.returncode,
        "claim_relative_path": str(claim_path.relative_to(ROOT)), "claim_sha256": hashlib.sha256(claim).hexdigest(),
        "pre_spawn_claim_wall_ns": claim_wall_ns, "pre_spawn_claim_cpu_ns": claim_cpu_ns,
        "parent_wall_ns": parent_wall_ns, "child_cpu_user_ns": child_user_ns,
        "child_cpu_system_ns": child_system_ns, "child_cpu_ns": child_user_ns + child_system_ns,
        "parent_cpu_ns": parent_cpu_ns, "total_cpu_ns": child_user_ns + child_system_ns + parent_cpu_ns,
        "parent_wall_boundary": "immediately before spawn through communicate/child exit; excludes later parent journal write",
        "child_cpu_boundary": "RUSAGE_CHILDREN delta for this sole sequential child; user plus system",
        "parent_cpu_boundary": "process_time delta around spawn/communicate; excludes child CPU",
        "log_sha256": hashlib.sha256(completed.stdout).hexdigest(), "log_bytes": len(completed.stdout),
        "observation_relative_path": str(report_path.relative_to(ROOT)),
        "observation_sha256": hashlib.sha256(report_path.read_bytes()).hexdigest() if report_path.exists() else None,
        "observation": observation,
    }
    with (RESULTS / "PROCESS_JOURNAL.jsonl").open("ab") as stream:
        stream.write(encoded(result))
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({
        "case_id": case_id, "returncode": completed.returncode,
        "wall_s": parent_wall_ns / 1e9, "child_cpu_s": result["child_cpu_ns"] / 1e9,
        "parent_cpu_s": parent_cpu_ns / 1e9,
        "holdout": {key: observation["holdout"][key] for key in ("accuracy", "mse")} if observation and "holdout" in observation else None,
        "selected": observation.get("selected") if observation else None,
    }, sort_keys=True), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("select", "trials", "retention", "qualify"))
    args = parser.parse_args()
    source_check()
    if args.stage == "select":
        record = launch("development-search", ["study_worker.py", "select"], RESULTS / "selection")
        if record["returncode"]:
            raise SystemExit(record["returncode"])
        return
    selection_path = RESULTS / "selection" / "observation.json"
    raw_selection = selection_path.read_bytes()
    selection_sha = hashlib.sha256(raw_selection).hexdigest()
    shared = ["--selected", str(selection_path), "--selected-sha256", selection_sha]
    if args.stage == "trials":
        schedule = json.loads((ROOT / "SCHEDULE.json").read_bytes())
        journal_path = RESULTS / "PROCESS_JOURNAL.jsonl"
        prior = [json.loads(line) for line in journal_path.read_bytes().splitlines()]
        completed = {row["case_id"]: row for row in prior}
        if len(completed) != len(prior):
            raise ValueError("duplicate journal identity")
        for case in schedule:
            if case["case_id"] in completed:
                old = completed[case["case_id"]]
                if hashlib.sha256((ROOT / old["claim_relative_path"]).read_bytes()).hexdigest() != old["claim_sha256"]:
                    raise ValueError("recorded pre-spawn claim changed; refusing resume")
                if old["observation_sha256"] is not None:
                    actual = hashlib.sha256((ROOT / old["observation_relative_path"]).read_bytes()).hexdigest()
                    if actual != old["observation_sha256"]:
                        raise ValueError("recorded observation changed; refusing resume")
                continue
            launch(case["case_id"], [
                "study_worker.py", "trial", "--method", case["method"], "--cells", str(case["cells"]), *shared,
            ], RESULTS / "trials" / case["case_id"])
    else:
        module = "study_retention.py" if args.stage == "retention" else "study_analysis.py"
        record = launch(args.stage, [module, *shared], RESULTS / args.stage)
        if record["returncode"]:
            raise SystemExit(record["returncode"])


if __name__ == "__main__":
    main()
