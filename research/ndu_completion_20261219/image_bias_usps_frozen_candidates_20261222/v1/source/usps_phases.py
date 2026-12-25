"""Per-attempt outer timing and complete paired arrays; target and labels never enter live operators."""
import hashlib
import time
import traceback
import numpy as np
import torch
from forward_ledger import need
from endpoint_row import attempt
from endpoint_metrics import endpoint, paired

ROLES = ("baseline", "candidate")


def failure(error):
    return dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())


def array_identity(value):
    a = value.detach().numpy() if isinstance(value, torch.Tensor) else value
    return dict(shape=list(a.shape), dtype=a.dtype.str,
                sha256=hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest())


def observed(call, record, work):
    wall, cpu, primary, result = time.perf_counter_ns(), time.process_time_ns(), None, None
    try:
        result = call()
    except BaseException as error:
        primary = error
        record["driver_failure"] = failure(error)
    finally:
        try:
            work.observe(record)
        except BaseException as error:
            record["work_observation_failure"] = failure(error)
            if primary is None:
                primary = error
        record.update(driver_wall_ns=time.perf_counter_ns() - wall,
                      driver_cpu_ns=time.process_time_ns() - cpu)
    if primary is not None:
        raise primary
    return result


def endpoint_pair(seed, index, model, edit, data, public, output, trace, work, checkpoint, state):
    identifier = int(data["ids"][index])
    record = dict(seed=seed, input_index=index, identifier=identifier, complete=False, endpoints={})
    wall, cpu, primary = time.perf_counter_ns(), time.process_time_ns(), None
    arrays, metrics, cache, result = {}, {}, {}, None
    state["last_record"], state["active_arrays"] = record, arrays
    try:
        for role in ROLES:
            current, values = {}, {}
            record["endpoints"][role], arrays[role] = current, values
            spec = dict(seed=seed, weight_role=role, input_index=index, identifier=identifier)
            registry = observed(lambda: attempt(model, public[index:index + 1], spec, edit,
                                               checkpoint, current, values), current, work)
            metrics[role] = endpoint(values, registry, data["target"][index], int(data["labels"][index]),
                                     current, cache, work.proof, checkpoint)
        result = paired(arrays["baseline"], arrays["candidate"], metrics["baseline"], metrics["candidate"])
        record.update(paired=result["record"], array_identities={
            role: {k: array_identity(v) for k, v in values.items()} for role, values in arrays.items()}, complete=True)
        checkpoint()
    except BaseException as error:
        primary = error
        record.update(failure=failure(error), complete=False)
    finally:
        record.update(wall_before_trace_ns=time.perf_counter_ns() - wall,
                      cpu_before_trace_ns=time.process_time_ns() - cpu)
        try:
            output.append(trace, record)
        except BaseException as error:
            record["trace_write_failure"] = failure(error)
            if primary is None:
                primary = error
    if primary is not None:
        raise primary
    need(record["complete"] and result is not None, "complete_paired_endpoint")
    return arrays, result, metrics["baseline"]["interval"], metrics["candidate"]["interval"]


def stacked(pairs, indices, ids):
    need(pairs and len(pairs) == len(indices) <= 32, "bounded_pair_volume")
    values = dict(input_index=np.asarray(indices, dtype=np.int64), ids=ids[indices].copy())
    for role in ROLES:
        keys = set(pairs[0][role])
        need(all(set(p[role]) == keys for p in pairs), "complete_array_inventory")
        for key in sorted(keys):
            values[role + "_" + key] = np.stack([p[role][key] for p in pairs])
    return values
