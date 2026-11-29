"""Fixed-order cold-process runner with durable claims and no UNKNOWN replay."""
import argparse
import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

from dict_common import ROOT, THREAD_KEYS, encoded, fsync_directory, sha, source_check

RESULTS = ROOT / "results"


def read_prior(schedule, harness_sha):
    journal_path = RESULTS / "PROCESS_JOURNAL.jsonl"
    prior = [json.loads(line) for line in journal_path.read_bytes().splitlines()] if journal_path.exists() else []
    if [item["case_id"] for item in prior] != [item["case_id"] for item in schedule[:len(prior)]]:
        raise ValueError("journal is duplicated, reordered or outside the fixed schedule")
    if len(prior) > len(schedule):
        raise ValueError("too many process records")
    for record in prior:
        if record["new_harness_manifest_sha256"] != harness_sha:
            raise ValueError("completed record belongs to another harness")
        claim_raw = (ROOT / record["claim_relative_path"]).read_bytes()
        if sha(claim_raw) != record["claim_sha256"]:
            raise ValueError("completed pre-spawn claim changed")
        claim = json.loads(claim_raw)
        if claim["case_id"] != record["case_id"] or claim["argv"] != record["argv"] or claim["new_harness_manifest_sha256"] != harness_sha:
            raise ValueError("claim identity does not match completed record")
        log_raw = (ROOT / record["log_relative_path"]).read_bytes()
        if sha(log_raw) != record["log_sha256"] or len(log_raw) != record["log_bytes"]:
            raise ValueError("completed process log changed")
        observation_path = ROOT / record["observation_relative_path"]
        if record["observation_sha256"] is not None:
            observation_raw = observation_path.read_bytes()
            if sha(observation_raw) != record["observation_sha256"]:
                raise ValueError("completed observation changed")
            if record["observation_decode_error"] is None and json.loads(observation_raw) != record["observation"]:
                raise ValueError("embedded observation differs from the preserved bytes")
        elif observation_path.exists():
            raise ValueError("observation appeared after a recorded absence")
    known = {item["case_id"] for item in prior}
    claims = RESULTS / "claims"
    if claims.exists():
        for path in claims.iterdir():
            if path.suffix != ".json" or path.stem not in known:
                raise ValueError("UNKNOWN pre-spawn claim; refusing any further cases: " + path.name)
    return prior


def launch(case, harness_sha):
    RESULTS.mkdir(exist_ok=True)
    logs = RESULTS / "process_logs"
    claims = RESULTS / "claims"
    logs.mkdir(exist_ok=True)
    claims.mkdir(exist_ok=True)
    fsync_directory(RESULTS)
    case_id = case["case_id"]
    out = RESULTS / "trials" / case_id
    log = logs / (case_id + ".log")
    claim_path = claims / (case_id + ".json")
    if log.exists() or out.exists() or claim_path.exists():
        raise ValueError("case already exists or is UNKNOWN; refusing replay: " + case_id)
    claim_start, claim_cpu_start = time.perf_counter_ns(), time.process_time_ns()
    config, current_harness_sha, _ = source_check()
    if current_harness_sha != harness_sha:
        raise ValueError("harness changed between cases")
    environment = dict(os.environ)
    environment.update({key: "1" for key in THREAD_KEYS})
    environment["PYTHONHASHSEED"] = config["python_hash_seed"]
    command = [
        sys.executable, "dict_worker.py", "--case-id", case_id,
        "--method", case["method"], "--encoder", case["encoder"],
        "--harness-sha256", harness_sha, "--out", str(out),
    ]
    claim = encoded({
        "case_id": case_id, "case": case, "argv": command,
        "new_harness_manifest_sha256": harness_sha,
        "worker_environment": {key: environment[key] for key in (*THREAD_KEYS, "PYTHONHASHSEED")},
        "state": "claimed before spawn; not proof of start or completion",
    })
    with claim_path.open("xb") as stream:
        stream.write(claim)
        stream.flush()
        os.fsync(stream.fileno())
    fsync_directory(claims)
    claim_wall_ns = time.perf_counter_ns() - claim_start
    claim_cpu_ns = time.process_time_ns() - claim_cpu_start
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    wall, parent_cpu = time.perf_counter_ns(), time.process_time_ns()
    completed = subprocess.run(
        command, cwd=ROOT, env=environment,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False,
    )
    parent_cpu_ns = time.process_time_ns() - parent_cpu
    parent_wall_ns = time.perf_counter_ns() - wall
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    child_user_ns = round((after.ru_utime - before.ru_utime) * 1e9)
    child_system_ns = round((after.ru_stime - before.ru_stime) * 1e9)
    with log.open("xb") as stream:
        stream.write(completed.stdout)
        stream.flush()
        os.fsync(stream.fileno())
    fsync_directory(logs)
    observation_path = out / "observation.json"
    observation_raw = observation_path.read_bytes() if observation_path.exists() else None
    observation, observation_error = None, None
    if observation_raw is not None:
        try:
            observation = json.loads(observation_raw)
        except (UnicodeError, ValueError) as error:
            observation_error = str(error)
    record = {
        "case_id": case_id, "case": case, "argv": command, "returncode": completed.returncode,
        "new_harness_manifest_sha256": harness_sha,
        "claim_relative_path": str(claim_path.relative_to(ROOT)), "claim_sha256": sha(claim),
        "pre_spawn_claim_wall_ns": claim_wall_ns, "pre_spawn_claim_cpu_ns": claim_cpu_ns,
        "parent_wall_ns": parent_wall_ns, "child_cpu_user_ns": child_user_ns,
        "child_cpu_system_ns": child_system_ns, "child_cpu_ns": child_user_ns + child_system_ns,
        "parent_cpu_ns": parent_cpu_ns, "total_cpu_ns": child_user_ns + child_system_ns + parent_cpu_ns,
        "parent_wall_boundary": "immediately before spawn through communicate/child exit; excludes parent log and journal writing",
        "child_cpu_boundary": "RUSAGE_CHILDREN delta for this sole sequential child, user plus system",
        "parent_cpu_boundary": "process_time around spawn/communicate; child CPU excluded",
        "log_relative_path": str(log.relative_to(ROOT)), "log_sha256": sha(completed.stdout),
        "log_bytes": len(completed.stdout), "observation_relative_path": str(observation_path.relative_to(ROOT)),
        "observation_sha256": sha(observation_raw) if observation_raw is not None else None,
        "observation": observation, "observation_decode_error": observation_error,
    }
    with (RESULTS / "PROCESS_JOURNAL.jsonl").open("ab") as stream:
        stream.write(encoded(record))
        stream.flush()
        os.fsync(stream.fileno())
    fsync_directory(RESULTS)
    print(json.dumps({
        "case_id": case_id, "returncode": completed.returncode,
        "wall_s": parent_wall_ns / 1e9, "child_cpu_s": record["child_cpu_ns"] / 1e9,
        "parent_cpu_s": parent_cpu_ns / 1e9,
        "frozen_identity_gate": observation.get("frozen_identity_gate") if observation else None,
    }, sort_keys=True), flush=True)
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", action="store_true", required=True)
    parser.parse_args()
    config, harness_sha, _ = source_check()
    schedule = json.loads((ROOT / "SCHEDULE.json").read_bytes())
    if len(schedule) != config["schedule"]["formal_cold_children"]:
        raise ValueError("formal process count changed")
    prior = read_prior(schedule, harness_sha)
    for case in schedule[len(prior):]:
        launch(case, harness_sha)


if __name__ == "__main__":
    main()
