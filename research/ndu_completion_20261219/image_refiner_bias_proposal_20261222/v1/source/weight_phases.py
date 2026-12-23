"""Sequential real phases with preserved first errors and bounded complete evidence."""
import time
import traceback
import numpy as np
from bias_fit import BiasFit
from bias_edit import PARAMETER
from forward_ledger import need
from pinned_inputs import model_identity
from fit_physical import attempt as fit_attempt
from endpoint_row import attempt as endpoint_attempt
from endpoint_metrics import endpoint, paired
from weight_witness import compare


def failure(error):
    return dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())


def observed(phase, record, work, call, emit=None):
    wall, cpu, primary, result = time.perf_counter_ns(), time.process_time_ns(), None, None
    try:
        result = call()
    except BaseException as error:
        primary = error
        record["driver_failure"] = failure(error)
    finally:
        try:
            work.observe(phase, record)
        except BaseException as error:
            record["work_observation_failure"] = failure(error)
            if primary is None:
                primary = error
        record.update(driver_wall_before_trace_ns=time.perf_counter_ns() - wall,
                      driver_cpu_before_trace_ns=time.process_time_ns() - cpu)
        if emit is not None:
            try:
                emit(record)
            except BaseException as error:
                record["trace_write_failure"] = failure(error)
                if primary is None:
                    primary = error
    if primary is not None:
        raise primary
    return result


def fit_seed(seed, model, original, public, targets, ids, output, work, checkpoint, state):
    parameter = dict(model.named_parameters())[PARAMETER]
    accumulator = BiasFit(tuple(float(v) for v in parameter.detach()))
    state["accumulators"][seed] = accumulator
    values = np.full((512, 10, 64), np.nan, dtype=np.float64)
    trace = str(seed) + "/FIT_TRACE.jsonl.gz"
    for index in range(512):
        record = dict(seed=seed, identifier=int(ids[index]), complete=False)
        state["last_record"] = record
        values[index] = observed("fit", record, work,
            lambda: fit_attempt(model, public[index:index + 1],
                tuple(float(v) for v in targets[index]), index, accumulator, checkpoint, record),
            lambda row: output.append(trace, row))
    need(model_identity(model) == original, "unchanged_model_after_fit")
    output.close_stream(trace)
    need(not output.errors, "fit_trace_closed")
    proposed, report = accumulator.finish()
    work.fit_finished(accumulator.work)
    state["proposals"][seed] = report
    report.update(seed=seed, input_order="original pinned 512 rows; all ten token contexts",
                  full_original_model_identity=original)
    output.arrays(str(seed) + "/FIT_LOGITS.npz",
                  dict(ids=ids.copy(), logits=values, input_index=np.arange(512, dtype=np.int64)))
    output.json(str(seed) + "/PROPOSAL.json", report)
    return proposed


def endpoint_pair(seed, index, model, edit, public, target, label, ids,
                  witnesses, output, trace, work, checkpoint, state):
    record = dict(seed=seed, input_index=index, identifier=int(ids[index]),
                  complete=False, endpoints={})
    state["last_record"] = record
    wall, cpu, primary = time.perf_counter_ns(), time.process_time_ns(), None
    arrays, metrics, cache, result = {}, {}, {}, None
    state["active_arrays"] = arrays
    try:
        for role in ("baseline", "candidate"):
            current, values = {}, {}
            record["endpoints"][role] = current
            arrays[role] = values
            spec = dict(seed=seed, weight_role=role, input_index=index, identifier=int(ids[index]))
            registry = observed("endpoint", current, work,
                lambda: endpoint_attempt(model, public[index:index + 1], spec, edit,
                                         checkpoint, current, values))
            if index == 0:
                need(compare(witnesses, seed, role, values) == 5, "five_actual_witness_comparisons")
            metrics[role] = endpoint(values, registry, target, label, current, cache,
                                     work.proof, checkpoint)
        result = paired(arrays["baseline"], arrays["candidate"],
                        metrics["baseline"], metrics["candidate"])
        record.update(paired=result["record"], complete=True)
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
    return arrays, result
