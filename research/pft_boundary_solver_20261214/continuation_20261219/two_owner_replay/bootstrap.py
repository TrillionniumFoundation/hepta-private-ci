"""Execute one bounded owner phase from a JSON stdin envelope, without a shell."""

import hashlib
import importlib.util
import json
import os
import platform
import resource
import sys
import time
from pathlib import Path


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write_new(path, raw):
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def main():
    start = time.perf_counter()
    resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4194304, 4194304))
    allowed = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {min(allowed)})
    envelope_raw = sys.stdin.buffer.read(1048577)
    if len(envelope_raw) > 1048576:
        raise ValueError("stdin envelope too large")
    env = json.loads(envelope_raw)
    if env["task"] != "pft-owner-replay-20261219-c51f8ab4" or env["owner"] not in ("owner0", "owner1"):
        raise ValueError("unexpected task identity")
    if digest(platform.node().encode()) != env["expected_hostname_sha256"]:
        raise ValueError("unexpected physical host binding")
    base = Path.home() / env["task"]
    owner_dir = base / env["owner"]
    if env["phase"] == 1:
        base.mkdir(mode=0o700, exist_ok=False)
        owner_dir.mkdir(mode=0o700, exist_ok=False)
    elif env["phase"] != 2 or not owner_dir.is_dir() or owner_dir.is_symlink() or base.is_symlink():
        raise ValueError("missing or invalid retained owner directory")
    os.chdir(owner_dir)
    for filename in ("owner_worker.py", "protocol.json", "shard.json"):
        item = env["files"][filename]
        path = owner_dir / filename
        if env["phase"] == 1:
            raw = item["utf8"].encode("utf-8")
            if digest(raw) != item["sha256"]:
                raise ValueError("envelope file identity mismatch")
            write_new(path, raw)
        else:
            if path.is_symlink() or not path.is_file() or digest(path.read_bytes()) != item["sha256"]:
                raise ValueError("retained file identity mismatch")
    message_raw = None
    if env["phase"] == 2:
        message_raw = env["message"]["utf8"].encode("utf-8")
        if digest(message_raw) != env["message"]["sha256"]:
            raise ValueError("coordinator message identity mismatch")
        message = json.loads(message_raw)
        own_phase1 = (owner_dir / "phase1_result.json").read_bytes()
        if digest(own_phase1) != message["phase1_result_sha256"][env["owner"]]:
            raise ValueError("second phase does not bind retained phase one")
        write_new(owner_dir / "phase2_message.json", message_raw)
    write_new(owner_dir / ("phase%d_envelope.json" % env["phase"]), envelope_raw)
    spec = importlib.util.spec_from_file_location("owner_worker", owner_dir / "owner_worker.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = module.run(env["phase"], (owner_dir / "shard.json").read_bytes(),
                        (owner_dir / "protocol.json").read_bytes(), message_raw)
    result["worker_source_sha256"] = env["files"]["owner_worker.py"]["sha256"]
    result["envelope_sha256"] = digest(envelope_raw)
    result["envelope_bytes"] = len(envelope_raw)
    result["limits"] = {"cpu_affinity_count": len(os.sched_getaffinity(0)),
                        "cpu_seconds_hard": resource.getrlimit(resource.RLIMIT_CPU)[1],
                        "address_space_bytes_hard": resource.getrlimit(resource.RLIMIT_AS)[1]}
    result["bootstrap_wall_before_result_serialization_seconds"] = time.perf_counter() - start
    result_raw = module.canonical(result)
    write_new(owner_dir / ("phase%d_result.json" % env["phase"]), result_raw)
    sys.stdout.buffer.write(result_raw)
    sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
