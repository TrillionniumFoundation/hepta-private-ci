"""One real reverse pass over all 512 training contexts; parameters are restored before any proposal is used."""
import time
import traceback
import numpy as np
import torch
from forward_ledger import need
from pinned_inputs import model_identity
from proposal_core import RootAggregate
from reference_graph import reference_row, MOMENTS

PARAMETER = "theta.image_refiner__2__bias"


def failure(error):
    return dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())


def fit_reference(seed, model, original, public, targets, labels, ids, output, checkpoint, state):
    wall, cpu, primary = time.perf_counter_ns(), time.process_time_ns(), None
    result, parameters, flags, enabled = None, {}, {}, False
    record = dict(seed=seed, complete=False, original_identity=original, flag_restoration=None,
                  model_restoration=None, completed_rows=0, failure=None, cleanup_failures=[])
    state["reference_summary"] = record
    source = dict(ids=ids.copy(), moments=np.full((512, 3), np.nan, dtype=np.float64),
                  gradients=np.full((512, 3, 64), np.nan, dtype=np.float64))
    for name in ("probability", "quality", "pixel", "reward"):
        source[name] = np.full((512, 320), np.nan, dtype=np.float64)
    state["active_reference_arrays"] = source
    trace = str(seed) + "/REFERENCE_TRACE.jsonl.gz"
    try:
        checkpoint()
        need(not torch.is_inference_mode_enabled() and not model.training
             and model_identity(model) == original, "original_reference_model")
        parameters = dict(model.named_parameters())
        flags = {name: p.requires_grad for name, p in parameters.items()}
        need(PARAMETER in parameters and not any(flags.values())
             and all(p.grad is None for p in parameters.values()), "clean_reference_grad_state")
        need(tuple(public.shape) == (512, 128) and public.dtype == torch.float64
             and public.device.type == "cpu" and targets.shape == (512, 64)
             and targets.dtype == np.float64 and labels.shape == ids.shape == (512,)
             and labels.dtype == ids.dtype == np.int64 and len(set(ids.tolist())) == 512,
             "fixed_reference_population")
        bias = parameters[PARAMETER]
        aggregate = RootAggregate(seed, tuple(float(v) for v in bias.detach()))
        state["root_aggregate"] = aggregate
        bias.requires_grad_(True)
        enabled = True
        with torch.enable_grad():
            for index in range(512):
                attempt = dict(seed=seed, input_index=index, identifier=int(ids[index]), complete=False)
                state["last_record"] = attempt
                row_wall, row_cpu, row_error = time.perf_counter_ns(), time.process_time_ns(), None
                try:
                    values, gradients, arrays = reference_row(model, public[index:index + 1],
                        torch.from_numpy(targets[index:index + 1]),
                        torch.from_numpy(labels[index:index + 1]), bias, checkpoint,
                        dict(seed=seed, input_index=index, identifier=int(ids[index])), attempt)
                    need(attempt["completed"] and attempt["observer_restored"] is True, "returned_reference_row")
                    aggregate.add_row(index, values, gradients)
                    source["moments"][index] = [values[n] for n in MOMENTS]
                    source["gradients"][index] = [gradients[n] for n in MOMENTS]
                    for name in arrays:
                        source[name][index] = arrays[name].reshape(320)
                    record["completed_rows"] += 1
                    attempt["complete"] = True
                except BaseException as error:
                    row_error = error
                    attempt["attempt_failure"] = failure(error)
                finally:
                    attempt.update(attempt_wall_before_trace_ns=time.perf_counter_ns() - row_wall,
                                   attempt_cpu_before_trace_ns=time.process_time_ns() - row_cpu)
                    try:
                        output.append(trace, attempt)
                    except BaseException as error:
                        attempt["trace_failure"] = failure(error)
                        if row_error is None:
                            row_error = error
                if row_error is not None:
                    raise row_error
        proposed, proposal = aggregate.finish()
        need(all(np.isfinite(v).all() for v in source.values()) and record["completed_rows"] == 512,
             "complete_reverse_evidence")
        record["proposal"] = proposal
        result = proposed, proposal
    except BaseException as error:
        primary = error
        record["failure"] = failure(error)
    finally:
        if enabled:
            for name, parameter in parameters.items():
                try:
                    parameter.requires_grad_(flags[name])
                except BaseException as error:
                    record["cleanup_failures"].append(failure(error))
                    if primary is None:
                        primary = error
        try:
            need(flags and all(p.requires_grad == flags[n] and p.grad is None
                               for n, p in parameters.items()), "reference_grad_flags_restored")
            record["flag_restoration"] = True
            observed = model_identity(model)
            record["final_model_identity"] = observed
            need(observed == original, "reference_model_bytes_unchanged")
            record["model_restoration"] = True
        except BaseException as error:
            record["cleanup_failures"].append(failure(error))
            if primary is None:
                primary = error
        try:
            output.close_stream(trace)
            need(not output.errors, "reference_trace_io_closed")
        except BaseException as error:
            record["cleanup_failures"].append(failure(error))
            if primary is None:
                primary = error
        record.update(wall_before_arrays_ns=time.perf_counter_ns() - wall,
                      cpu_before_arrays_ns=time.process_time_ns() - cpu,
                      complete=primary is None and record["completed_rows"] == 512)
    if primary is not None:
        raise primary
    checkpoint()
    output.arrays(str(seed) + "/REFERENCE_VALUES.npz", source)
    output.json(str(seed) + "/PROPOSAL.json", result[1])
    record["evidence_written"] = True
    state["active_reference_arrays"] = None
    return result
