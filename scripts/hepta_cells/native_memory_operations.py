"""Durable research adapter for the qualification memory-cell owner CLI.

Completed receipts can be read without inference. Interrupted executions with
no complete receipt remain UNKNOWN and fence subsequent operations. The store
is trusted private local state, not a new source of serving authority.
"""

import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import time
import uuid

PRODUCT_COMMIT = "e20ab931d1ebe5c4facf218a1e08df998b90c58c"
COMPILER_COMMIT = "ef784f65c50bcc3c72ffffbb715caadcf0f96b44"
REQUEST_FIELDS = {
    "operation_id",
    "request_id",
    "partition_digest",
    "epoch",
    "native_component_digest",
    "caller_component_digest",
    "features_q12",
    "wall_budget_seconds",
    "logical_work_budget",
}


def encode(value):
    return (
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def bounded(path, cap):
    with Path(path).open("rb") as stream:
        raw = stream.read(cap + 1)
    if len(raw) > cap:
        raise ValueError("file exceeds contract bound")
    return raw


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def publish(path, raw, mode=0o600):
    """Publish a complete new immutable file; never replace an existing receipt."""
    temporary = path.with_name(".pending-" + uuid.uuid4().hex)
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
        sync_directory(path.parent)


def valid_digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def valid_id(value):
    return (
        isinstance(value, str)
        and 0 < len(value) <= 128
        and value.isascii()
        and all(char.isalnum() or char in "._:-" for char in value)
    )


@contextmanager
def locked(root, *, exclusive):
    with (root / "lock").open("rb") as lock:
        fcntl.flock(
            lock, (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB
        )
        yield


def work_units(shape):
    n, h, bits = shape
    return 2 * (n * h + (h + 1) * bits)


def initialize(
    root,
    binary,
    model,
    manifest,
    build_evidence,
    partition_digest,
    epoch,
    caller_component_digest,
):
    if (
        not all(valid_digest(x) for x in (partition_digest, caller_component_digest))
        or type(epoch) is not int
        or epoch < 0
    ):
        raise ValueError("invalid partition, caller component, or epoch")
    inputs = {
        "driver": bounded(binary, 256 << 20),
        "model.bin": bounded(model, 1116248),
        "manifest.json": bounded(manifest, 32768),
        "build-evidence.json": bounded(build_evidence, 4 << 20),
    }
    metadata = json.loads(inputs["manifest.json"])
    raw = inputs["model.bin"]
    if len(raw) < 24:
        raise ValueError("short HMCELL3 artifact")
    magic, version, n, h, bits, scale, count = struct.unpack("<8sHHHHII", raw[:24])
    if (magic, version, scale) != (b"HMCELL3\0", 1, 4096) or not (
        1 <= n <= 512 and 1 <= h <= 1024 and 1 <= bits <= 32
    ):
        raise ValueError("unsupported HMCELL3 shape or numeric profile")
    if count != (n + 1) * h + (h + 1) * bits or len(raw) != 24 + 2 * count:
        raise ValueError("artifact length mismatch")
    if metadata.get("schema") != "hepta.memory.native-model.v1" or metadata.get(
        "weights_sha256"
    ) != sha(raw):
        raise ValueError("manifest artifact binding mismatch")
    if [
        metadata.get(k) for k in ("input_dimension", "hidden_width", "output_bits")
    ] != [n, h, bits]:
        raise ValueError("manifest shape mismatch")
    root.mkdir(mode=0o700, parents=False, exist_ok=False)
    sync_directory(root.parent)
    (root / "operations").mkdir(mode=0o700)
    publish(root / "lock", b"")
    for name, data in inputs.items():
        publish(root / name, data, 0o700 if name == "driver" else 0o600)
    description = subprocess.run(
        [str(root / "driver"), "--describe"],
        capture_output=True,
        timeout=15,
        check=True,
    )
    descriptor = json.loads(description.stdout)
    if (
        descriptor.get("schema") != "hepta.memory.driver-profile.v1"
        or descriptor.get("driver_profile") != "hia-native"
    ):
        raise ValueError("a measured hia-native binary is required")
    if (
        descriptor.get("runtime_sha256") != sha(inputs["driver"])
        or descriptor.get("serving_admission") is not False
    ):
        raise ValueError("binary identity or authority mismatch")
    if descriptor.get("operation_id_replay") is not False or not valid_digest(
        descriptor.get("numeric_profile_sha256")
    ):
        raise ValueError("unexpected driver contract")
    native = {
        "schema": "hepta.memory.operation-component.v1",
        "descriptor": descriptor,
        "files": {name: sha(raw) for name, raw in inputs.items()},
        "adapter_sha256": sha(Path(__file__).read_bytes()),
        "shape": [n, h, bits],
        "partition_digest": partition_digest,
        "epoch": epoch,
        "product_base_commit": PRODUCT_COMMIT,
        "compiler_commit": COMPILER_COMMIT,
        "build_evidence_role": "host-retained provenance; not independent execution authority",
    }
    identity = {
        "native": native,
        "native_component_digest": sha(encode(native)),
        "caller_component_digest": caller_component_digest,
    }
    publish(root / "identity.json", encode(identity))
    return identity


def load_identity(root):
    identity = json.loads(bounded(root / "identity.json", 32768))
    native = identity["native"]
    if identity["native_component_digest"] != sha(encode(native)) or native[
        "adapter_sha256"
    ] != sha(Path(__file__).read_bytes()):
        raise ValueError("adapter or enrolled identity changed")
    return identity


def validate_request(request, identity):
    native = identity["native"]
    if set(request) != REQUEST_FIELDS or not all(
        valid_id(request[k]) for k in ("operation_id", "request_id")
    ):
        raise ValueError("invalid request shape or identity")
    if any(
        request[k] != identity[k]
        for k in ("native_component_digest", "caller_component_digest")
    ):
        raise ValueError("component mapping mismatch")
    if (
        request["partition_digest"] != native["partition_digest"]
        or type(request["epoch"]) is not int
        or request["epoch"] != native["epoch"]
    ):
        raise ValueError("partition or epoch mismatch")
    features = request["features_q12"]
    if (
        not isinstance(features, list)
        or len(features) != native["shape"][0]
        or any(type(x) is not int or not -4096 <= x <= 4096 for x in features)
    ):
        raise ValueError("invalid Q12 features")
    budget = request["wall_budget_seconds"]
    if type(budget) not in (int, float) or not 0 < budget <= 120:
        raise ValueError("invalid execution wall budget")
    if type(request["logical_work_budget"]) is not int or request[
        "logical_work_budget"
    ] < work_units(native["shape"]):
        raise ValueError("logical work budget cannot cover two Q12 predictions")


def observe(directory):
    complete = directory / "complete.json"
    if complete.is_file():
        raw = bounded(complete, 131072)
        return {
            "state": "completed",
            "receipt_sha256": sha(raw),
            "receipt": json.loads(raw),
        }
    if (directory / "intent.json").is_file():
        value = {
            "state": "UNKNOWN",
            "intent_sha256": sha(bounded(directory / "intent.json", 32768)),
            "reexecution_permitted": False,
            "original_cost": None,
        }
        if (directory / "attempt.json").is_file():
            value["original_cost"] = json.loads(
                bounded(directory / "attempt.json", 32768)
            )
        return value
    return {"state": "absent"}


def readback(root, operation_id):
    if not valid_id(operation_id):
        raise ValueError("invalid operation id")
    with locked(root, exclusive=False):
        return retained(
            root / "operations" / sha(operation_id.encode()), load_identity(root)
        )


def retained(directory, identity):
    result = observe(directory)
    if result["state"] == "completed":
        receipt = result["receipt"]
        request = receipt["request"]
        validate_request(request, identity)
        if any(
            receipt[k] != identity[k]
            for k in ("native_component_digest", "caller_component_digest")
        ):
            raise ValueError("retained component mapping mismatch")
        if bounded(directory / "intent.json", 32768) != encode(
            request
        ) or directory.name != sha(request["operation_id"].encode()):
            raise ValueError("retained operation binding mismatch")
        cost = receipt["original_cost"]
        for name, key in (
            ("result.stdout", "stdout_sha256"),
            ("result.stderr", "stderr_sha256"),
        ):
            if sha(bounded(directory / name, 131072)) != cost[key]:
                raise ValueError("retained raw result mismatch")
        if (
            json.loads(bounded(directory / "result.stdout", 131072))
            != receipt["raw_output"]
        ):
            raise ValueError("retained structured output mismatch")
        if (
            type(cost["elapsed_ns"]) is not int
            or cost["elapsed_ns"] <= 0
            or cost["work_units"] != work_units(identity["native"]["shape"])
        ):
            raise ValueError("retained original cost mismatch")
    return result


def execute(root, request, *, fault="none"):
    with locked(root, exclusive=True):
        identity = load_identity(root)
        native = identity["native"]
        validate_request(request, identity)
        for name, expected in native["files"].items():
            if sha(bounded(root / name, 256 << 20)) != expected:
                raise ValueError("enrolled component file changed")
        directory = root / "operations" / sha(request["operation_id"].encode())
        intent = encode(request)
        if (directory / "intent.json").is_file():
            if bounded(directory / "intent.json", 32768) != intent:
                raise ValueError("operation id reused with different input")
            return retained(directory, identity)
        operations = list((root / "operations").iterdir())
        if len(operations) >= 1024:
            raise ValueError("operation capacity reached")
        previous = None
        for prior in operations:
            prior_result = retained(prior, identity)
            if prior_result["state"] != "completed":
                raise ValueError("an unfinished operation fences the owner")
            record = prior_result["receipt"]
            if record["request"]["request_id"] == request["request_id"]:
                raise ValueError("request id already belongs to another operation")
            output = record["raw_output"]
            if (
                previous is None
                or output["sequence_after"] > previous["sequence_after"]
            ):
                previous = output
        directory.mkdir(mode=0o700)
        sync_directory(directory.parent)
        publish(directory / "intent.json", intent)
        query = encode({"queries_q12": [request["features_q12"]]})
        publish(directory / "queries.json", query)
        command = [
            str(root / "driver"),
            str(root / "model.bin"),
            str(root / "manifest.json"),
            str(directory / "queries.json"),
            str(root / "native-state"),
            "recover" if previous else "bootstrap",
        ]
        started = time.monotonic_ns()
        try:
            process = subprocess.run(
                command, capture_output=True, timeout=request["wall_budget_seconds"]
            )
            stdout, stderr, exit_code = (
                process.stdout,
                process.stderr,
                process.returncode,
            )
        except subprocess.TimeoutExpired as error:
            stdout, stderr, exit_code = error.stdout or b"", error.stderr or b"", None
        elapsed = time.monotonic_ns() - started
        cost = {
            "elapsed_ns": elapsed,
            "exit_code": exit_code,
            "timed_out": exit_code is None,
            "stdout_sha256": sha(stdout),
            "stderr_sha256": sha(stderr),
            "work_units": None,
            "reserved_work_units": work_units(native["shape"]),
            "scope": "original child execution including startup and output; excludes adapter persistence, enrollment, readback and other system costs",
        }
        publish(directory / "result.stdout", stdout)
        publish(directory / "result.stderr", stderr)
        publish(directory / "attempt.json", encode(cost))
        if fault == "after_child":
            os._exit(72)
        if exit_code != 0:
            return observe(directory)
        return complete_result(
            directory, identity, request, query, previous, stdout, cost, fault
        )


def complete_result(directory, identity, request, query, previous, stdout, cost, fault):
    native = identity["native"]
    output = json.loads(stdout)
    expected = {
        "schema": "hepta.memory.native-qualification.v1",
        "driver_profile": "hia-native",
        "runtime_sha256": native["files"]["driver"],
        "weights_sha256": native["files"]["model.bin"],
        "manifest_sha256": native["files"]["manifest.json"],
        "queries_sha256": sha(query),
        "numeric_profile_sha256": native["descriptor"]["numeric_profile_sha256"],
        "sequence_before": 0 if previous is None else previous["sequence_after"],
        "calibration_admitted": False,
        "owner_executions": 1,
        "diagnostic_parameter_reads": 1,
    }
    if (
        any(output.get(k) != v for k, v in expected.items())
        or len(output.get("reads", [])) != 1
    ):
        raise ValueError("owner result did not bind the enrolled request")
    row = output["reads"][0]
    before = "0" * 64 if previous is None else previous["checkpoint_after"]
    if (
        output["sequence_after"] != expected["sequence_before"] + 1
        or row["sequence"] != output["sequence_after"]
        or row["checkpoint_before"] != before
        or row["checkpoint_after"] != output["checkpoint_after"]
        or row["owner_abstain"] is not True
        or row["authority_granted"] is not False
    ):
        raise ValueError("owner continuity or authority mismatch")
    if (
        previous
        and output["host_selection_sha256"] != previous["host_selection_sha256"]
    ):
        raise ValueError("host selection changed")
    cost = dict(
        cost,
        work_units=work_units(native["shape"]),
        work_unit_definition="2*(n*h+(h+1)*bits) dense multiply-accumulate pairs; not FLOPs",
        extra_bias_scale_terms=2 * native["shape"][1],
        extra_hard_clips=2 * native["shape"][1],
    )
    receipt = {
        "schema": "hepta.memory.durable-operation.v1",
        "native_component_digest": identity["native_component_digest"],
        "caller_component_digest": identity["caller_component_digest"],
        "request": request,
        "raw_output": output,
        "original_cost": cost,
        "raw_files": {"stdout": "result.stdout", "stderr": "result.stderr"},
        "scope": "qualification-only; no serving admission; no automatic UNKNOWN recovery",
    }
    publish(directory / "complete.json", encode(receipt))
    if fault == "after_complete":
        os._exit(71)
    return observe(directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init")
    for option in ("binary", "model", "manifest", "build-evidence"):
        init.add_argument("--" + option, type=Path, required=True)
    init.add_argument("--partition-digest", required=True)
    init.add_argument("--caller-component-digest", required=True)
    init.add_argument("--epoch", type=int, required=True)
    run = commands.add_parser("execute")
    run.add_argument("--request", type=Path, required=True)
    run.add_argument(
        "--fault",
        choices=("none", "after_child", "after_complete"),
        default="none",
        help="research crash injection; never a serving setting",
    )
    read = commands.add_parser("readback")
    read.add_argument("--operation-id", required=True)
    args = parser.parse_args()
    root = args.store.resolve()
    if args.command == "init":
        result = initialize(
            root,
            args.binary,
            args.model,
            args.manifest,
            args.build_evidence,
            args.partition_digest,
            args.epoch,
            args.caller_component_digest,
        )
    elif args.command == "execute":
        result = execute(
            root, json.loads(bounded(args.request, 32768)), fault=args.fault
        )
    else:
        result = readback(root, args.operation_id)
    print(encode(result).decode(), end="", flush=True)


if __name__ == "__main__":
    main()
