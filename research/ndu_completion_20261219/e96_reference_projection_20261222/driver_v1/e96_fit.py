"""One fixed original model: same 64 words, 32 extra reverse columns, anchored cost."""
import time
import traceback
import numpy as np
import torch
from e96_arithmetic import need
from e96_arrays import LEAVES, NAMES, Replay, npz
from e96_cost import CostExpansion
from e96_projection import Aggregate
from e96_reference import PARAMETERS, reference_row
from pinned_inputs import model_identity


def failure(error):
    return dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())


def fit(seed, model, original, weight_source, data, old, cost, reader, ar, work,
        output, checkpoint, final_checkpoint, state):
    wall, cpu, primary = time.perf_counter_ns(), time.process_time_ns(), None
    record = dict(seed=seed, complete=False, returned_rows=0, completed_rows=0,
                  flag_restoration=None, model_restoration=None, cleanup_failures=[])
    state["reference_summary"], state["arrays_save_attempted"] = record, False
    parameters, flags, streams, source, result, cost_proof = {}, {}, [], None, None, None
    trace_name = str(seed) + "/E96_REFERENCE_TRACE.jsonl.gz"
    binding = ("linear" in vars(model), vars(model).get("linear"))
    try:
        checkpoint()
        need(not torch.is_inference_mode_enabled() and not model.training
             and model_identity(model) == original, "unchanged_original_model_before_reference")
        parameters = dict(model.named_parameters())
        flags = {n:p.requires_grad for n,p in parameters.items()}
        need(not any(flags.values()) and all(p.grad is None for p in parameters.values())
             and all(n in parameters for n in PARAMETERS), "clean_two_parameter_reference")
        saved = npz(reader, str(seed)+"/reference/REFERENCE_VALUES.npz",
                    ("ids","moments","gradients",*LEAVES))
        replay = Replay(seed, saved, data["ids"])
        cost_rows = reader.lines(str(seed)+"/cost/SOURCE_ROWS.jsonl.gz",512,16 << 20)
        streams.append(cost_rows)
        anchors = reader.lines(str(seed)+"/cost/PROBABILITY_ANCHORS.jsonl.gz",5120,8 << 20)
        streams.append(anchors)
        old_trace = reader.lines(str(seed)+"/reference/REFERENCE_TRACE.jsonl.gz",512,32 << 20)
        streams.append(old_trace)
        aggregate = Aggregate(ar)
        cost_sum = CostExpansion(seed, cost, model.theta["image_refiner__2__weight"].detach().tolist(), ar)
        source = dict(ids=data["ids"].copy(), moments=np.full((512,3),np.nan),
            gradients=np.full((512,3,96),np.nan), hidden=np.full((512,10,32),np.nan),
            returned=np.zeros(512,dtype=np.bool_), qualified=np.zeros(512,dtype=np.bool_))
        source.update({name:np.full((512,320),np.nan) for name in LEAVES})
        state["active_reference_arrays"] = source
        for name in PARAMETERS:
            parameters[name].requires_grad_(True)
        selected = tuple(parameters[name] for name in PARAMETERS)
        with torch.enable_grad():
            for index in range(512):
                checkpoint()
                row, anchor_rows, previous = cost_rows.next(), [anchors.next() for _ in range(10)], old_trace.next()
                identifier = int(data["ids"][index])
                need(type(row["input_index"]) is int and row["input_index"] == index
                     and type(row["identifier"]) is int and row["identifier"] == identifier,
                     "cost_row_same_reference_ID")
                reservation = work.reserve(seed,index)
                attempt = dict(seed=seed,input_index=index,identifier=identifier,complete=False,reservation=reservation)
                state["last_record"] = attempt
                error = None
                try:
                    values, gradients, arrays, hidden = reference_row(model,
                        data["public"][index:index+1],torch.from_numpy(data["targets"][index:index+1]),
                        torch.from_numpy(data["labels"][index:index+1]),selected,checkpoint,
                        dict(seed=seed,input_index=index,identifier=identifier),attempt)
                    source["moments"][index] = [values[n] for n in NAMES]
                    source["gradients"][index] = [gradients[n] for n in NAMES]
                    source["hidden"][index] = hidden
                    for name in LEAVES:
                        source[name][index] = arrays[name].reshape(320)
                    source["returned"][index] = True
                    record["returned_rows"] += 1
                    attempt["old_replay"] = replay.row(index,previous,attempt,values,gradients,arrays,hidden)
                    aggregate.add(index,values,gradients)
                    cost_sum.add(row,hidden.tolist(),anchor_rows)
                    source["qualified"][index] = True
                    record["completed_rows"] += 1
                    attempt["complete"] = True
                except BaseException as caught:
                    error = caught
                    attempt["attempt_failure"] = failure(caught)
                finally:
                    try:
                        work.observe(seed,index,attempt)
                        attempt["arithmetic_after"] = ar.report()
                        final_checkpoint()
                        output.append(trace_name,attempt)
                    except BaseException as caught:
                        attempt["evidence_failure"] = failure(caught)
                        if error is None:
                            error = caught
                if error is not None:
                    raise error
        for stream in streams:
            stream.finish()
        need(replay.rows == 512 and source["returned"].all() and source["qualified"].all()
             and all(np.isfinite(v).all() for v in source.values()), "complete_all_512_E96_rows")
        new_cost, cost_proof = cost_sum.finish()
        result = aggregate.finish(old,new_cost,cost_proof)
        cost_proof["actual_fixed_weight_binding"] = weight_source
        record.update(arithmetic_after=ar.report(), old_64_replayed_rows=replay.rows,
                      computations_complete=True, fixed_weight_binding=weight_source)
        checkpoint()
    except BaseException as caught:
        primary = caught
        record["failure"] = failure(caught)
    finally:
        for name, flag in flags.items():
            try:
                parameters[name].requires_grad_(flag)
            except BaseException as caught:
                record["cleanup_failures"].append(failure(caught))
                if primary is None:
                    primary = caught
        for action in ("flags", "model", "observer"):
            try:
                if action == "flags":
                    need(flags and all(p.requires_grad == flags[n] and p.grad is None
                         for n,p in parameters.items()), "all_original_grad_flags_restored")
                    record["flag_restoration"] = True
                elif action == "model":
                    observed = model_identity(model)
                    record["final_model_identity"] = observed
                    need(observed == original, "all_original_model_words_unchanged")
                    record["model_restoration"] = True
                else:
                    owned, previous = binding
                    restored = (("linear" in vars(model) and vars(model)["linear"] is previous)
                                if owned else "linear" not in vars(model))
                    record["observer_restored"] = restored
                    need(restored, "original_observer_binding")
            except BaseException as caught:
                record["cleanup_failures"].append(failure(caught))
                if primary is None:
                    primary = caught
        for stream in streams:
            try:
                stream.close()
            except BaseException as caught:
                record["cleanup_failures"].append(failure(caught))
                if primary is None:
                    primary = caught
        try:
            output.close_stream(trace_name)
            need(not output.errors, "E96_trace_closed_without_error")
        except BaseException as caught:
            record["cleanup_failures"].append(failure(caught))
            if primary is None:
                primary = caught
        record.update(wall_before_arrays_ns=time.perf_counter_ns()-wall,
                      cpu_before_arrays_ns=time.process_time_ns()-cpu,
                      saved_streams=[v.report() for v in streams])
    if primary is not None:
        if source is not None and not output.errors:
            try:
                final_checkpoint()
                state["arrays_save_attempted"] = True
                output.arrays(str(seed)+"/PARTIAL_E96_REFERENCE.npz",source)
                record["partial_arrays_saved"] = True
            except BaseException as caught:
                record["cleanup_failures"].append(failure(caught))
        raise primary
    try:
        final_checkpoint()
        state["arrays_save_attempted"] = True
        output.arrays(str(seed)+"/E96_REFERENCE_VALUES.npz",source)
        output.json(str(seed)+"/E96_COST_EXTENSION.json",cost_proof)
        output.json(str(seed)+"/E96_PROJECTION.json",result)
        final_checkpoint()
        need(not output.errors, "all_E96_seed_evidence_written")
        record["complete"] = True
        state["active_reference_arrays"] = None
        return result
    except BaseException as caught:
        record["failure"] = failure(caught)
        raise
