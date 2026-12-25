"""Actual batch-one endpoints reuse the frozen generator, q+ compiler, independent law and scorer."""
import time
import traceback
import numpy as np
from forward_ledger import need
from endpoint_row import attempt as endpoint_attempt
from staged_metrics import endpoint, paired
from external_pair_support import ExternalAcceptance as StagedAcceptance
from weight_witness import compare

ROLES = ("baseline", "candidate")


def failure(error):
    return dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())


def stacked(pairs, indices, ids):
    need(pairs and len(pairs) == len(indices) <= 32, "bounded_pair_volume")
    result = dict(input_index=np.asarray(indices, dtype=np.int64), ids=ids[indices].copy())
    for role in ROLES:
        keys = set(pairs[0][role])
        need(all(set(p[role]) == keys for p in pairs), "complete_endpoint_volume_inventory")
        for key in sorted(keys):
            result[role + "_" + key] = np.stack([p[role][key] for p in pairs])
    return result


def pair_attempt(seed, index, model, edit, public, targets, labels, ids,
                 witnesses, summary, output, trace, work, checkpoint, state, baseline_cache):
    wall, cpu, primary = time.perf_counter_ns(), time.process_time_ns(), None
    record = dict(seed=seed, input_index=index, identifier=int(ids[index]), complete=False, endpoints={})
    arrays, metrics = {}, {}
    state["last_record"], state["active_arrays"] = record, arrays
    try:
        for role in ROLES:
            current, values = {}, {}
            record["endpoints"][role], arrays[role] = current, values
            spec = dict(seed=seed, weight_role=role, input_index=index, identifier=int(ids[index]))
            if role == "baseline":
                registry = baseline_cache.attempt(model, public[index:index + 1], spec, edit, checkpoint,
                                                  current, values, targets[index], int(labels[index]))
            else:
                registry = endpoint_attempt(model, public[index:index + 1], spec, edit, checkpoint, current, values)
            if index == 0:
                need(compare(witnesses, seed, role, values) == 5, "all_selected_path_witnesses")
            metrics[role] = endpoint(values, registry, targets[index], int(labels[index]),
                                     current, work.proof, checkpoint)
        result = paired(arrays["baseline"], arrays["candidate"], metrics["baseline"], metrics["candidate"])
        staged = summary.add(index, int(ids[index]), arrays, metrics, result)
        record.update(paired=result["record"], root_mixture_row_moments=None,
                      CE_evaluation_status="not_evaluated", staged_CE_payload=staged,
                      integer_MAC_identity=summary.last_MAC_identity, complete=True)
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
            record["trace_or_work_failure"] = failure(error)
            if primary is None:
                primary = error
    if primary is not None:
        raise primary
    need(record["complete"], "actual_endpoint_pair_complete")
    return arrays


def evaluate_seed(seed, model, edit, public, targets, labels, ids,
                  witnesses, output, work, checkpoint, state, baseline_cache):
    summary = StagedAcceptance(seed, work)
    for start in range(0, 512, 32):
        baseline_cache.open_volume(seed, baseline_cache.active["k"], start)
        trace = str(seed) + "/TRACE_" + str(start).zfill(3) + ".jsonl.gz"
        pending = dict(seed=seed, start=start, pairs=[], indices=[], save_attempted=False)
        state["pending_volume"] = pending
        for index in range(start, start + 32):
            arrays = pair_attempt(seed, index, model, edit, public, targets, labels, ids,
                                  witnesses, summary, output, trace, work, checkpoint, state, baseline_cache)
            pending["pairs"].append(arrays)
            pending["indices"].append(index)
            state.pop("active_arrays", None)
            work.rows += 1
        need(pending["indices"] == list(range(start, start + 32)), "full_volume_order")
        values = stacked(pending["pairs"], pending["indices"], ids)
        pending["save_attempted"] = True
        output.arrays(str(seed) + "/ARRAYS_" + str(start).zfill(3) + ".npz", values)
        output.close_stream(trace)
        need(not output.errors and output.records[trace] == 32, "complete_endpoint_volume_written")
        baseline_cache.close_volume()
        state.pop("pending_volume")
        work.volumes += 1
        checkpoint()
    report = summary.finish(output.output, checkpoint)
    output.json(str(seed) + "/SUMMARY.json", report)
    return report
