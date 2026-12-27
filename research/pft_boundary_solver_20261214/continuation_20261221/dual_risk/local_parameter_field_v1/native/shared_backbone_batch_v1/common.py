"""Bounded I/O and full-vocabulary F32 comparison; no model imports."""
import hashlib
import json
import math
import os
from pathlib import Path
import time
import numpy as np


def identity(path):
    value = hashlib.sha256()
    size = 0
    with Path(path).open("rb") as source:
        for block in iter(lambda: source.read(1048576), b""):
            size += len(block)
            value.update(block)
    return {"bytes": size, "sha256": value.hexdigest()}


def atomic_json(path, value):
    path = Path(path)
    temporary = path.with_name(path.name+".tmp")
    with temporary.open("w") as output:
        json.dump(value, output, indent=2, sort_keys=True, allow_nan=False)
        output.write("\n")
        output.flush()
        os.fsync(output.fileno())
    os.replace(temporary, path)


def check_files(base, expected):
    result = {}
    for name, digest in expected.items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("contained input/source path required")
        record = identity(Path(base)/relative)
        if record["sha256"] != digest:
            raise ValueError("bound file identity differs: "+name)
        result[name] = record
    return result


def clock():
    return time.perf_counter_ns(), time.process_time_ns()


def elapsed(start):
    end = clock()
    return {"wall_ns": end[0]-start[0], "cpu_ns": end[1]-start[1]}


def array_record(value):
    return {"shape": list(value.shape), "dtype": str(value.dtype),
            "sha256": hashlib.sha256(memoryview(np.ascontiguousarray(value)).cast("B")).hexdigest()}


def save_array(path, value):
    path = Path(path)
    if path.exists():
        raise FileExistsError(path.name)
    temporary = path.with_name(path.name+".partial")
    with temporary.open("xb") as output:
        np.save(output, value, allow_pickle=False)
        output.flush()
        os.fsync(output.fileno())
    os.replace(temporary, path)
    return dict(identity(path), array=array_record(value))


def compare_logits(reference, candidate, labels, gates):
    if (reference.dtype != np.float32 or candidate.dtype != np.float32
            or reference.ndim != 2 or candidate.shape != reference.shape
            or labels.dtype != np.int64 or labels.shape != (len(reference),)
            or reference.shape[1] < 2 or not np.isfinite(reference).all()
            or not np.isfinite(candidate).all()
            or np.any(labels < 0) or np.any(labels >= reference.shape[1])):
        raise ValueError("finite matching F32 vocabulary matrices and I64 labels required")
    rows = []
    for index, (old32, new32) in enumerate(zip(reference, candidate)):
        old, new = old32.astype(np.float64), new32.astype(np.float64)
        difference = np.abs(new-old)
        allowance = gates["logit_atol"]+gates["logit_rtol"]*np.abs(old)
        old_top, new_top = int(old.argmax()), int(new.argmax())
        old_max, new_max = float(old[old_top]), float(new[new_top])
        old_logz = old_max+math.log(float(np.exp(old-old_max).sum(dtype=np.float64)))
        new_logz = new_max+math.log(float(np.exp(new-new_max).sum(dtype=np.float64)))
        old_nll = old_logz-float(old[labels[index]])
        new_nll = new_logz-float(new[labels[index]])
        gap = old_max-float(np.partition(old, -2)[-2])
        tie_band = 2*(gates["logit_atol"]+gates["logit_rtol"]*float(np.abs(old).max()))
        rows.append({"row":index,"reference_top1":old_top,"candidate_top1":new_top,
            "argmax_equal":old_top==new_top,"reference_margin":gap,
            "reference_exact_max_ties":int(np.count_nonzero(old==old_max)),
            "reference_near_tie_band":tie_band,"reference_near_tie":gap<=tie_band,
            "max_absolute_logit_difference":float(difference.max()),
            "max_scaled_logit_difference":float((difference/allowance).max()),
            "logits_within_tolerance":bool(np.all(difference<=allowance)),
            "reference_label_logit":float(old[labels[index]]),
            "candidate_label_logit":float(new[labels[index]]),
            "reference_log_partition":old_logz,"candidate_log_partition":new_logz,
            "reference_nll":old_nll,"candidate_nll":new_nll,
            "nll_change":new_nll-old_nll,
            "nll_within_tolerance":abs(new_nll-old_nll)<=gates["per_row_nll_atol"]})
    changes = np.array([row["nll_change"] for row in rows])
    return {"all_passed":all(row["logits_within_tolerance"] and row["argmax_equal"]
                            and row["nll_within_tolerance"] for row in rows),
        "strict_argmax_all_equal":all(row["argmax_equal"] for row in rows),
        "argmax_changes":sum(not row["argmax_equal"] for row in rows),
        "near_tie_argmax_changes":sum(row["reference_near_tie"] and not row["argmax_equal"] for row in rows),
        "near_tie_is_diagnostic_not_an_exemption":True,
        "mean_nll_change":float(changes.mean()),
        "mean_absolute_nll_change":float(np.abs(changes).mean()),
        "max_absolute_nll_change":float(np.abs(changes).max()),
        "max_absolute_logit_difference":max(row["max_absolute_logit_difference"] for row in rows),
        "max_scaled_logit_difference":max(row["max_scaled_logit_difference"] for row in rows),
        "rows":rows}
