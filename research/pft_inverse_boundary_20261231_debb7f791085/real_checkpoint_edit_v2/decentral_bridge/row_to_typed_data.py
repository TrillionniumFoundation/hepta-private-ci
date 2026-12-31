"""Attach admitted projected raw data to the small exact typed reference.

This never casts floating S/g/c statistics into exact source-verified records.
Frozen upstream modules must be loaded before this adapter. Physical H/K/B
relations and actual model acceptance remain separate host responsibilities.
"""
from fractions import Fraction
import hashlib
import json
import time
import numpy as np
from contexts import context_bytes
from data_axis import data_source_digest, make_data_stat
from limits_work import MAX_DIM
from records import DataContext, SharedBindings


def array_digest(value):
    if type(value) is not np.ndarray or value.dtype != np.dtype("float64"):
        raise ValueError("Stored FP64 raw arrays required; implicit dtype/statistic casts forbidden")
    if value.ndim not in (1, 2) or value.size > MAX_DIM*MAX_DIM:
        raise ValueError("Raw array exceeds the exact-reference attachment bound")
    if not np.isfinite(value).all():
        raise ValueError("Nonfinite raw array")
    data = np.asarray(value, dtype="<f8", order="C")
    header = json.dumps({"shape": list(data.shape), "dtype": "<f8"},
                        sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(header+b"\n"+data.tobytes()).hexdigest()


def raw_reference(observation, target, global_weights, admitted_array_digests, trace):
    """Interpret saved projected FP64 values exactly; retain global weights."""
    if type(trace) is not dict or trace:
        raise ValueError("Fresh plain trace required")
    wall, cpu = time.perf_counter(), time.process_time()
    trace.update(operation="raw_reference_attachment", status="running",
                 physical_worker_identity_verified=False, model_calls=0)
    try:
        arrays = {"observation": observation, "target": target, "global_weights": global_weights}
        if type(admitted_array_digests) is not dict or set(admitted_array_digests) != set(arrays):
            raise ValueError("All raw identities must be independently admitted")
        if type(observation) is not np.ndarray or observation.ndim != 2:
            raise ValueError("Raw observation must be a matrix")
        rows, width = observation.shape
        if not 1 <= rows <= MAX_DIM or not 1 <= width <= MAX_DIM:
            raise ValueError("Exact V1 admits at most 32 rows and 32 primal coordinates")
        if type(target) is not np.ndarray or type(global_weights) is not np.ndarray or target.shape != (rows,) or global_weights.shape != (rows,):
            raise ValueError("Raw target/global weight vectors disagree with rows")
        identities = {name: array_digest(value) for name, value in arrays.items()}
        if identities != admitted_array_digests:
            raise ValueError("Raw bytes differ from admitted source")
        if np.any(global_weights < 0):
            raise ValueError("Negative global measure")
        rational = lambda value: Fraction.from_float(float(value))
        a = tuple(tuple(rational(value) for value in row) for row in observation)
        r = tuple(rational(value) for value in target)
        weights = tuple(rational(value) for value in global_weights)
        omega = tuple(tuple(weights[i] if i == j else Fraction(0)
                            for j in range(rows)) for i in range(rows))
        upstream = {}
        trace["upstream_source_trace"] = upstream
        digest = data_source_digest(a, r, omega, upstream)
        trace.update(status="completed", array_digests=identities, rows=rows,
                     primal_width=width, binary_values_converted=rows*width+2*rows,
                     raw_digest=digest, interpretation="exact stored projected FP64 values",
                     physical_source_relation_verified=False)
        return a, r, omega, digest
    except BaseException as error:
        trace.update(status="failed", error_type=type(error).__name__, error=str(error)[:512])
        raise
    finally:
        trace.update(cpu_seconds=time.process_time()-cpu, wall_seconds=time.perf_counter()-wall)


def attach_data_stat(context, tag, raw, admitted_binding, admitted_context_digest,
                     admitted_observation_ids, trace):
    """Require complete context admission and exact ordered source roster."""
    if type(trace) is not dict or trace:
        raise ValueError("Fresh plain trace required")
    wall, cpu = time.perf_counter(), time.process_time()
    trace.update(operation="attach_data_stat", status="running",
                 physical_worker_identity_verified=False, model_calls=0)
    try:
        if type(context) is not DataContext or type(admitted_binding) is not SharedBindings:
            raise ValueError("Exact data context and shared binding types required")
        if context.binding != admitted_binding:
            raise ValueError("Complete binding differs from independently admitted host context")
        context_trace = {}
        trace["context_trace"] = context_trace
        encoded = context_bytes(context, context_trace)
        if hashlib.sha256(encoded).hexdigest() != admitted_context_digest:
            raise ValueError("Canonical context identity differs")
        parts = [part for part in context.partitions if part.tag == tag]
        if len(parts) != 1 or type(admitted_observation_ids) is not tuple or parts[0].sample_ids != admitted_observation_ids:
            raise ValueError("Ordered observation roster differs")
        if type(raw) is not tuple or len(raw) != 4 or raw[3] != parts[0].raw_digest:
            raise ValueError("Raw tuple or admitted source digest differs")
        builder_trace = {}
        trace["upstream_builder_trace"] = builder_trace
        statistic = make_data_stat(context, tag, raw[0], raw[1], raw[2], builder_trace)
        trace.update(status="completed", local_prior_applications=0,
                     context_digest=statistic.context_digest, raw_digest=statistic.raw_digest,
                     external_source_causality_verified=False,
                     independent_physical_model_check_required=True)
        return statistic
    except BaseException as error:
        trace.update(status="failed", error_type=type(error).__name__, error=str(error)[:512])
        raise
    finally:
        trace.update(cpu_seconds=time.process_time()-cpu, wall_seconds=time.perf_counter()-wall)
