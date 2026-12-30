"""Read-only audit primitives. Never import candidate, Torch, NumPy or a serializer."""
import hashlib
import json
import math
import os
from pathlib import Path
import time
import traceback

C = Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
A = C / "execution/shared_capture_joint_actual_rog_v1"
P = A / "public_review"
W = A / "shared_capture_joint_work"
OUT = C / "natural_inputs/shared_capture_actual_review_v2"
AXES = ("dense_macs", "neural_calls", "events", "output_bytes")
KINDS = ("image", "video")
COST = {
    "image.initialize": (254464, 1, 28, 0),
    "image.readout": (58368, 1, 0, 3136),
    "video.initialize": (729088, 1, 256, 0),
    "video.readout": (229376, 1, 0, 12288),
    "video.advance": (182272, 1, 64, 0),
}
ROUNDS = [["image.initialize", "video.initialize"],
          ["image.readout", "video.readout"], ["video.advance"],
          ["video.readout"], ["video.advance"], ["video.readout"],
          ["video.advance"], ["video.readout"]]
FULL = dict(zip(AXES, (2506240, 10, 476, 52288)))
RAW = ("image.derived.u8", "video.context.u8")
Q_ID = {"bytes": 424534, "sha256": "9fc64f56373a96540e4202776e989d2a16d8584abe337aa664df9e2f17c7bf7d"}
RUN_ID = {"bytes": 39161, "sha256": "43c3836b4abf726ffdb4577452c7682b06534adf45fe5c33d5a29d31ab7bddd0"}
FREEZE_SHA = "71fdcdf9fd2271e6bd8c0810cb8403aa2dc44fef4bf56eb6bf3cd552eea63ec9"
INPUT_SHA = "65b7b290feb3e7182060a57a49b0410b39447afb961759977a699a8a02ac74b8"

def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def digest(x):
    return hashlib.sha256(canonical(x)).hexdigest()

def identity(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular audit input required: " + str(path))
    h, count = hashlib.sha256(), 0
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 16), b""):
            count += len(block)
            h.update(block)
    return {"bytes": count, "sha256": h.hexdigest()}

def finite(value):
    if type(value) is float:
        return math.isfinite(value)
    if isinstance(value, dict):
        return all(finite(v) for v in value.values())
    if isinstance(value, list):
        return all(finite(v) for v in value)
    return True

def compact(value):
    raw = canonical(value)
    return value if len(raw) <= 1024 else {"canonical_bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

class Audit:
    def __init__(self):
        self.checks, self.inputs, self.findings = [], {}, []
        self.stage = "entry"
        self.started = time.monotonic()

    def check(self, label, observed, expected=True):
        ok = type(observed) is type(expected) and observed == expected
        self.checks.append({"label": label, "passed": ok, "observed": compact(observed), "expected": compact(expected)})
        return ok

    def track(self, path, expected=None):
        path = Path(path)
        value = identity(path)
        self.inputs.setdefault(str(path), value)
        if expected is not None:
            if not self.check("identity:" + str(path), value, expected):
                raise ValueError("audit source identity differs")
        return value

    def load(self, path, expected=None, maximum=4 * 1024 * 1024):
        path = Path(path)
        before = self.track(path, expected)
        if before["bytes"] > maximum:
            raise ValueError("bounded public JSON")
        def pairs(items):
            result = {}
            for k, v in items:
                if k in result:
                    raise ValueError("duplicate JSON key")
                result[k] = v
            return result
        result = json.loads(path.read_bytes(), object_pairs_hook=pairs,
            parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))
        self.check("finite-json:" + str(path), finite(result))
        return result

    def jsonl(self, path):
        raw = Path(path).read_bytes()
        self.track(path)
        self.check("final-lf:" + str(path), bool(raw) and raw.endswith(b"\n"))
        return [json.loads(line) for line in raw.splitlines()]

    def save(self, exception=None, summary=None):
        for path, before in tuple(self.inputs.items()):
            self.check("audit-input-unchanged:" + path, identity(path), before)
        report = {
            "schema": "hepta.shared-capture-independent-public-audit.v1",
            "passed": exception is None and all(x["passed"] for x in self.checks),
            "checks": self.checks, "check_count": len(self.checks),
            "failed_count": sum(not x["passed"] for x in self.checks),
            "input_identities": self.inputs, "stage": self.stage,
            "exception": exception, "summary": summary,
            "audit_elapsed_seconds": time.monotonic() - self.started,
            "scope": {"candidate_imports": 0, "neural_calls": 0, "native_calls": 0,
                "scientific_reruns": 0, "private_tensor_deserializations": 0,
                "database_queries": 0, "private_scope": "opaque byte hash and ZIP CRC only",
                "reported_tensor_equality_not_independently_recomputed_from_private_values": True},
        }
        OUT.mkdir(parents=True, exist_ok=True)
        target = OUT / "ACTUAL_PUBLIC_AUDIT.json"
        raw = (json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        with target.open("xb") as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        print(json.dumps({"report": str(target), **identity(target),
            "passed": report["passed"], "checks": report["check_count"],
            "failed": report["failed_count"], "summary": summary}, sort_keys=True))
        return report["passed"]

def costs(actions):
    return dict(zip(AXES, (sum(COST[action][j] for action in actions) for j in range(4))))

def consumed(end):
    return costs([a for row in ROUNDS[:end] for a in row])

def meter_total(rows):
    return {axis: sum(v[axis] for v in rows.values()) for axis in AXES[:3]}

def projected_accounting(owner):
    return {"initial": owner["run"]["initial"], "remaining": owner["run"]["remaining"],
        "used_operations": owner["run"]["used_operations"],
        "operations": [{
            "operation_id": r["operation_id"], "process_id": r["process_id"],
            "action": r["ticket"]["action"], "cost": r["ticket"]["cost"], "outcome": r["outcome"],
            "model_state_digest": None if r["process_id"] == "controller" else r["result_digest"]
        } for r in owner["operations"]]}

def exception_record(error):
    return {"type": type(error).__name__, "message": str(error)[:1024],
            "traceback": traceback.format_exc()[-8192:]}
