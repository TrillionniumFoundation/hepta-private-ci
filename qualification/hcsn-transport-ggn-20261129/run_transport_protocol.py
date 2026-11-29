"""Standard-library-only one-shot controller; never retries a failed process."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--receipts", type=Path, required=True)
    args = parser.parse_args()
    if sha(args.protocol) != args.protocol_sha256:
        raise ValueError("external protocol identity")
    protocol = json.loads(args.protocol.read_text())
    here = Path(__file__).resolve().parent
    if sha(__file__) != protocol["controller_sha256"]:
        raise ValueError("controller identity")
    for relative, identity in protocol["local_source_sha256"].items():
        if sha(here / relative) != identity:
            raise ValueError(("execution source identity", relative))
    if args.out.exists():
        raise FileExistsError("study output already exists; no resume or retry")
    args.receipts.mkdir(mode=0o700, exist_ok=False)
    save(
        args.receipts / "STARTED.json",
        {
            "protocol_sha256": args.protocol_sha256,
            "pid": os.getpid(),
            "output": str(args.out),
            "automatic_retry": False,
            "training_may_begin_after_this_record": True,
        },
    )
    began = time.perf_counter()
    records = []

    def phase(mode, extras, limit):
        command = [
            protocol["runtime"]["executable"],
            str(here / "transport_study.py"),
            mode,
            str(args.out),
            "--protocol",
            str(args.protocol),
            "--protocol-sha256",
            args.protocol_sha256,
            *extras,
        ]
        start = time.perf_counter()
        started_at = datetime.now(timezone.utc).isoformat()
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
            env={
                **os.environ,
                "OMP_NUM_THREADS": "1",
                "OPENBLAS_NUM_THREADS": "1",
                "MKL_NUM_THREADS": "1",
                "PYTHONDONTWRITEBYTECODE": "1",
            },
        )
        save(
            args.receipts / f"{mode}.STARTED.json",
            {
                "mode": mode,
                "pid": process.pid,
                "pgid": process.pid,
                "started_at_utc": started_at,
                "new_session": True,
                "command": command,
            },
        )
        try:
            stdout, stderr = process.communicate(timeout=limit)
            record = {
                "mode": mode,
                "returncode": process.returncode,
                "timed_out": False,
                "direct_child_wait_confirmed": True,
            }
        except subprocess.TimeoutExpired:
            cleanup = {
                "scope": "entire new phase process group, including fresh descendants",
                "term_grace_seconds": 5.0,
                "post_kill_wait_seconds": 5.0,
            }
            for name, signum in (("TERM", signal.SIGTERM), ("KILL", signal.SIGKILL)):
                cleanup[name + "_at_utc"] = datetime.now(timezone.utc).isoformat()
                try:
                    os.killpg(process.pid, signum)
                    cleanup[name] = "sent"
                except ProcessLookupError:
                    cleanup[name] = "process_group_absent"
                if signum == signal.SIGTERM:
                    # Do not reap the leader until the group KILL is sent: its PID
                    # remains reserved throughout the bounded grace interval.
                    time.sleep(5.0)
            try:
                stdout, stderr = process.communicate(timeout=5.0)
                waited = True
            except subprocess.TimeoutExpired as error:
                stdout, stderr = error.stdout or b"", error.stderr or b""
                waited = False
            record = {
                "mode": mode,
                "returncode": process.returncode,
                "timed_out": True,
                "direct_child_wait_confirmed": waited,
                "termination": cleanup,
                "unconfirmed_exit_requires_reconciliation": not waited,
            }
        observed_at = datetime.now(timezone.utc).isoformat()
        elapsed = time.perf_counter() - start
        record.update(
            command=command,
            launch_to_exit_seconds=elapsed
            if record["direct_child_wait_confirmed"]
            else None,
            launch_to_observation_seconds=elapsed,
            timeout_seconds=limit,
            retry_started=False,
            pid=process.pid,
            pgid=process.pid,
            started_at_utc=started_at,
            observation_finished_at_utc=observed_at,
            exit_observed_at_utc=observed_at
            if record["direct_child_wait_confirmed"]
            else None,
        )
        for suffix, content in (("stdout", stdout), ("stderr", stderr)):
            with (args.receipts / f"{mode}.{suffix}").open("xb") as stream:
                stream.write(content)
        save(args.receipts / f"{mode}.PROCESS.json", record)
        records.append(record)
        print(
            json.dumps(
                {
                    "phase": mode,
                    "returncode": record["returncode"],
                    "seconds": record["launch_to_exit_seconds"],
                }
            ),
            flush=True,
        )
        if record["timed_out"] or record["returncode"] != 0:
            save(
                args.receipts / "FAILED.json",
                {
                    "records": records,
                    "protocol_sha256": args.protocol_sha256,
                    "automatic_retry": False,
                    "future_phases_started": False,
                },
            )
            raise SystemExit(1)

    phase("prepare", [], protocol["budget"]["prepare_seconds"])
    preparation_pin = sha(args.out / "prepared" / "MANIFEST.json")
    phase(
        "canonical",
        ["--preparation-sha256", preparation_pin],
        protocol["budget"]["canonical_seconds"],
    )
    canonical_pin = sha(args.out / "canonical" / "MANIFEST.json")
    phase(
        "freeze",
        ["--preparation-sha256", preparation_pin, "--canonical-sha256", canonical_pin],
        15,
    )
    selection_pin = sha(args.out / "SELECTION.json")
    save(
        args.receipts / "PREHELD_EXTERNAL_PIN.json",
        {
            "protocol_sha256": args.protocol_sha256,
            "preparation_sha256": preparation_pin,
            "canonical_sha256": canonical_pin,
            "selection_sha256": selection_pin,
            "held_evaluation_started": False,
            "algorithm_parameters_changed_after_development": False,
        },
    )
    phase(
        "evaluate",
        ["--selection-sha256", selection_pin],
        protocol["budget"]["evaluate_seconds"],
    )
    evaluation_pin = sha(args.out / "evaluation" / "RESULTS.json")
    save(
        args.receipts / "EVALUATION_EXTERNAL_PIN.json",
        {
            "evaluation_sha256": evaluation_pin,
            "selection_sha256": selection_pin,
            "no_parameter_change": True,
        },
    )
    phase(
        "timing",
        ["--selection-sha256", selection_pin, "--evaluation-sha256", evaluation_pin],
        protocol["budget"]["fresh_total_seconds"] + 30,
    )
    save(
        args.receipts / "COMPLETE.json",
        {
            "protocol_sha256": args.protocol_sha256,
            "records": records,
            "selection_sha256": selection_pin,
            "evaluation_sha256": evaluation_pin,
            "timing_result_sha256": sha(args.out / "timing" / "RESULTS.json"),
            "elapsed_seconds": time.perf_counter() - began,
            "automatic_retry": False,
            "scientific_goal_closed": False,
            "quality_conclusion_requires_actual_result_review": True,
        },
    )


if __name__ == "__main__":
    main()
