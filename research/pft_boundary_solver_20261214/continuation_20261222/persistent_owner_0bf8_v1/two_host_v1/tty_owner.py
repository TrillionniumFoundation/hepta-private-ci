"""One bounded persistent owner on one Runtime-owned PTY; no third-party deps."""
import argparse
import json
import os
import platform
import select
import sys
import termios
import time
import tty
from pathlib import Path

from math_core import MAX_LINE, decode, digest, encode, evaluate, matrix_payload, matrix_values, validate


def run(args):
    begun, cpu_begun = time.monotonic(), time.process_time()
    if not os.isatty(0) or not os.isatty(1):
        raise ValueError("REAL_PTY_REQUIRED")
    old = termios.tcgetattr(0)
    tty.setraw(0)
    os.set_blocking(0, False)
    os.set_blocking(1, False)
    raw = Path(args.shard).read_bytes()
    if digest(raw) != args.shard_sha:
        raise ValueError("SHARD_IDENTITY")
    document = json.loads(raw)
    if document["owner"] != args.owner or document["owners"] != 2:
        raise ValueError("PARTITION_IDENTITY")
    data = document["data"]
    shape = document["shape"]
    validate(data, shape)
    identities = {"owner": args.owner, "model_id": args.model_id, "session": args.session}
    seq, expected, calls, prior, cached = 0, 0, 0, None, None
    input_bytes, output_bytes, buffer = 0, 0, bytearray()
    boot = Path("/proc/sys/kernel/random/boot_id").read_bytes()

    def write_line(line):
        raw_line, offset = line.encode("ascii"), 0
        deadline = min(begun + args.lifetime, time.monotonic() + 30)
        while offset < len(raw_line):
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError("OWNER_WRITE_BOUND")
            _, writable, _ = select.select([], [1], [], left)
            if not writable:
                raise TimeoutError("OWNER_WRITE_BOUND")
            try:
                offset += os.write(1, raw_line[offset:offset + 65536])
            except BlockingIOError:
                continue

    def send(value):
        nonlocal seq, output_bytes
        value = {**identities, **value, "sequence": seq}
        line = encode(value)
        write_line(line)
        output_bytes += len(line)
        seq += 1
        return line

    try:
        send({"kind": "ready", "pid": os.getpid(), "python": platform.python_version(),
              "backend": "stdlib-scalar-f64", "hostname_sha256": digest(platform.node().encode()),
              "boot_sha256": digest(boot), "shard_sha256": args.shard_sha,
              "source": {p: digest(Path(__file__).with_name(p).read_bytes()) for p in ("tty_owner.py", "math_core.py")},
              "startup_wall": time.monotonic() - begun, "startup_cpu": time.process_time() - cpu_begun})
        while True:
            if time.monotonic() >= begun + args.lifetime:
                raise TimeoutError("OWNER_LIFETIME_BOUND")
            deadline = min(begun + args.lifetime, time.monotonic() + args.idle)
            while b"\n" not in buffer:
                left = deadline - time.monotonic()
                if left <= 0:
                    raise TimeoutError("OWNER_BOUND_REACHED")
                ready, _, _ = select.select([0], [], [], left)
                if not ready:
                    raise TimeoutError("OWNER_IDLE_BOUND")
                try:
                    chunk = os.read(0, 65536)
                except BlockingIOError:
                    continue
                if not chunk:
                    raise EOFError("OWNER_INPUT_EOF")
                input_bytes += len(chunk)
                buffer.extend(chunk)
                if len(buffer) > MAX_LINE:
                    raise ValueError("INPUT_LINE_BOUND")
            raw_line, _, remaining = buffer.partition(b"\n")
            buffer = bytearray(remaining)
            request = decode(raw_line.decode("ascii") + "\n")
            if any(request.get(k) != v for k, v in identities.items()):
                send({"kind": "rejected", "reason": "IDENTITY_MISMATCH"})
                continue
            command = request.get("command")
            if command in ("stop", "abort"):
                success = command == "stop" and expected == args.steps
                send({"kind": "terminal", "completed": success, "completed_rounds": expected,
                      "compute_calls": calls, "owner_wall_before_terminal": time.monotonic() - begun,
                      "owner_cpu_before_terminal": time.process_time(), "input_bytes": input_bytes,
                      "output_bytes_before_terminal": output_bytes})
                return 0 if success else 2
            if command != "evaluate":
                send({"kind": "rejected", "reason": "BAD_COMMAND"})
                continue
            b = matrix_values(request["parameters"])
            if [len(b), len(b[0])] != shape or type(request.get("round")) is not int:
                raise ValueError("BAD_PARAMETER_SHAPE_OR_ROUND")
            identity = (request["round"], request["parameters"]["sha256"])
            if identity == prior:
                write_line(cached)
                output_bytes += len(cached)
                continue
            if request["round"] != expected or expected >= args.steps:
                send({"kind": "rejected", "reason": "ROUND_CONFLICT_OR_ORDER"})
                continue
            wall, cpu = time.monotonic(), time.process_time()
            loss, gradient = evaluate(b, data)
            elapsed, used = time.monotonic() - wall, time.process_time() - cpu
            calls += 1
            cached = send({"kind": "gradient", "round": expected, "parameter_sha256": identity[1],
                           "local_loss": loss, "gradient": matrix_payload(gradient),
                           "kernel_wall": elapsed, "kernel_cpu": used, "compute_calls": calls})
            prior, expected = identity, expected + 1
    except Exception as exc:
        send({"kind": "failure", "error_type": type(exc).__name__, "completed_rounds": expected})
        raise
    finally:
        termios.tcsetattr(0, termios.TCSANOW, old)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("shard", "shard-sha", "model-id", "session"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--owner", type=int, choices=(0, 1), required=True)
    parser.add_argument("--steps", type=int, default=24)
    parser.add_argument("--idle", type=int, default=600)
    parser.add_argument("--lifetime", type=int, default=3600)
    arguments = parser.parse_args()
    if not 1 <= arguments.steps <= 64 or not 1 <= arguments.idle <= 600 or not 1 <= arguments.lifetime <= 3600:
        raise ValueError("INVALID_LIFETIME_BUDGET")
    raise SystemExit(run(arguments))
