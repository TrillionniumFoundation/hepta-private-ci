"""Pure receipt bindings. No dot products, native loading, or model execution."""
from pathlib import Path
import hashlib
import json
import os
import platform
import struct
import sys

Q = 1 << 24
BOUND = 8 * Q
RAW_BOUND = 1 << 62
NAMES = ("gate", "start", "next0", "next1", "start_alt")
SOURCE_COMMIT = "b8cc0561807c4c3e4e98cadd1871edd2a89d6843"
PRIOR_REQUEST = "pft-q24-crosshost-20261214-b8cc-r1"
REQUEST = "pft-hia-native-twohost-b8cc-7757261f-20261214-r1"
NATIVE_SHA = "7757261f0ddaaf2b78c11ec26b3a44c9250436d8878c216e2bc9342f65ae9f2d"
FILES = {
    "gate": "b9b009eea5bed8c444a2ef064ac2455d16b7e3f051319d96be0d2f36f58c2eda",
    "start": "b5d5287d22e4bdf02fe6edaa90209f66caef3d171cdb0960cd619c4c13594c2d",
    "next0": "e2acffb1cbed06efb3981cabfa795eb651f509d8b7dd586fefe28d4802c199ea",
    "next1": "bc83f5485c5209ef490c1ba1edb6e38f382d5cc430d5088f56cb87397ec0272a",
    "start_alt": "2882dab10eb91a3167e3bffd04da7e3dd5490a5f7de2164824297c165c84861c",
}
ASSIGNMENTS = {"left": ("rog", 0, 256), "right": ("ai395", 256, 512)}


def require(ok, code):
    if not ok:
        raise ValueError(code)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def strict_json(raw):
    def unique(pairs):
        out = {}
        for key, value in pairs:
            require(key not in out, "DUPLICATE_JSON_KEY")
            out[key] = value
        return out
    def bad_constant(value):
        raise ValueError("NONFINITE_JSON_CONSTANT:" + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad_constant)


def u64(value):
    return struct.pack(">Q", value)


def ivec(values):
    require(all(type(v) is int and -(1 << 63) <= v < (1 << 63) for v in values),
            "EXACT_I64_VECTOR")
    return u64(len(values)) + b"".join(struct.pack(">q", v) for v in values)


def seal(body):
    return {"body": body, "sha256": sha(canonical(body))}


def unseal(receipt):
    require(type(receipt) is dict and set(receipt) == {"body", "sha256"},
            "RECEIPT_SHAPE")
    require(receipt["sha256"] == sha(canonical(receipt["body"])), "RECEIPT_HASH")
    return receipt["body"]


def decimal(value, bound=RAW_BOUND):
    require(type(value) is str, "EXACT_DECIMAL_INTEGER")
    try:
        parsed = int(value)
    except (ValueError, TypeError):
        raise ValueError("EXACT_DECIMAL_INTEGER") from None
    require(str(parsed) == value and abs(parsed) <= bound, "EXACT_DECIMAL_INTEGER")
    return parsed


def new_bytes(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb", buffering=0) as stream:
        view = memoryview(raw)
        while view:
            count = stream.write(view)
            if not count:
                raise OSError("zero-length write")
            view = view[count:]
        os.fsync(stream.fileno())
    return {"bytes": len(raw), "sha256": sha(raw)}


def new_json(path, value):
    return new_bytes(path, canonical(value) + b"\n")


def context(name, data, case_index, request=REQUEST):
    index = NAMES.index(name)
    n, actions = data["cols"], data["actions"]
    weights = data["weights"][:(actions + 2) * n]
    bias = data["weights"][(actions + 2) * n:]
    cell = ("cell:" + str(index)).encode()
    encoder = hashlib.sha256(("isolated-head-" + str(index)).encode()).digest()
    encoded = (b"hepta.neuron.cell-head.v1" + u64(len(cell)) + cell + u64(1)
               + encoder + u64(n) + u64(actions) + struct.pack(">q", 0)
               + ivec(weights) + ivec(bias))
    features = data["cases"][case_index]["features"]
    result = {
        "fixture": name, "case_index": case_index, "fixture_sha256": FILES[name],
        "source_commit": SOURCE_COMMIT, "work_request_id": request,
        "native_request_id": "execution:" + str(index) + "-" + str(case_index),
        "cell_id": cell.decode(), "generation": 1, "encoder_digest": encoder.hex(),
        "head_digest": sha(encoded), "parameter_payload_sha256": data["sha"],
        "input_digest": sha(b"hepta.neuron.shared-encoder.input.q24.v1" + ivec(features)),
        "feature_digest": sha(b"hepta.neuron.shared-encoder.feature.q24.v1" + ivec(features)),
        "bias_sha256": sha(ivec(bias)), "input_width": n,
        "row_count": actions + 2, "action_width": actions,
    }
    result["request_binding_sha256"] = sha(canonical(result))
    return result


def check_context(value):
    body = dict(value)
    digest = body.pop("request_binding_sha256")
    require(digest == sha(canonical(body)), "CONTEXT_HASH")
    require(body["work_request_id"] == REQUEST, "WORK_REQUEST")
    require(body["source_commit"] == SOURCE_COMMIT, "SOURCE_VERSION")
    require(body["generation"] == 1 and body["input_width"] == 512,
            "CONTEXT_DIMENSION_OR_GENERATION")


def slice_binding(weights, features, begin, end):
    return {
        "columns": [begin, end],
        "column_ids_sha256": sha(canonical(list(range(begin, end)))),
        "weight_slice_sha256": sha(ivec([v for row in weights for v in row])),
        "feature_slice_sha256": sha(ivec(features)),
        "worker_bias_contribution": "none",
    }


def identity():
    return {
        "system": platform.system(), "machine_arch": platform.machine(),
        "byteorder": sys.byteorder,
        "machine_id_sha256": sha(Path("/etc/machine-id").read_bytes().strip()),
        "hostname_sha256": sha(platform.node().encode()),
        "python_version": platform.python_version(),
        "python_executable_sha256": sha(Path(sys.executable).resolve().read_bytes()),
    }


def check_host(actual, expected):
    for key in ("system", "machine_arch", "byteorder", "machine_id_sha256",
                "hostname_sha256", "python_executable_sha256"):
        require(actual[key] == expected[key], "HOST_IDENTITY:" + key)
    require(actual["system"] == "Linux" and actual["machine_arch"] == "x86_64"
            and actual["byteorder"] == "little", "HOST_ABI")


def verified(root, phase, freeze_sha):
    root = Path(root)
    raw = (root / "freeze.json").read_bytes()
    require(sha(raw) == freeze_sha, "FREEZE_IDENTITY")
    freeze = strict_json(raw)
    require(freeze["schema"] == "pft-hia-native-twohost-freeze-v1", "FREEZE_SCHEMA")
    require(phase in ("left", "right", "aggregate"), "PHASE")
    for name in freeze["phase_files"][phase]:
        data = (root / name).read_bytes()
        item = freeze["files"][name]
        require(len(data) == item["bytes"] and sha(data) == item["sha256"],
                "FROZEN_FILE:" + name)
    require(sha((root / "native.so").read_bytes()) == NATIVE_SHA, "NATIVE_IDENTITY")
    plan = strict_json((root / "plan.json").read_bytes())
    require(plan["work_request_id"] == REQUEST and plan["native_sha256"] == NATIVE_SHA,
            "PLAN_IDENTITY")
    return freeze, plan
