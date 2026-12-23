"""Lossless, fully indexed NumPy evidence for the frozen Torch qualification."""
import hashlib
import json
import math
from pathlib import Path
import re
import traceback
import zipfile
import numpy as np


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def json_safe(value):
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite": repr(value)}
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    return value


def write_json(path, value):
    Path(path).write_text(json.dumps(json_safe(value), indent=2, sort_keys=True,
                                    allow_nan=False) + "\n", encoding="utf-8")


def array_identity(value):
    a = np.asarray(value)
    if a.dtype.hasobject:
        raise ValueError("Object arrays are forbidden")
    return dict(dtype=a.dtype.str, shape=list(a.shape), bytes=a.nbytes,
                sha256=sha(a.tobytes(order="C")))


def arrays_identity(arrays):
    return {name: array_identity(value) for name, value in sorted(arrays.items())}


def exception_record(error):
    # Keep the actual exception class, message, source basename and line.
    # Absolute task/cache paths are not public scientific evidence.
    message = re.sub(r"(?<![A-Za-z0-9])/(?:[^\s'\"]+/)*([^\s'\"]+)",
                     r"<path>/\1", str(error))
    frames = [dict(file=Path(frame.filename).name, line=frame.lineno,
                   function=frame.name)
              for frame in traceback.extract_tb(error.__traceback__)]
    return dict(type=type(error).__name__, message=message, frames=frames)


def compare(reference, candidate, dtype):
    tolerance = (dict(atol=2e-10, rtol=2e-10) if dtype == "float64"
                 else dict(atol=2e-8, rtol=9.5367431640625e-7))
    fields = {}
    if set(reference) != set(candidate):
        return dict(passed=False, reason="field_set", reference=sorted(reference),
                    candidate=sorted(candidate), tolerance=tolerance)
    for name, a in reference.items():
        a, b = np.asarray(a), np.asarray(candidate[name])
        entry = dict(reference=array_identity(a), candidate=array_identity(b))
        shape_ok = a.shape == b.shape and a.dtype == b.dtype
        finite = bool(np.isfinite(a).all() and np.isfinite(b).all())
        if not shape_ok or not finite:
            entry.update(passed=False, reason="shape_dtype_or_finite")
        else:
            # Float64 differences avoid adding an extra F32 subtraction error.
            x, y = a.astype(np.float64), b.astype(np.float64)
            with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
                difference = np.abs(x-y)
                allowed = tolerance["atol"]+tolerance["rtol"]*np.abs(x)
                absolute = float(np.max(difference, initial=0))
                fraction = float(np.max(difference/allowed, initial=0))
            entry.update(passed=bool(np.all(difference <= allowed)),
                         max_absolute=absolute if np.isfinite(absolute) else None,
                         max_tolerance_fraction=fraction if np.isfinite(fraction) else None,
                         unequal_values=int(np.count_nonzero(a != b)))
        fields[name] = entry
    return dict(passed=all(item["passed"] for item in fields.values()),
                tolerance=tolerance, fields=fields)


class Evidence:
    """One exact NPZ per logical case, including failed and nonfinite cases."""
    def __init__(self, output):
        self.output = Path(output)
        self.directory = self.output/"arrays"
        self.directory.mkdir()
        self.cases = {}

    def add(self, name, arrays, details):
        if name in self.cases:
            raise ValueError("Duplicate evidence case: "+name)
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
            raise ValueError("Unsafe evidence case name")
        arrays = {str(key): np.asarray(value) for key, value in arrays.items()}
        identities = arrays_identity(arrays)
        path = self.directory/(name+".npz")
        with path.open("xb") as handle:
            np.savez_compressed(handle, **arrays)
        # Verify archive membership and raw bytes before claiming retention.
        with np.load(path, allow_pickle=False) as saved:
            if set(saved.files) != set(arrays):
                raise ValueError("Evidence NPZ field set differs")
            for key in arrays:
                if array_identity(saved[key]) != identities[key]:
                    raise ValueError("Evidence NPZ bytes differ: "+key)
        raw = path.read_bytes()
        entry = dict(path=path.relative_to(self.output).as_posix(),
                     bytes=len(raw), sha256=sha(raw), arrays=identities,
                     details=details)
        self.cases[name] = entry
        write_json(self.output/"EVIDENCE_INDEX.json", self.cases)
        return entry

    def verify(self):
        for entry in self.cases.values():
            raw = (self.output/entry["path"]).read_bytes()
            if len(raw) != entry["bytes"] or sha(raw) != entry["sha256"]:
                raise ValueError("Evidence file changed")
        return dict(passed=True, logical_cases=len(self.cases),
                    arrays=sum(len(item["arrays"]) for item in self.cases.values()),
                    stored_npz_bytes=sum(item["bytes"] for item in self.cases.values()))



class Capture(dict):
    """Mirror each completed observable immediately into failure-preserved arrays."""
    def __init__(self, arrays, prefix):
        super().__init__()
        self.arrays, self.prefix = arrays, prefix

    def __setitem__(self, key, value):
        super().__setitem__(key, value)
        self.arrays[self.prefix+"_"+key] = value

    def update(self, *args, **kwargs):
        for key, value in dict(*args, **kwargs).items():
            self[key] = value
