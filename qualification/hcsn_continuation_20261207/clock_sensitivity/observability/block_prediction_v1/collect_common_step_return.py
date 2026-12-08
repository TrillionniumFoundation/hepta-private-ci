"""Recover the one actual process return, preserving every original byte."""
import hashlib
import json
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
DESTINATION = HERE / "common_step_execution_v1"
JOB = "1a256d936d3-e37d-1d72a"
REQUEST = "48cca2fd761786b7d252f8c6c5434f78ff4ad836e1cd586bcfe9164bf9506d7e"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(name, raw):
    path = DESTINATION / name
    with path.open("xb") as stream:
        if stream.write(raw) != len(raw):
            raise IOError("short original process return write")
    if path.read_bytes() != raw:
        raise IOError("original process return fresh readback")
    return {"name": name, "bytes": len(raw), "sha256": sha(raw)}


def main():
    started, cpu = time.perf_counter(), time.process_time()
    original_start = subprocess.run(["git", "show", "0a6028085:qualification-results/common-joint-finite-steps-20261208-v1/START-ORIGINAL.json"],
        cwd=HERE, stdout=subprocess.PIPE, check=True).stdout
    launch = json.loads(original_start)
    request = json.loads((HERE / "COMMON_STEP_FROZEN_REQUEST.json").read_bytes())
    if launch["reused"] or not launch["audit_recorded"] or launch["job"]["id"] != JOB or launch["job"]["request_digest"] != REQUEST:
        raise ValueError("one original independently launched request required")
    for key in ("args", "cwd", "executable", "host", "idempotency_key"):
        if launch["job"][key] != request[key]:
            raise ValueError("frozen request differs from the actual original launch")
    status = json.loads((DESTINATION / "NUMERICAL-STATUS.json").read_bytes())
    if status["job_id"] != JOB or status["state"] != "succeeded" or status["exit_code"] != 0 or not status["output_complete"] or not status["output_durable"]:
        raise ValueError("terminal original process receipt")
    streams = {"stdout": bytearray(), "stderr": bytearray()}
    originals = []
    for index in range(3):
        path = DESTINATION / f"NUMERICAL-READ-{index}.json"
        raw = path.read_bytes()
        page = json.loads(raw)
        originals.append({"name": path.name, "bytes": len(raw), "sha256": sha(raw)})
        if page["job_id"] != JOB:
            raise ValueError("one original durable process log")
        for name, output in streams.items():
            item = page[name]
            part = bytes.fromhex(item["bytes_hex"])
            if item["offset"] != len(output) or item["next_offset"] != len(output) + len(part) or part.decode() != item["text"]:
                raise ValueError("continuous exact original log page bytes")
            if item["size"] != status["log_bytes"][name]["stored"] or item["eof"] != (item["next_offset"] == item["size"]):
                raise ValueError("complete exact original EOF")
            output.extend(part)
    for name, output in streams.items():
        if len(output) != status["log_bytes"][name]["stored"]:
            raise ValueError("complete original stream")
    lines = bytes(streams["stdout"]).splitlines()
    if len(lines) == 3 and lines[-1] == b"":
        lines.pop()  # Original print(read_text()) adds one preserved blank line.
    if len(lines) != 2 or bytes(streams["stderr"]) != b"\n":
        raise ValueError("actual successful wrapper and child return framing")
    wrapper, result = map(json.loads, lines)
    if wrapper["exit_code"] != 0 or not wrapper["original_unknown_directory_absent_after"] or len(result["rows"]) != 8:
        raise ValueError("one complete uncontaminated fixed endpoint roster")
    if result["cost_including_summary_io"]["completed_solves"] != 40 or result["cost_including_summary_io"]["joint_trial_attempts"] != 40:
        raise ValueError("all fixed actual trial returns required")
    pins = [write("NUMERICAL-START-ORIGINAL.json", original_start)]
    pins.extend(write(name.upper() + ".bin", bytes(output)) for name, output in streams.items())
    pins.append(write("WRAPPER-RETURN.json", lines[0]))
    pins.append(write("NUMERICAL-RETURN.json", lines[1]))
    receipt = {"schema": "hepta.common-joint-finite-original-process-collection.v1", "job_id": JOB,
        "request_digest": REQUEST, "parent_launch_commit": "0a6028085", "original_read_pages": originals,
        "written_originals": pins, "stdout_bytes": len(streams["stdout"]), "stderr_bytes": len(streams["stderr"]),
        "new_remote_calls": 0, "new_fits": 0, "new_numerical_steps": 0,
        "wall_seconds_before_receipt": time.perf_counter() - started,
        "CPU_seconds_before_receipt": time.process_time() - cpu}
    write("LOCAL-COLLECTION.json", (json.dumps(receipt, indent=2) + "\n").encode())
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
