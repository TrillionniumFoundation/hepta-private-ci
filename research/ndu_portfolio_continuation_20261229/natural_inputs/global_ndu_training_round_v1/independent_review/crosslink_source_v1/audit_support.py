"""Read-only training audit primitives adapted from the qualified shared-capture reader."""
import hashlib
import json
import math
import os
from pathlib import Path
import time
import traceback

C = Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
ACTUAL = C / "execution/global_ndu_training_actual_rog_v1"
WORK = ACTUAL / "global_ndu_training_work"
SCIENCE = C / "global_ndu_training_round_source_v2/SOURCE_FREEZE_V2.json"
SCIENCE_PIN = dict(bytes=8463, sha256="d2a7ff63d64b1184e15fad59d71b2a96d658e7f37b09f172960c6584fad18cee")
RUN_FREEZE = C / "execution/global_ndu_training_bundle_rog_v2/RUN_FREEZE_V2.json"
RUN_PIN = dict(bytes=22450, sha256="a6ec7d2bfb0a2255b49dbb745e95adbaa614b9d228e0f4a0906b72f9ba45a82b")
INPUTS = C / "global_ndu_training_transport_source_v2/INPUT_IDENTITIES_V1.json"
INPUT_PIN = dict(bytes=4490, sha256="807ec0b6e0894909addd894c1636e223217a3246a123e02a6d8db4695200f279")
ARMS = {"original_mean": ("original", 0.0), "original_ndu": ("original", 0.1),
        "context_mean": ("context", 0.0), "context_ndu": ("context", 0.1)}
KINDS = ("image", "speech")
SPLITS = ("validation", "test")
CAPS = dict(prediction_attempts=3328, prediction_completed=3328, dense_macs=17114333184,
            block_events=2449408, output_bytes=519700480,
            model_backward_attempts=384, model_backward_completed=384)
PER_EXAMPLE = {"original": {"image": (312832, 56, 6272), "speech": (925696, 128, 32768)},
               "context": {"image": (341504, 56, 6272), "speech": (991232, 128, 32768)}}
PRIVATE_NAMES = tuple(prefix + "." + arm + ".pt" for arm in ARMS
    for prefix in ("CURRENT", "GRADIENT_POINT", "GRADIENT")) + tuple(
    "FINAL." + arm + "." + kind + "." + split + ".pt"
    for arm in ARMS for kind in KINDS for split in SPLITS)
PUBLIC_NAMES = ("SOURCE_BEFORE.json", "SOURCE_AFTER.json", "INPUT_BEFORE.json",
    "INPUT_AFTER.json", "NORMALIZED_INPUT_IDENTITIES.json", "ENVIRONMENT.json",
    "BASELINES.json", "IMPLICIT_TRACE.json", "RESULT.json") + tuple(
    "ARM." + arm + ".json" for arm in ARMS) + tuple(
    "EVALUATION." + arm + "." + phase + "." + split + ".json"
    for arm in ARMS for phase in ("initial", "final") for split in SPLITS)
MAX_JSON = 4 * 1024 * 1024

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def compact(value):
    raw = canonical(value)
    return value if len(raw) <= 1024 else dict(canonical_bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result

def decoded(raw):
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda s: (_ for _ in ()).throw(ValueError("nonfinite JSON: " + s)))

def finite(value):
    if type(value) is float:
        return math.isfinite(value)
    if type(value) is dict:
        return all(finite(v) for v in value.values())
    if type(value) is list:
        return all(finite(v) for v in value)
    return value is None or type(value) in (bool, int, str)

def regular_identity(path, maximum=128 * 1024 * 1024):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular audit input: " + str(path))
    before = path.stat()
    if not 0 <= before.st_size <= maximum:
        raise ValueError("bounded audit input: " + str(path))
    h, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            h.update(block)
            size += len(block)
    after = path.stat()
    if (size != before.st_size or
            (before.st_size, before.st_ino, before.st_mtime_ns) !=
            (after.st_size, after.st_ino, after.st_mtime_ns)):
        raise ValueError("input changed during read")
    return dict(bytes=size, sha256=h.hexdigest())

def pin(row):
    return {key: row[key] for key in ("bytes", "sha256")}

def safe_name(name):
    path = Path(name)
    if not name or path.is_absolute() or ".." in path.parts or str(path) != name:
        raise ValueError("canonical archive member")
    return path

def is_sha(value):
    return type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value)

class Audit:
    def __init__(self):
        self.started, self.stage = time.monotonic(), "entry"
        self.inputs, self.categories, self.failures, self.notes = {}, {}, [], []
        self.count = self.failed = 0
        self.check_digest = hashlib.sha256()
        self.summary = {}

    def check(self, label, observed, expected=True):
        ok = type(observed) is type(expected) and observed == expected
        row = dict(label=label, passed=ok, observed=compact(observed), expected=compact(expected))
        self.check_digest.update(canonical(row) + b"\n")
        group = label.split(":", 1)[0]
        count = self.categories.setdefault(group, dict(total=0, failed=0))
        count["total"] += 1
        count["failed"] += int(not ok)
        self.count += 1
        self.failed += int(not ok)
        if not ok and len(self.failures) < 128:
            self.failures.append(row)
        return ok

    def near(self, label, observed, expected, atol=2e-12, rtol=2e-10):
        ok = (type(observed) in (int, float) and type(expected) in (int, float)
              and math.isfinite(observed) and math.isfinite(expected)
              and abs(observed - expected) <= atol + rtol * abs(expected))
        self.check(label, bool(ok))
        return ok

    def track(self, path, expected=None, maximum=128 * 1024 * 1024):
        path = Path(path)
        got = regular_identity(path, maximum)
        old = self.inputs.setdefault(str(path), got)
        self.check("identity-stable:" + str(path), got, old)
        if expected is not None and not self.check("identity-pin:" + str(path), got, expected):
            raise ValueError("externally pinned audit input differs")
        return got

    def load(self, path, expected=None, maximum=MAX_JSON):
        before = self.track(path, expected, maximum)
        raw = Path(path).read_bytes()
        if dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()) != before:
            raise ValueError("JSON changed during read")
        value = decoded(raw)
        if not finite(value):
            raise ValueError("finite public JSON")
        return value

    def jsonl(self, path):
        before = self.track(path, maximum=2 * 1024 * 1024)
        raw = Path(path).read_bytes()
        if dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()) != before:
            raise ValueError("journal changed during read")
        self.check("journal-final-lf:" + str(path), bool(raw) and raw.endswith(b"\n"))
        lines = raw.splitlines(keepends=True)
        if any(len(line) > 16384 for line in lines):
            raise ValueError("event row cap")
        values = [decoded(line) for line in lines]
        if not all(finite(value) for value in values):
            raise ValueError("finite journal")
        return values

    def save(self, output, error=None):
        for path, before in tuple(self.inputs.items()):
            self.check("read-only-identity-after:" + path, regular_identity(path), before)
        report = dict(schema="hepta.global-ndu-training-independent-public-audit.v1",
            passed=error is None and self.failed == 0, checks=self.count, failed_checks=self.failed,
            check_transcript_sha256=self.check_digest.hexdigest(), check_categories=self.categories,
            first_failed_checks=self.failures, omitted_failed_checks=max(0, self.failed - len(self.failures)),
            input_identities=self.inputs, summary=self.summary, notes=self.notes,
            stage=self.stage, exception=error, seconds=time.monotonic() - self.started,
            scope=dict(scientific_retries=0, torch_imports=0, model_calls=0,
                native_or_scalar_solver_calls=0, training_updates=0, tensor_deserializations=0,
                database_queries=0, private_data_read_as_opaque_bytes_only=True,
                private_gradient_values_not_independently_recomputed=True,
                public_arithmetic_is_consistency_diagnostics_not_outward_rounding=True))
        output = Path(output)
        output.mkdir(mode=0o700, parents=True, exist_ok=False)
        path = output / "REVIEW.json"
        raw = (json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        if len(raw) > MAX_JSON:
            raise ValueError("bounded audit report")
        with path.open("xb") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        print(json.dumps(dict(report=str(path), **regular_identity(path),
            passed=report["passed"], checks=self.count, failed=self.failed), sort_keys=True))
        return report["passed"]

def exception_record(error):
    return dict(type=type(error).__name__, message=str(error)[:1024],
                traceback=traceback.format_exc()[-8192:])
