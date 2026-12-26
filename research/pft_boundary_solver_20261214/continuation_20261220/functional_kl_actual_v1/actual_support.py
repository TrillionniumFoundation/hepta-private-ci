"""Evidence, ordering and timing support for the preregistered actual KL study."""
from contextlib import contextmanager
import datetime
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import time
import numpy as np

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def safe(value):
    if isinstance(value, dict):
        return {str(k): safe(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [safe(v) for v in value]
    if hasattr(value, "tolist"):
        return safe(value.tolist())
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite_float": repr(value)}
    return value

def write_new(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(safe(value), stream, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())

def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

@contextmanager
def phase(phases, name, runtime=None):
    if name in phases:
        raise ValueError("phase cannot be silently replayed: " + name)
    before = None if runtime is None else runtime.counter.copy()
    started, cpu = time.monotonic(), time.process_time()
    record = {"complete": False}
    phases[name] = record
    try:
        yield record
        record["complete"] = True
    finally:
        record["wall_seconds"] = time.monotonic() - started
        record["cpu_seconds"] = time.process_time() - cpu
        if runtime is not None:
            record["model_counts"] = {k: runtime.counter[k] - before[k] for k in before}

def array_record(array):
    return {"shape": list(array.shape), "dtype": str(array.dtype),
            "sha256": hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()}

def save_npz(output, relative, arrays, budget):
    path = output / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    used = sum(p.stat().st_size for p in output.rglob("*") if p.is_file())
    if used + sum(a.nbytes for a in arrays.values()) + 4 * 1024**2 > budget:
        raise ValueError("registered evidence budget would be exceeded")
    with path.open("xb") as stream:
        np.savez_compressed(stream, **arrays)
        stream.flush()
        os.fsync(stream.fileno())
    return {"path": relative, "bytes": path.stat().st_size, "sha256": digest(path),
            "arrays": {k: array_record(a) for k, a in arrays.items()}}

def exact_words(a, b):
    return (a.shape == b.shape and a.dtype == b.dtype == np.dtype("float32")
            and np.array_equal(a.view(np.uint32), b.view(np.uint32)))

def compact_actual(parent, candidate, writable):
    """Exact encoding; preserve a full array when frozen-column words differ."""
    if not (parent.dtype == candidate.dtype == np.dtype("float32")
            and parent.shape == candidate.shape and parent.ndim == 2
            and np.isfinite(parent).all() and np.isfinite(candidate).all()):
        raise ValueError("finite matching actual F32 logits required")
    tokens = np.asarray(writable)
    if (tokens.ndim != 1 or tokens.dtype.kind not in "iu"
            or len(np.unique(tokens)) != len(tokens)
            or not 0 < len(tokens) < parent.shape[1]
            or np.any(tokens < 0) or np.any(tokens >= parent.shape[1])):
        raise ValueError("proper unique valid writable tokens required")
    frozen = np.ones(parent.shape[1], dtype=bool)
    frozen[tokens] = False
    count = int(np.count_nonzero(parent[:, frozen].view(np.uint32)
                                != candidate[:, frozen].view(np.uint32)))
    active = candidate[:, tokens].copy()
    reconstructed = parent.copy()
    reconstructed[:, tokens] = active
    exact = exact_words(reconstructed, candidate)
    details = {"full_candidate": array_record(candidate),
               "reconstructed_sha256": array_record(reconstructed)["sha256"],
               "frozen_column_word_differences": count,
               "exact_reconstruction": exact,
               "encoding": "parent_full_plus_candidate_writable" if exact else "full_candidate_fallback"}
    return ({"writable_logits": active} if exact else {"full_logits": candidate.copy()}), details

def require_seal(output, expected, records):
    if digest(output / "ALL_CANDIDATES_SEALED.json") != expected:
        raise ValueError("numerical candidate seal changed")
    sealed = json.loads((output / "ALL_CANDIDATES_SEALED.json").read_text())
    if sealed["records"] != safe(records) or sealed["kappa"] != [r["kappa"] for r in records]:
        raise ValueError("in-memory numerical records differ from their sealed identities")
    for record in records:
        for item in (record["solver_report"], record.get("candidate")):
            if item is not None and digest(output / item["path"]) != item["sha256"]:
                raise ValueError("sealed numerical candidate/report changed")

def seal_candidates(output, records, kappas):
    if [r["kappa"] for r in records] != kappas:
        raise ValueError("all fixed numerical arms must finish in registered order")
    for record in records:
        for item in (record["solver_report"], record.get("candidate")):
            if item is not None and digest(output / item["path"]) != item["sha256"]:
                raise ValueError("numerical evidence changed before sealing")
    seal = {"schema": "pft.functional-kl.all-candidates-sealed.v1",
            "kappa": kappas, "records": records,
            "new_transfer_npz_members_read": 0, "new_transfer_model_calls": 0,
            "candidate_selection": False,
            "utc": datetime.datetime.now(datetime.timezone.utc).isoformat()}
    write_new(output / "ALL_CANDIDATES_SEALED.json", seal)
    return digest(output / "ALL_CANDIDATES_SEALED.json")

def verify_bindings(source, model, freeze):
    for section, base in (("files", source), ("input_files", source), ("model", model)):
        entries = freeze.get(section)
        if not isinstance(entries, dict) or not entries:
            raise ValueError("missing complete binding section: " + section)
        for name, expected in entries.items():
            if digest(base / name) != expected:
                raise ValueError("bound " + section + " changed: " + name)

def protection_passed(report, gate):
    return bool(report["rows"] == gate["rows"]
                and report["max_logit_drift"] <= gate["max_logit_drift"]
                and report["max_abs_nll_change"] <= gate["max_abs_nll_change"]
                and report["top1_changes"] == gate["top1_changes"])

