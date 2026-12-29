"""One resident Rust owner and actual calls to the sealed retained HIA artifact."""
import json
import math
import os
from pathlib import Path
import select
import struct
import subprocess
import time
from floor_actor_contract import consume_word
from floor400_io import ELF_SHA, PROFILE, json_bytes, sha, write_new


def journal(stream, record):
    stream.write(json.dumps(record, sort_keys=True, allow_nan=False).encode() + b"\n")
    stream.flush()
    os.fsync(stream.fileno())


def verify_challenge(value, request, floor_digest, output_digest, generation, session_identity):
    if value["generation"] != generation or generation > 2:
        raise ValueError("nonsequential Rust challenge")
    bucket = request[624 + generation] if generation < 2 else 0
    code = bucket + 16 * (2 - generation) + 64 * (3 - generation)
    remaining = 39 - 18 * generation
    words = value["state_words"]
    if (len(words) != 400 or any(type(x) is not int or not 0 <= x < 2**64 for x in words)
            or value["input_code"] != code or value["pre_controller_remaining"] != remaining):
        raise ValueError("Rust scalar challenge or full-state framing differs")
    raw = struct.pack("<400Q", *words)
    if any(not math.isfinite(x[0]) for x in struct.iter_unpack("<d", raw)):
        raise ValueError("nonfinite physical state challenge")
    observation = sha(b"hepta.rust-floor400.observable.v1" + request[112:624]
                      + struct.pack("<II", generation, remaining) + raw)
    identity = value["session_identity"]
    if (not isinstance(identity, str) or len(identity) != 64 or identity == "00"*32
            or (session_identity is not None and identity != session_identity)):
        raise ValueError("per-instance Rust session identity differs")
    digest = sha(b"hepta.rust-floor400.challenge.v1" + bytes.fromhex(identity) + bytes.fromhex(floor_digest)
                 + bytes.fromhex(sha(request)) + bytes.fromhex(observation) + bytes([code]))
    if (value["request_digest"] != sha(request) or value["floor_digest"] != floor_digest
            or value["output_digest"] != output_digest or value["state_digest"] != sha(raw)
            or value["observation_digest"] != observation or value["challenge_digest"] != digest):
        raise ValueError("model/request/current-state ownership digest differs")
    return digest, code, identity


def unresolved_prefix(records):
    """A killed process cannot retrospectively attest its in-flight call count."""
    finished = [r for r in records if r.get("kind") in ("complete", "failure")]
    if finished:
        last = finished[-1]
        units = last["calls"]["attempted_units"]
        return {"exact_returned_receipt": True, "charged_lower": units, "charged_upper": units,
                "last_record_kind": last["kind"], "resume_allowed": False}
    challenges = [r["value"] for r in records if r.get("kind") == "challenge"]
    if not challenges:
        return {"exact_returned_receipt": False, "charged_lower": 0, "charged_upper": 2,
                "last_record_kind": "before_first_complete_challenge", "resume_allowed": False}
    last = challenges[-1]
    charged = last["calls"]["attempted_units"]
    code = last["input_code"]
    emit = (code // 16) % 4 == 0 or code % 16 < 14
    # Refinement may have completed and entered the next controller before that
    # next complete JSON line became durable. Never assert an invented exact fee.
    return {"exact_returned_receipt": False, "charged_lower": charged,
            "charged_upper": min(40, charged + (2 if emit else 18)),
            "last_record_kind": "challenge", "last_challenge": last,
            "actual_in_flight_completion_unknown": True, "resume_allowed": False}


def execute_case(binary, package, row, native, output, global_deadline):
    output.mkdir(parents=True, exist_ok=False)
    request = (package / row["request"]).read_bytes()
    floor_digest = sha((package / "floor.hcsnf").read_bytes())
    output_digest = sha((package / "model.hcsno").read_bytes())
    write_new(output / "REQUEST.original.hcsnfr", request)
    started = time.monotonic()
    deadline = min(global_deadline, started + 10.0)
    before_started, before_completed = native.started, len(native.calls)
    records, challenge_count, old_challenge, session_identity = [], 0, None, None
    receipt = {"schema": "hepta.rust-floor400.case-execution.v1", "name": row["name"],
               "bridge_mode": row["bridge_mode"], "passed_transport": False,
               "request_sha256": sha(request), "exit_code": None}
    proc = None
    try:
        with (output / "rust.stdout").open("xb") as stdout, (output / "rust.stderr").open("xb") as stderr, (output / "BRIDGE.jsonl").open("xb") as log:
            proc = subprocess.Popen([str(binary), str(package / "model.hcsno"), str(package / "floor.hcsnf"), str(package / row["request"])],
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr)
            buffer, total = b"", 0
            while True:
                timeout = deadline - time.monotonic()
                if timeout <= 0 or not select.select([proc.stdout], [], [], timeout)[0]:
                    raise TimeoutError("fixed ten-second case deadline reached")
                chunk = os.read(proc.stdout.fileno(), 65536)
                if not chunk:
                    if buffer:
                        raise ValueError("unterminated Rust JSON prefix")
                    break
                total += len(chunk)
                stdout.write(chunk)
                stdout.flush()
                os.fsync(stdout.fileno())
                if total > 524288:
                    raise ValueError("Rust output exceeded fixed cap")
                buffer += chunk
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    if len(line) > 131072:
                        raise ValueError("Rust record exceeded fixed cap")
                    record = json.loads(line)
                    records.append(record)
                    if record.get("kind") != "challenge":
                        continue
                    if record.get("profile") != PROFILE:
                        raise ValueError("unexpected controller profile")
                    digest, code, session_identity = verify_challenge(record["value"], request, floor_digest, output_digest, challenge_count, session_identity)
                    mode = row["bridge_mode"]
                    if mode == "close_before_call":
                        journal(log, {"kind": "intentional_transport_eof", "challenge": digest,
                                      "native_called": False, "generation": challenge_count})
                        proc.stdin.close()
                        challenge_count += 1
                        continue
                    journal(log, {"kind": "native_started", "challenge": digest, "input_code": code,
                                  "artifact_sha256": ELF_SHA, "generation": challenge_count})
                    actual = native.call(code)
                    journal(log, {"kind": "native_return", "challenge": digest, **actual})
                    consume_word(code, actual["returned_word"])
                    delivered_word = actual["returned_word"]
                    delivered_digest, delivered_artifact = digest, ELF_SHA
                    if mode == "corrupt_return":
                        delivered_word = 2**32 - 1
                    elif mode == "stale_challenge" and challenge_count == 1:
                        delivered_digest = old_challenge
                    elif mode == "wrong_artifact":
                        delivered_artifact = "00" * 32
                    elif mode not in ("actual", "stale_challenge"):
                        raise ValueError("unknown frozen negative-control mode")
                    reply = (b"HCSNFR01" + bytes.fromhex(delivered_digest) + bytes([code]) + bytes(3)
                             + struct.pack("<I", delivered_word) + bytes.fromhex(delivered_artifact))
                    journal(log, {"kind": "reply_sending", "original_challenge": digest,
                                  "delivered_challenge": delivered_digest, "delivered_word": delivered_word,
                                  "delivered_artifact": delivered_artifact, "reply_hex": reply.hex(),
                                  "reply_sha256": sha(reply), "intentional_mutation": mode != "actual"})
                    proc.stdin.write(reply)
                    proc.stdin.flush()
                    old_challenge = digest
                    challenge_count += 1
            proc.wait(timeout=max(0.01, deadline - time.monotonic()))
            stderr.flush()
            os.fsync(stderr.fileno())
            receipt.update(passed_transport=True, exit_code=proc.returncode)
    except Exception as error:
        receipt.update(exception=type(error).__name__, reason=str(error))
    finally:
        if proc is not None:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
                receipt["owned_rust_process_stopped_after_failure"] = True
            receipt["exit_code"] = proc.returncode
            if proc.stdin and not proc.stdin.closed:
                proc.stdin.close()
            if proc.stdout:
                proc.stdout.close()
        receipt.update(wall_seconds=time.monotonic() - started,
                       actual_native_started=native.started - before_started,
                       actual_native_completed=len(native.calls) - before_completed,
                       controller_challenges=challenge_count)
        if not receipt["passed_transport"]:
            write_new(output / "UNRESOLVED_PHYSICAL_PREFIX.json", json_bytes(unresolved_prefix(records)))
        write_new(output / "RECORDS.json", json_bytes(records))
        write_new(output / "EXECUTION.json", json_bytes(receipt))
    if not receipt["passed_transport"]:
        raise RuntimeError("first case transport failed; its original prefix was preserved")
    return records, receipt
