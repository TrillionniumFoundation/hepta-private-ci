"""One fresh Gram OR pullback; no reference candidate, CLI, or model access."""
import argparse
import os
from pathlib import Path
import platform
import resource
import sys
import time

import numpy as np
import column_reference as reference
import column_wire as wire


def execute(packet, request, admission):
    started, cpu = time.monotonic(), time.process_time()
    owner = request.get("owner_id")
    wire.need(type(owner) is int and owner in (0, 1), "owner_id")
    columns = [owner * 64, (owner + 1) * 64]
    wire.need(packet.get("schema") == "pft.parameter-column.packet.v1"
              and set(packet) == {"schema", "run_id", "owner_id", "columns", "A", "parent"}, "packet_schema")
    wire.need(request.get("schema") == "pft.parameter-column.request.v1"
              and request.get("phase") in ("gram", "update"), "request_schema")
    for key, value in (("run_id", request["run_id"]), ("owner_id", owner), ("columns", columns)):
        wire.need(packet.get(key) == value and request.get(key) == value, "packet_request_identity")
    wire.need(request["packet_sha256"] == wire.sha(wire.canonical(packet))
              and request["source_freeze_sha256"] == admission["freeze_sha256"], "request_source_or_packet")
    a = wire.decode(packet["A"], (18, 64), "<f8")
    parent = wire.decode(packet["parent"], (2, 64), "<f4")
    if request["phase"] == "gram":
        wire.need(request.get("dual_sha256") is None and "dual" not in request, "early_dual_forbidden")
        gram, computation = reference.owner_gram(a)
        arrays = {"K": wire.encode(gram)}
    else:
        dual = wire.decode(request["dual"], (18, 2), "<f8")
        wire.need(request["dual_sha256"] == request["dual"]["sha256"], "dual_hash_mismatch")
        update, installed, computation = reference.owner_pullback(a, dual, parent)
        arrays = {"U": wire.encode(update), "installed": wire.encode(installed)}
    response = {"schema": "pft.parameter-column.owner-response.v1", "complete": True,
        **{key: request[key] for key in ("run_id", "phase", "owner_id", "columns", "packet_sha256", "dual_sha256")},
        "source_freeze_sha256": admission["freeze_sha256"], "request_sha256": wire.sha(wire.canonical(request)),
        "arrays": arrays, "computation": computation,
        "cost": {"execute_wall_seconds": time.monotonic() - started,
                 "execute_cpu_seconds": time.process_time() - cpu,
                 "since_source_gate_wall_seconds": time.monotonic() - admission["started"],
                 "since_source_gate_cpu_seconds": time.process_time() - admission["cpu_started"],
                 "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                 "scope": "Source admission/import through response creation; full process is in transport receipt"},
        "runtime": {"python": platform.python_version(), "numpy": np.__version__,
                    "host_name_sha256": wire.sha(platform.node().encode()), "pid": os.getpid(),
                    "threads_environment": {k: os.environ.get(k) for k in
                        ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")}},
        "new_model_forward_calls": 0, "new_reverse_autograd_calls": 0}
    wire.need(len(wire.canonical(response)) <= 16384, "owner_response_extent")
    return response


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--packet", required=True)
    parser.add_argument("--request", required=True)
    parser.add_argument("--request-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    request_raw = wire.read(Path(args.request), 32768)
    wire.need(wire.sha(request_raw) == args.request_sha256, "request_file_hash")
    request = wire.parse(request_raw)
    packet_raw = wire.read(Path(args.packet), 32768)
    wire.need(wire.sha(packet_raw) == request["packet_sha256"], "packet_file_hash")
    response = execute(wire.parse(packet_raw), request, sys._pft_column_source_admission)
    artifact = wire.write_new(Path(args.output), wire.canonical(response), 16384)
    print(wire.canonical({"complete": True, "response": artifact}).decode(), end="")
    return 0
