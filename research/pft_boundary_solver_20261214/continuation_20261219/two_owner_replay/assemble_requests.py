"""Build private structured runtime requests from frozen sources and probe evidence.

Never contacts a host. Executable paths and physical-host bindings remain in the
private request artifacts, not the public protocol or numeric summary.
"""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from owner_worker import canonical, digest


def dto(result):
    if result.get("structuredContent") is not None:
        return result["structuredContent"]
    return json.loads(next(x["text"] for x in result["content"] if x["type"] == "text"))


def new_file(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", type=int, choices=(1, 2))
    parser.add_argument("--private-dir", type=Path, required=True)
    parser.add_argument("--public-dir", type=Path, required=True)
    args = parser.parse_args()
    private, public = args.private_dir, args.public_dir
    source_dir = Path(__file__).parent
    freeze_raw = (public / "FREEZE_MANIFEST.json").read_bytes()
    freeze = json.loads(freeze_raw)
    for filename, expected in freeze["source_sha256"].items():
        if digest((source_dir / filename).read_bytes()) != expected:
            raise ValueError("frozen source changed")
    protocol_raw = (public / "PROTOCOL_FROZEN.json").read_bytes()
    if digest(protocol_raw) != freeze["protocol_sha256"]:
        raise ValueError("frozen protocol changed")
    protocol = json.loads(protocol_raw)
    probe_raw = (private / "ENV_PROBES.json").read_bytes()
    probes = json.loads(probe_raw)
    starts = {x["value"]["host"]: x["value"] for x in probes["starts"]}
    envs = {}
    for item in probes["observations"]:
        record = item["value"]
        status = dto(record["status"])
        if status["state"] != "succeeded" or status["exit_code"] != 0:
            raise ValueError("environment probe not completed")
        output = bytes.fromhex(dto(record["read"])["stdout"]["bytes_hex"])
        envs[record["host"]] = json.loads(output)
    if set(envs) != {"rog", "x230"} or envs["rog"]["hostname_sha256"] == envs["x230"]["hostname_sha256"]:
        raise ValueError("unexpected host selection")
    bootstrap = (source_dir / "bootstrap.py").read_text()
    pins = {}
    for owner, host in [("owner0", "rog"), ("owner1", "x230")]:
        shard_raw = (private / (owner + "_shard.json")).read_bytes()
        if digest(shard_raw) != freeze["shards"][owner]["sha256"]:
            raise ValueError("frozen shard changed")
        sources = {"owner_worker.py": (source_dir / "owner_worker.py").read_bytes(),
                   "protocol.json": protocol_raw, "shard.json": shard_raw}
        files = {name: {"sha256": digest(raw), **({"utf8": raw.decode()} if args.phase == 1 else {})}
                 for name, raw in sources.items()}
        envelope = {"task": protocol["task"], "phase": args.phase, "owner": owner,
                    "expected_hostname_sha256": envs[host]["hostname_sha256"], "files": files,
                    "freeze_manifest_sha256": digest(freeze_raw)}
        if args.phase == 2:
            message_raw = (private / (owner + "_phase2_message.json")).read_bytes()
            message_freeze = json.loads((public / "PHASE2_INPUTS_FROZEN.json").read_bytes())
            if digest(message_raw) != message_freeze["messages"][owner]["sha256"]:
                raise ValueError("frozen derived message changed")
            envelope["message"] = {"utf8": message_raw.decode(), "sha256": digest(message_raw)}
        stdin_raw = canonical(envelope)
        request = {"host": host, "executable": starts[host]["request"]["executable"],
                   "args": ["-c", bootstrap], "stdin": stdin_raw.decode(),
                   "idempotency_key": protocol["task"] + "-" + owner + "-phase" + str(args.phase) + "-v1",
                   "env": {"PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1", "OPENBLAS_NUM_THREADS": "1",
                           "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"},
                   "cpu_quota_percent": 100, "memory_max_bytes": 536870912, "timeout_seconds": 120, "nice": 10}
        request_raw = canonical(request)
        filename = owner + "_phase" + str(args.phase) + "_request.json"
        new_file(private / filename, request_raw)
        pins[owner] = {"request_sha256": digest(request_raw), "stdin_sha256": digest(stdin_raw),
                       "stdin_utf8_bytes": len(stdin_raw), "serialized_argument_json_bytes": len(request_raw),
                       "bootstrap_source_utf8_bytes": len(bootstrap.encode()),
                       "idempotency_key": request["idempotency_key"]}
    dispatch = {"schema": "hepta.pft.two-owner-dispatch-freeze.v1", "phase": args.phase,
                "frozen_at_utc": datetime.now(timezone.utc).isoformat(), "requests": pins,
                "builder_source_sha256": digest(Path(__file__).read_bytes()),
                "freeze_manifest_sha256": digest(freeze_raw), "probe_evidence_sha256": digest(probe_raw),
                "phase_inputs_frozen_before_launch": True,
                "byte_scope": "Actual UTF-8 stdin/application arguments; protocol framing and physical network bytes are not observable."}
    new_file(public / ("PHASE%d_DISPATCH_FROZEN.json" % args.phase), canonical(dispatch))
    print(json.dumps({"phase": args.phase, "requests_frozen": list(pins),
                      "stdin_utf8_bytes": {o: pins[o]["stdin_utf8_bytes"] for o in pins}}, indent=2))


if __name__ == "__main__":
    main()
