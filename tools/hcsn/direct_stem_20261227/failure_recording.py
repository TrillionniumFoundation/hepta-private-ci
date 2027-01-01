"""Lossless raw evidence and strict JSON finalization for research qualifiers.

This module does not inspect models, evaluate numeric gates, or touch checkpoints.
The caller must reserve a fresh run path; an existing final report is immutable.
Ordinary Python failures are recoverable when output storage remains writable.
SIGKILL, process/host loss, a second interruption during saving, and unavailable
storage require an external supervisor and are outside this helper's guarantee.
"""
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile
import time
import traceback
import zipfile

import numpy as np


NONFINITE_TAG = "__hcsn_nonfinite_float__"
_SAFE_ARRAY_KEY = re.compile(r"[A-Za-z0-9_.-]+\Z")


def _exception_record(error, *, phase, traceback_text=None):
    return dict(phase=phase, error_type=type(error).__name__, error=str(error),
                traceback=traceback_text or "".join(traceback.format_exception(
                    type(error), error, error.__traceback__)))


def json_safe(value, _active=None):
    """Encode nonfinite measurements explicitly; never turn them into zero/null.

    Raw arrays are saved independently and retain their original dtype and bits.
    Unsupported diagnostic objects/cycles become explicitly tagged records;
    they cannot prevent an otherwise writable failure report from committing.
    """
    active = set() if _active is None else _active
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if math.isfinite(value):
            return value
        name = "NaN" if math.isnan(value) else ("+Infinity" if value > 0 else "-Infinity")
        return {NONFINITE_TAG: name}
    if isinstance(value, np.generic):
        native = value.item()
        if isinstance(native, np.generic):
            return {"__hcsn_numpy_scalar__": dict(dtype=str(value.dtype), value=str(value))}
        return json_safe(native, active)
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, (dict, list, tuple, np.ndarray)):
        identity = id(value)
        if identity in active:
            return {"__hcsn_diagnostic_cycle__": type(value).__name__}
        active.add(identity)
        try:
            if isinstance(value, dict):
                return {str(key): json_safe(item, active) for key, item in value.items()}
            if isinstance(value, np.ndarray):
                return json_safe(value.tolist(), active)
            return [json_safe(item, active) for item in value]
        finally:
            active.remove(identity)
    try:
        representation = repr(value)
    except Exception:
        representation = "<repr failed>"
    return {"__hcsn_unserializable_diagnostic__": dict(
        type=type(value).__module__+"."+type(value).__qualname__, representation=representation)}


def diagnostic_only(comparison, *, description):
    """Label a comparison without changing its result or any numerical gate."""
    return dict(comparison, gate_scope="diagnostic_only",
                included_in_overall_passed=False, diagnostic_description=description)


def _atomic_write(path, writer):
    """Write in the destination directory, fsync the file, then replace atomically."""
    path = Path(path)
    descriptor, temporary = tempfile.mkstemp(prefix="."+path.name+".", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            writer(stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _file_receipt(path):
    checksum = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for piece in iter(lambda: stream.read(1024*1024), b""):
            checksum.update(piece)
    return dict(path=str(path), sha256=checksum.hexdigest(), bytes=Path(path).stat().st_size)


def _write_npz(stream, arrays):
    # Write ordinary NumPy .npz members directly: no reserved keyword collision,
    # no object pickles, and no conversion of NaN payloads or negative zero.
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for key, value in arrays.items():
            with archive.open(key+".npy", "w", force_zip64=True) as member:
                np.lib.format.write_array(member, value, allow_pickle=False)


def _save_raw(artifacts, raw_arrays):
    artifacts = Path(artifacts)
    errors, arrays, records = [], {}, {}
    for key, value in raw_arrays.items():
        try:
            if not isinstance(key, str) or not _SAFE_ARRAY_KEY.fullmatch(key):
                raise ValueError("Raw array keys must be nonempty portable identifiers")
            array = np.asarray(value)
            if array.dtype.hasobject:
                raise TypeError("Object-containing raw arrays would require pickle")
            arrays[key] = array
            records[key] = dict(dtype=str(array.dtype), shape=list(array.shape), nbytes=array.nbytes)
        except Exception as error:
            item = _exception_record(error, phase="raw_array_validation")
            item["array_key"] = str(key)
            errors.append(item)
    destination = artifacts/"numerical_outputs.npz"
    try:
        if destination.exists():
            raise FileExistsError("Refusing to overwrite an existing raw archive")
        _atomic_write(destination, lambda stream: _write_npz(stream, arrays))
        receipt = dict(_file_receipt(destination), format="npz", arrays=records,
                       supplied_arrays=len(raw_arrays), persisted_arrays=len(arrays))
        return receipt, errors
    except Exception as error:
        errors.append(_exception_record(error, phase="raw_npz_commit"))
    # An archive/compressor failure must not discard unrelated valid arrays.
    # A unique fallback directory cannot overwrite a previous run's artifacts.
    fallback = Path(tempfile.mkdtemp(prefix="numerical_outputs_fallback_", dir=artifacts))
    saved = {}
    for index, (key, value) in enumerate(arrays.items()):
        destination = fallback/(str(index).zfill(6)+".npy")
        try:
            _atomic_write(destination, lambda stream, array=value: np.save(
                stream, array, allow_pickle=False))
            saved[key] = dict(records[key], **_file_receipt(destination))
        except Exception as error:
            item = _exception_record(error, phase="raw_npy_fallback_commit")
            item["array_key"] = key
            errors.append(item)
    return dict(format="npy_fallback", path=str(fallback), arrays=saved,
                supplied_arrays=len(raw_arrays), persisted_arrays=len(saved)), errors


def finalize_run(report_path, artifacts_dir, report, raw_arrays, *,
                 exception=None, traceback_text=None):
    """Persist accumulated evidence, including when the caller's run has failed.

    The numerical checks and a successful caller's overall pass flag are copied
    without recomputation. Runtime or recording errors mark execution as failed.
    A failed archive attempts independent .npy saves before committing strict JSON.
    A final JSON I/O failure is raised to the supervisor; raw files remain intact.
    """
    report_path, artifacts = Path(report_path), Path(artifacts_dir)
    if report_path.exists():
        previous = json.loads(report_path.read_text())
        if previous.get("status") != "running":
            raise FileExistsError("Refusing to replace an already finalized report")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    result = dict(report)
    if exception is not None:
        failure = _exception_record(exception, phase="execution", traceback_text=traceback_text)
        result.update({key: value for key, value in failure.items() if key != "phase"})
        result.update(status="failed", passed=False)
    elif result.get("status") not in ("completed", "failed") or not isinstance(result.get("passed"), (bool, np.bool_)):
        result.update(status="failed", passed=False, error_type="IncompleteRunReport",
                      error="Caller did not supply a completed/failed execution result")
    errors = []
    started = time.perf_counter()
    try:
        artifacts.mkdir(parents=True, exist_ok=True)
        receipt, errors = _save_raw(artifacts, raw_arrays)
        result["raw_outputs"] = receipt
    except Exception as error:
        errors.append(_exception_record(error, phase="raw_evidence_finalization"))
        result["raw_outputs"] = dict(format="unavailable", supplied_arrays=len(raw_arrays),
                                     persisted_arrays=0, path=str(artifacts))
    result["timings"] = dict(result.get("timings", {}),
                             raw_output_serialization=time.perf_counter()-started)
    result["failure_recording"] = dict(schema="hepta.hcsn.failure-recording.v1",
        nonfinite_json_tag=NONFINITE_TAG, errors=errors, raw_dtype_conversion=False,
        numeric_checks_recomputed=False, storage_required_writable=True)
    if errors:
        result["status"], result["passed"] = "failed", False
        if "error" not in result:
            result.update(error_type="EvidenceRecordingError",
                          error="One or more evidence recording operations failed",
                          traceback=errors[0]["traceback"])
    normalized = json_safe(result)
    payload = (json.dumps(normalized, indent=2, allow_nan=False)+"\n").encode("utf-8")
    _atomic_write(report_path, lambda stream: stream.write(payload))
    return normalized


@contextmanager
def record_run(report_path, artifacts_dir, report, raw_arrays):
    """Finalize on ordinary exceptions or a first interrupt, then re-raise it.

    The caller owns numerical gates and sets its final status/pass flag on success.
    If saving also fails, retain the original exception with a recording-error note.
    """
    try:
        yield report, raw_arrays
    except BaseException as error:
        try:
            finalize_run(report_path, artifacts_dir, report, raw_arrays, exception=error)
        except Exception as recording_error:
            error.add_note("Evidence finalization also failed: "+repr(recording_error))
        raise
    else:
        finalize_run(report_path, artifacts_dir, report, raw_arrays)
