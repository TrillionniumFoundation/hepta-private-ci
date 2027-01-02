"""Validation-only exact dyadic COPY -> STEP100 quadratic; no Torch or model."""
import collections
from fractions import Fraction
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import pickle
import resource
import stat
import struct
import sys
import tarfile
import time
import traceback
import zipfile

ARCHIVE_PIN = (5616691, "34e80d88ca1f7d5783397d83cf03fd0acd74df9674c8edc4db027a5a8c4586d9")
PINS = {
    "science/VALIDATION.CONTEXT_TARGET.pt": (3345117, "8a28f162fd5dce2d3b7c1fa8ee85334a74c410ea5309281bdc4e2e9d1e4d072c"),
    "science/VALIDATION.STEP0.pt": (1672745, "29241de488bf84eafd31fca966ecc65439ebe812a9e38e67e698acf98c4eda80"),
    "science/VALIDATION.STEP100.pt": (1672745, "73d0433d71bcf93f813e256ba257631f2fb00e804539a20509c988c90c8ddb40"),
    "science/DATA_MANIFEST.json": (99552, "3abe4c6121a1b641047ee147781bd21213d1ef06a1fe7e48f1d682c098ca8497"),
}
SHAPE = (34, 4, 3, 32, 32)
FRAME = 3072
WINDOW = 12288
SQUARED_SCALE = 1 << 298
FIELDS = ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid", "st_nlink",
          "st_size", "st_mtime_ns", "st_ctime_ns")

def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def identity(st):
    return {key: str(getattr(st, key)) for key in FIELDS}

def exact_file(path, wanted):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    first = None
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size != wanted[0]:
            raise ValueError("fixed regular original archive")
        parts = []
        count = 0
        while count <= wanted[0]:
            chunk = os.read(fd, min(65536, wanted[0] + 1 - count))
            if not chunk:
                break
            parts.append(chunk)
            count += len(chunk)
        after = os.fstat(fd)
        raw = b"".join(parts)
        if identity(before) != identity(after) or pin(raw) != {"bytes": wanted[0], "sha256": wanted[1]}:
            raise ValueError("original archive full bytes or identity")
    except BaseException as error:
        first = error
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if first is None:
                first = error
            else:
                report["secondary_errors"].append(error_record(error, "archive_close"))
    if first is not None:
        raise first
    return raw, identity(after)

class Storage:
    def __init__(self, key, dtype, count):
        self.key, self.dtype, self.count = key, dtype, count

class Tensor:
    def __init__(self, storage, offset, shape, stride, requires_grad, hooks, metadata=None):
        if not isinstance(storage, Storage) or type(offset) is not int or offset != 0:
            raise ValueError("frozen tensor storage and zero offset")
        if type(shape) is not tuple or type(stride) is not tuple or not 1 <= len(shape) <= 5:
            raise ValueError("frozen tensor shape tuple")
        if any(type(n) is not int or n < 1 for n in shape):
            raise ValueError("positive frozen tensor dimensions")
        expected_stride = []
        count = 1
        for size in reversed(shape):
            expected_stride.append(count)
            count *= size
        if stride != tuple(reversed(expected_stride)) or count != storage.count or count > 1 << 20:
            raise ValueError("contiguous frozen full storage")
        if requires_grad is not False or not isinstance(hooks, collections.OrderedDict) or hooks or metadata is not None:
            raise ValueError("plain detached CPU saved tensor")
        self.storage, self.shape = storage, shape

class FrozenUnpickler(pickle.Unpickler):
    """Only parse the frozen torch.save container into inert descriptors."""
    def find_class(self, module, name):
        allowed = {
            ("torch", "FloatStorage"): "float32",
            ("torch", "LongStorage"): "int64",
            ("torch._utils", "_rebuild_tensor_v2"): Tensor,
            ("collections", "OrderedDict"): collections.OrderedDict,
        }
        if (module, name) not in allowed:
            raise ValueError("unsupported frozen pickle global: " + module + "." + name)
        return allowed[(module, name)]

    def persistent_load(self, value):
        if type(value) is not tuple or len(value) != 5:
            raise ValueError("frozen storage reference")
        tag, dtype, key, location, count = value
        if tag != "storage" or dtype not in ("float32", "int64") or location != "cpu":
            raise ValueError("frozen CPU storage dtype")
        if type(key) is not str or not key.isascii() or not key.isdecimal():
            raise ValueError("frozen decimal storage key")
        if type(count) is not int or not 0 < count <= 1 << 20:
            raise ValueError("frozen storage count")
        return Storage(key, dtype, count)

def saved_container(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos = archive.infolist()
        names = [info.filename for info in infos]
        if len(names) != len(set(names)) or not 1 <= len(names) <= 16:
            raise ValueError("bounded frozen checkpoint ZIP census")
        roots = {PurePosixPath(name).parts[0] for name in names}
        if len(roots) != 1 or sum(info.file_size for info in infos) > 4 * 1024**2:
            raise ValueError("single bounded saved-container root")
        prefix = next(iter(roots)) + "/"
        for info in infos:
            path = PurePosixPath(info.filename)
            if path.is_absolute() or ".." in path.parts or info.flag_bits & 1 or len(info.filename) > 160:
                raise ValueError("safe original container member")
        if archive.read(prefix + "byteorder") != b"little":
            raise ValueError("little-endian frozen Tensor words")
        metadata = archive.read(prefix + "data.pkl")
        if len(metadata) > 65536:
            raise ValueError("bounded saved pickle metadata")
        stream = io.BytesIO(metadata)
        obj = FrozenUnpickler(stream).load()
        if stream.read():
            raise ValueError("trailing saved pickle bytes")
        def materialize(tensor, shape, dtype):
            if not isinstance(tensor, Tensor) or tensor.shape != shape or tensor.storage.dtype != dtype:
                raise ValueError("fixed saved tensor layout")
            blob = archive.read(prefix + "data/" + tensor.storage.key)
            width = 4 if dtype == "float32" else 8
            if len(blob) != math.prod(shape) * width:
                raise ValueError("exact raw storage length")
            return blob
        if isinstance(obj, Tensor):
            return materialize(obj, SHAPE, "float32")
        if type(obj) is not dict or set(obj) != {"context", "target", "capture_ids", "window_starts"}:
            raise ValueError("fixed validation context/target metadata")
        return {
            "context": materialize(obj["context"], SHAPE, "float32"),
            "target": materialize(obj["target"], SHAPE, "float32"),
            "capture_ids": list(struct.unpack("<34q", materialize(obj["capture_ids"], (34,), "int64"))),
            "window_starts": list(struct.unpack("<34q", materialize(obj["window_starts"], (34,), "int64"))),
        }

def dyadic_word(word):
    sign, exponent, fraction = word >> 31, (word >> 23) & 255, word & 0x7fffff
    if sign:
        if word == 0x80000000:
            return 0
        raise ValueError("RGB negative saved word")
    if exponent > 127 or (exponent == 127 and fraction):
        raise ValueError("RGB word outside finite [0,1]")
    return fraction if exponent == 0 else ((1 << 23) | fraction) << (exponent - 1)

def rational(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "approximate_binary64": float(value)}

def coefficients(sa, sb, sc, count):
    denominator = count * SQUARED_SCALE
    a, b, c = (Fraction(value, denominator) for value in (sa, sb, sc))
    if a < 0 or c < 0 or (a == 0 and b != 0):
        raise ValueError("exact quadratic invariants")
    direction = "IDENTICAL" if a == 0 else ("DESCENT" if b < 0 else "NONDESCENT")
    stationary = min(Fraction(1), max(Fraction(0), -b / (2*a))) if a else Fraction(0)
    return {
        "A": rational(a), "B": rational(b), "c": rational(c),
        "B_sign": (b > 0) - (b < 0),
        "endpoint_MSE": rational(c + b + a),
        "endpoint_minus_COPY": rational(a + b),
        "positive_weight_direction": direction,
        "descent_but_w1_worse": bool(b < 0 and a + b > 0),
        "analytic_MSE_minimizer_on_unit_interval_NOT_policy": rational(stationary),
        "analytic_MSE_gain_at_minimizer": rational(-(b*stationary + a*stationary*stationary)),
        "pixel_count": count,
    }

def error_record(error, phase):
    return {"phase": phase, "type": type(error).__name__, "message": str(error)}

report = {"schema": "hepta.video.validation-exact-quadratic.v1", "status": "STARTED",
          "first_error": None, "secondary_errors": [], "rows": [], "model_calls": 0,
          "torch_imports": 0, "tensor_object_loads": 0, "neural_forward": 0,
          "test_payloads_decoded": 0, "test_used_for_weight_selection": False,
          "new_policy_weight_frozen": False,
          "target": "exact real interpolation of saved binary32 COPY and STEP100 RGB values",
          "risk_scope": "MSE coefficients only; no beta, NDU optimum, fees or deployment claim"}
began = time.monotonic()
resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
resource.setrlimit(resource.RLIMIT_FSIZE, (1024**2, 1024**2))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
affinity = sorted(os.sched_getaffinity(0))
if not affinity:
    raise ValueError("nonempty affinity")
os.sched_setaffinity(0, {affinity[0]})
if len(sys.argv) != 3 or sys.byteorder != "little":
    raise ValueError("archive path / new output directory / little-endian host")
output = Path(sys.argv[2])
output.mkdir(mode=0o700, parents=False, exist_ok=False)
try:
    raw, archive_identity = exact_file(sys.argv[1], ARCHIVE_PIN)
    report["archive"] = {**pin(raw), "metadata_decimal": archive_identity}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        members = archive.getmembers()
        names = [member.name for member in members]
        if len(names) != 29 or len(set(names)) != 29 or any(not member.isfile() for member in members):
            raise ValueError("frozen 29-member complete original archive")
        selected = {}
        for name, wanted in PINS.items():
            member = archive.getmember("actual/" + name)
            if member.size != wanted[0]:
                raise ValueError("fixed validation member length")
            data = archive.extractfile(member).read()
            if pin(data) != {"bytes": wanted[0], "sha256": wanted[1]}:
                raise ValueError("fixed validation member full pin")
            selected[name] = data
    report["inputs"] = {name: pin(data) for name, data in selected.items()}
    manifest = json.loads(selected["science/DATA_MANIFEST.json"])
    captures = manifest["splits"]["validation"]["captures"]
    if captures != ["boat", "hockey"]:
        raise ValueError("fixed validation capture order")
    context = saved_container(selected["science/VALIDATION.CONTEXT_TARGET.pt"])
    copy = saved_container(selected["science/VALIDATION.STEP0.pt"])
    final = saved_container(selected["science/VALIDATION.STEP100.pt"])
    if context["capture_ids"] != [0]*17+[1]*17 or context["window_starts"] != list(range(17))*2:
        raise ValueError("fixed validation row identities")
    report["storage_pins"] = {name: pin(data) for name, data in
                              (("COPY", copy), ("STEP100", final), ("context", context["context"]),
                               ("target", context["target"]))}
    cw, fw, tw = (memoryview(data).cast("I") for data in (copy, final, context["target"]))
    sums = [0, 0, 0]
    horizons = [[0, 0, 0] for _ in range(4)]
    capture_sums = [[0, 0, 0] for _ in range(2)]
    max_accumulator_bits = 0
    for window in range(34):
        totals = [0, 0, 0]
        window_horizons = []
        anchor = context["context"][(window*WINDOW+3*FRAME)*4:(window*WINDOW+4*FRAME)*4]
        for horizon in range(4):
            start = window*WINDOW+horizon*FRAME
            if copy[start*4:(start+FRAME)*4] != anchor:
                raise ValueError("STEP0 is not exact last-observed-frame COPY")
            part = [0, 0, 0]
            for index in range(start, start+FRAME):
                base, predicted, target = (dyadic_word(words[index]) for words in (cw, fw, tw))
                d, r = predicted-base, base-target
                part[0] += d*d
                part[1] += 2*r*d
                part[2] += r*r
            window_horizons.append(dict(horizon=horizon+1, **coefficients(*part, FRAME)))
            for k in range(3):
                totals[k] += part[k]
                horizons[horizon][k] += part[k]
        for k in range(3):
            sums[k] += totals[k]
            capture_sums[context["capture_ids"][window]][k] += totals[k]
            max_accumulator_bits = max(max_accumulator_bits, abs(totals[k]).bit_length(), abs(sums[k]).bit_length())
        report["rows"].append({"index": window, "capture": captures[context["capture_ids"][window]],
                               "window_start": context["window_starts"][window], "horizons": window_horizons,
                               **coefficients(*totals, WINDOW)})
    report["mean"] = coefficients(*sums, 34*WINDOW)
    report["per_capture"] = {name: coefficients(*capture_sums[i], 17*WINDOW) for i, name in enumerate(captures)}
    report["per_horizon"] = [dict(horizon=i+1, **coefficients(*values, 34*FRAME))
                             for i, values in enumerate(horizons)]
    report["direction_counts"] = dict(collections.Counter(row["positive_weight_direction"] for row in report["rows"]))
    report["exact_word_scale_exponent"] = -149
    report["max_accumulator_bits"] = max_accumulator_bits
    report["saved_pixel_triples_processed"] = 34*WINDOW
    report["status"] = "COMPLETE"
except BaseException as error:
    report["first_error"] = error_record(error, "validation_saved_data")
    report["traceback"] = traceback.format_exc()
    report["status"] = "FAILED"
report["elapsed_seconds"] = time.monotonic()-began
data = (json.dumps(report, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
if len(data) > 1024**2:
    raise ValueError("fixed report cap")
fd = None
first = None
written = 0
try:
    fd = os.open(output/"RESULT.json", os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
    while written < len(data):
        size = os.write(fd, data[written:])
        if size <= 0:
            raise OSError("nonpositive report write")
        written += size
    os.fsync(fd)
except BaseException as error:
    first = error
finally:
    if fd is not None:
        try:
            os.close(fd)
        except BaseException as error:
            if first is None:
                first = error
            else:
                report["secondary_errors"].append(error_record(error, "report_close"))
if first is not None:
    print(json.dumps({"status": "RETENTION_FAILED", "first_error": report["first_error"],
                      "retention_error": error_record(first, "report_retention"), "written": written,
                      "secondary_errors": report["secondary_errors"]}), flush=True)
    raise SystemExit(1)
if (output/"RESULT.json").read_bytes() != data:
    raise ValueError("report exact readback")
print(json.dumps({"status": report["status"], "first_error": report["first_error"],
                  "result": pin(data), "rows": len(report["rows"]),
                  "mean": report.get("mean"), "model_calls": 0}, sort_keys=True), flush=True)
raise SystemExit(0 if report["status"] == "COMPLETE" else 1)
