"""One centralized stdlib-kernel reference, normally run on owner 0's host."""
import argparse
import json
import math
import os
import platform
import time
import tty
from pathlib import Path

from math_core import digest, encode, evaluate, matrix_payload, validate


def main(args):
    begun, cpu = time.monotonic(), time.process_time()
    if os.isatty(0):
        tty.setraw(0)
    model = json.loads(Path(args.model).read_bytes())
    raw = Path(args.data).read_bytes()
    if digest(raw) != model["full_json_sha256"]:
        raise ValueError("REFERENCE_DATA_IDENTITY")
    full = json.loads(raw)
    data, shape = full["data"], full["shape"]
    validate(data, shape)
    b = [[0.] * shape[1] for _ in range(shape[0])]
    trajectory = [matrix_payload(b)]
    kernel_wall, kernel_cpu = time.monotonic(), time.process_time()
    for _ in range(model["steps"]):
        _, gradient = evaluate(b, data, model["mu"])
        b = [[x - model["step"] * g for x, g in zip(row, grad)] for row, grad in zip(b, gradient)]
        trajectory.append(matrix_payload(b))
    kernel_wall, kernel_cpu = time.monotonic() - kernel_wall, time.process_time() - kernel_cpu
    loss, gradient = evaluate(b, data, model["mu"])
    result = {"owner": "central", "model_id": model["model_id"], "session": model["session"],
              "kind": "reference", "sequence": 0, "completed": True, "steps": model["steps"],
              "pid": os.getpid(), "python": platform.python_version(), "backend": "stdlib-scalar-f64",
              "hostname_sha256": digest(platform.node().encode()),
              "boot_sha256": digest(Path("/proc/sys/kernel/random/boot_id").read_bytes()),
              "shard_sha256": model["full_json_sha256"],
              "source": {n: digest(Path(__file__).with_name(n).read_bytes()) for n in ("math_core.py", "reference.py")},
              "trajectory": trajectory, "final_objective": loss,
              "final_gradient_norm": math.sqrt(math.fsum(x * x for row in gradient for x in row)),
              "kernel_loop_wall": kernel_wall, "kernel_loop_cpu": kernel_cpu,
              "process_wall_before_final_frame": time.monotonic() - begun,
              "process_cpu_before_final_frame": time.process_time()}
    print(encode(result), end="", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--data", required=True)
    main(parser.parse_args())
