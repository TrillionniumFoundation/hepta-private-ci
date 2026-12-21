#!/usr/bin/env python3
"""Plan by default; --run performs exactly three targeted just-test processes.

No automatic retry, installer, fetch, direct cargo-test invocation, old 25-test
suite or post-fix retest. Root supplies the already installed offline toolchain
and local build assets. Cargo offline is not operating-system network isolation.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time
import tomllib
import xml.etree.ElementTree as ET

import PROCESS_EVIDENCE as evidence
from PREPARE import PACKAGES

TARGETS = ["temporal_consumer_process_warm_export", "temporal_consumer_process_missing_frontier_refuses",
           "temporal_consumer_process_cold_adoption"]


def verify_sources(prepared):
    for name, pin in prepared["files"].items():
        path = Path(name)
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"prepared source absent/nonregular: {name}")
        data = path.read_bytes()
        if {"bytes":len(data), "sha256":evidence.sha(data)} != pin:
            raise ValueError(f"prepared source differs: {name}")


def lock_delta(original, current):
    before, after = [tomllib.loads(raw.decode()) for raw in (original, current)]
    if {k:v for k,v in before.items() if k != "package"} != {k:v for k,v in after.items() if k != "package"}:
        raise ValueError("lock metadata changed beyond local package projection")
    key = lambda row:(row["name"], row["version"], row.get("source"))
    old, new = [{key(row):row for row in data["package"]} for data in (before, after)]
    if len(old) != len(before["package"]) or len(new) != len(after["package"]):
        raise ValueError("duplicate lock package identity")
    extras = new.keys() - old.keys()
    if old.keys() - new.keys() or {name for name, _, _ in extras} != set(PACKAGES) or any(source for _, _, source in extras):
        raise ValueError("lock delta must add exactly the three existing local research packages")
    for entry, row in old.items():
        if entry[0] != "codex-hepta-agentd":
            if new[entry] != row:
                raise ValueError(f"existing lock dependency changed: {entry}")
            continue
        changed = dict(new[entry])
        original_row = dict(row)
        new_deps = set(changed.pop("dependencies", []))
        old_deps = set(original_row.pop("dependencies", []))
        if changed != original_row or old_deps - new_deps or new_deps - old_deps != set(PACKAGES):
            raise ValueError("Agentd lock change is not the exact dev-only local projection")
    return dict(original_sha256=evidence.sha(original), tested_sha256=evidence.sha(current),
                local_packages_added=sorted(PACKAGES), existing_external_packages_changed=0)


def command(stage):
    argv = ["just", "test", "--offline", "-p", "codex-hepta-agentd", "--lib", "--test-threads", "1",
            "--retries", "0", "--success-output", "final", "-E", f"test(/::{TARGETS[stage]}$/)"]
    if stage:
        argv += ["--locked", "--run-ignored", "only"]
    return argv


def run_stage(index, root, directory, env, junit):
    stage = directory / f"{index + 1}-{TARGETS[index]}"
    stage.mkdir(exist_ok=False)
    argv, started = command(index), time.time_ns()
    record = dict(argv=argv, cwd=str(root), started_unix_ns=started, parent_pid=os.getpid(), retries=0)
    evidence.write(stage / "STARTED.json", record)
    with (stage / "stdout").open("xb") as out, (stage / "stderr").open("xb") as err:
        process = subprocess.Popen(argv, cwd=root, env=env, stdout=out, stderr=err, start_new_session=True)
        evidence.write(stage / "CHILD.json", dict(pid=process.pid, parent_pid=os.getpid()))
        # Repo policy: do not kill Rust by PID while it builds or holds a lock.
        # The parent uses a durable background process and records interruptions.
        returncode = process.wait()
        out.flush()
        err.flush()
        os.fsync(out.fileno())
        os.fsync(err.fileno())
    record.update(child_pid=process.pid, returncode=returncode, ended_unix_ns=time.time_ns())
    evidence.write(stage / "PROCESS.json", record)
    if returncode != 0:
        raise RuntimeError(f"actual {TARGETS[index]} did not pass; preserved stage, never retried")
    data = junit.read_bytes()
    evidence.write(stage / "junit.xml", data)
    cases = ET.fromstring(data).findall(".//testcase")
    if (junit.stat().st_mtime_ns < started or len(cases) != 1
            or not cases[0].get("name", "").endswith("::" + TARGETS[index])
            or any(cases[0].find(tag) is not None for tag in ("failure", "error", "skipped"))):
        raise ValueError("actual fresh JUnit must contain exactly the one successful target")
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepared", required=True, type=Path)
    parser.add_argument("--prepared-sha256", required=True)
    parser.add_argument("--runtime", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--junit", required=True, type=Path)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    raw = args.prepared.read_bytes()
    if evidence.sha(raw) != args.prepared_sha256:
        raise ValueError("prepared overlay identity differs")
    prepared = json.loads(raw)
    if prepared["schema"] != "hepta.temporal-cold.prepared-overlay.v1":
        raise ValueError("unknown prepared overlay")
    root = Path(prepared["workspace"]).resolve(strict=True)
    runtime, output = args.runtime.absolute(), args.evidence.absolute()
    for path in (runtime, output):
        if path.exists() or path.is_symlink() or path.parent.resolve(strict=True) != path.parent:
            raise ValueError("new destination with existing canonical parent required")
    if runtime == output or runtime in output.parents or output in runtime.parents:
        raise ValueError("runtime and evidence must be disjoint")
    verify_sources(prepared)
    plan = dict(scope="three-new-targets-only", commands=[command(i) for i in range(3)], runtime=str(runtime),
                prepared_sha256=args.prepared_sha256, first_lock_update="exact three existing local packages only",
                operating_system_network_isolated=False, execute=args.run)
    if not args.run:
        print(json.dumps(plan, indent=2))
        return
    output.mkdir(exist_ok=False)
    evidence.write(output / "PLAN.json", plan)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", CARGO_NET_OFFLINE="true",
               HEPTA_TEMPORAL_PROCESS_ROOT=str(runtime))
    records = []
    try:
        records.append(run_stage(0, root, output, env, args.junit))
        verify_sources(prepared)
        original_lock = Path(prepared["evidence"]) / "originals/codex-rs/Cargo.lock"
        actual_lock = (root / "codex-rs/Cargo.lock").read_bytes()
        evidence.write(output / "AS_TESTED_Cargo.lock", actual_lock)
        evidence.write(output / "LOCK_DELTA.json", lock_delta(original_lock.read_bytes(), actual_lock))
        export, seal, seal_sha, mutations = evidence.seal_warm(runtime, output, records[0]["returncode"])
        env["HEPTA_TEMPORAL_WARM_SEAL_SHA256"] = seal_sha
        for stage in (1, 2):
            records.append(run_stage(stage, root, output, env, args.junit))
            verify_sources(prepared)
            if (root / "codex-rs/Cargo.lock").read_bytes() != actual_lock:
                raise ValueError("locked later stage changed dependency input")
            delta = evidence.compare(runtime, export, seal, mutations)
            evidence.write(output / f"AFTER_STAGE_{stage + 1}.json", delta)
            if delta["unexpected_content_changes"]:
                raise ValueError("unexpected original content changes preserved in actual delta")
        cold = json.loads((runtime / "COLD_RESULT.json").read_bytes())
        refusal = json.loads((runtime / "missing-frontier-copy/REFUSAL_RESULT.json").read_bytes())
        if len({export["warm_pid"], cold["pid"], refusal["pid"]}) != 3 or cold["actual_task_scorer_calls"] != 1:
            raise ValueError("three actual distinct test processes and one cold scorer required")
        evidence.write(output / "RESULT.json", dict(status="PASS_TARGETED_PROCESSES", stages=records,
            warm_seal_sha256=seal_sha, source_files_unchanged=True, original_paired_rows_recomputed_in_cold=1,
            cold_head_evaluations=2, cold_task_scorer_calls=1, cold_private_selector_key_received=False,
            production_deployment_or_RSI_claim=False, post_fix_or_fmt_retest=False))
    except BaseException as error:
        evidence.write(output / "FAILURE.json", dict(error=repr(error), completed_stages=records,
            retry_performed=False, partial_runtime_retained=str(runtime), parent_pid=os.getpid()))
        raise


if __name__ == "__main__":
    main()
