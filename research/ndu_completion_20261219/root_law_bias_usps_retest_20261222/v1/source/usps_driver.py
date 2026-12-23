"""One fixed full-domain evaluation of all three saved candidates; never refit or select a replacement."""
from contextlib import contextmanager
import time
import numpy as np
import torch
from forward_ledger import need
from interval_math import COUNTS
from pinned_inputs import model_identity
from usps_admission import SEEDS, admit, snapshot
from usps_inputs import load_inputs
from usps_phases import array_identity, endpoint_pair, failure, stacked
from usps_summary import ROWS, ID_BASE, Summary
from usps_work import Work, validate_plan


@contextmanager
def phase(records, name):
    record = dict(name=name, complete=False)
    records.append(record)
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    try:
        yield
        record["complete"] = True
    finally:
        record.update(wall_ns=time.perf_counter_ns() - wall, cpu_ns=time.process_time_ns() - cpu)


def converted(data):
    need(set(data) == {"x", "target", "labels", "ids"}, "fixed_converted_inventory")
    x, target, labels, ids = (data[k] for k in ("x", "target", "labels", "ids"))
    need(x.shape == (ROWS, 128) and x.dtype == np.float64 and target.shape == (ROWS, 64)
         and target.dtype == np.float64 and labels.shape == ids.shape == (ROWS,)
         and labels.dtype == ids.dtype == np.int64, "exact_converted_layout")
    need(np.isfinite(x).all() and np.isfinite(target).all() and ((0 <= target) & (target <= 1)).all()
         and ((0 <= labels) & (labels < 10)).all()
         and np.array_equal(ids, np.arange(ID_BASE, ID_BASE + ROWS, dtype=np.int64)), "full_usps_source_order")
    mask = np.asarray([(r + c) % 2 == 0 for r in range(8) for c in range(8)], dtype=np.float64)
    need(np.array_equal(x[:, 64:], np.broadcast_to(mask, (ROWS, 64)))
         and np.array_equal(x[:, :64], target * mask), "fixed_public_checkerboard")
    return torch.from_numpy(x)


def retain_partial(state, output, ids):
    if output.errors:
        return dict(attempted=False, reason="prior_output_error_no_failed_write_retry")
    kept = dict(attempted=False, arrays_written=[])
    pending = state.get("pending_volume")
    if pending is not None and pending["pairs"] and not pending["save_attempted"]:
        kept["attempted"] = True
        output.arrays("PARTIAL_VOLUME.npz", stacked(pending["pairs"], pending["indices"], ids))
        kept["arrays_written"].append("PARTIAL_VOLUME.npz")
    arrays = {role + "_" + key: value for role, values in state.get("active_arrays", {}).items()
              for key, value in values.items()}
    if arrays:
        kept["attempted"] = True
        output.arrays("PARTIAL_ENDPOINT.npz", arrays)
        kept["arrays_written"].append("PARTIAL_ENDPOINT.npz")
    return kept


def execute(bindings, output, checkpoint, plan):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    work, reads, windows, summaries = Work(), [], [], {}
    state = dict(models={}, originals={}, linear_bindings={}, edits={})
    source_arrays, before_arrays, after_arrays, cleanup = {}, {}, {}, {}
    before, after, admission, conversion, first, partial = None, None, None, None, None, None
    conversion_event = dict(attempted=False, returned=False)
    complete = False
    interval_before = dict(COUNTS)
    try:
        limits = validate_plan(plan)
        need(output.total_bytes == limits["output_limit_bytes"] - (8 << 20), "same_frozen_output_quota")
        with phase(windows, "admit_all_three_frozen_candidates"):
            checkpoint()
            before = snapshot(bindings)
            admission = admit(bindings, reads, checkpoint, state)
            need(len(state["edits"]) == 3, "three_candidates_before_decoder")
            output.json("CANDIDATE_ADMISSION.json", admission)
        with phase(windows, "one_complete_official_test_conversion"):
            checkpoint()
            conversion_event["attempted"] = True
            decode_wall, decode_cpu = time.perf_counter_ns(), time.process_time_ns()
            try:
                data, conversion = load_inputs(bindings["raw"]["path"], bindings["raw"]["sha256"])
                conversion_event.update(returned=True, rows_returned=ROWS)
            finally:
                conversion_event.update(wall_ns=time.perf_counter_ns() - decode_wall,
                                        cpu_ns=time.process_time_ns() - decode_cpu)
            public = converted(data)
            checkpoint()
            source_arrays.update(data, public_tensor=public)
            before_arrays.update({k: array_identity(v) for k, v in source_arrays.items()})
            output.arrays("USPS_INPUTS.npz", data)
            output.json("CONVERSION.json", conversion)
            output.json("INPUT_ORDER.json", dict(input_indices=list(range(ROWS)), ids=data["ids"].tolist(),
                source_raw=bindings["raw"], all_three_candidates_admitted_before_decode=True,
                conversion=conversion, new_fits=0, live_arguments="public x only; target and label used after endpoint return"))
        with phase(windows, "all_frozen_candidates_and_full_endpoints"):
            for seed in SEEDS:
                tag, summary = str(seed), Summary(seed)
                model, edit = state["models"][seed], state["edits"][seed]
                ce_path = tag + "/CE_INTERVALS.jsonl.gz"
                for start in range(0, ROWS, 32):
                    end = min(start + 32, ROWS)
                    trace = tag + "/TRACE_" + str(start).zfill(4) + ".jsonl.gz"
                    pending = dict(seed=seed, start=start, end=end, pairs=[], indices=[], save_attempted=False)
                    state["pending_volume"] = pending
                    for index in range(start, end):
                        checkpoint()
                        arrays, pair, before_ce, after_ce = endpoint_pair(seed, index, model, edit, data,
                            public, output, trace, work, checkpoint, state)
                        ce_record = summary.add(index, int(data["ids"][index]), pair, before_ce, after_ce)
                        output.append(ce_path, ce_record)
                        pending["pairs"].append(arrays)
                        pending["indices"].append(index)
                        state.pop("active_arrays", None)
                        work.rows += 1
                    need(pending["indices"] == list(range(start, end)), "complete_variable_final_volume")
                    payload = stacked(pending["pairs"], pending["indices"], data["ids"])
                    pending["save_attempted"] = True
                    output.arrays(tag + "/ARRAYS_" + str(start).zfill(4) + ".npz", payload)
                    output.close_stream(trace)
                    need(not output.errors and output.records[trace] == end - start, "all_volume_trace_rows")
                    work.volumes += 1
                    state.pop("pending_volume")
                    checkpoint()
                output.close_stream(ce_path)
                need(not output.errors and output.records[ce_path] == ROWS, "all_endpoint_ce_intervals")
                summaries[tag] = summary.finish()
                output.json(tag + "/SUMMARY.json", summaries[tag])
        work.check()
        need(set(summaries) == {str(s) for s in SEEDS}, "all_three_reported_without_selection")
        checkpoint()
        complete = True
    except BaseException as error:
        first = failure(error)
    finally:
        for seed, model in state["models"].items():
            item = dict(restored=False, observer_restored=False)
            cleanup[str(seed)] = item
            try:
                edit = state["edits"].get(seed)
                if edit is not None:
                    with torch.inference_mode():
                        edit("baseline")
                need(model_identity(model) == state["originals"][seed], "final_original_parameters_and_buffers")
                item["restored"] = True
                owned, previous = state["linear_bindings"][seed]
                item["observer_restored"] = (("linear" in vars(model) and vars(model)["linear"] is previous)
                    if owned else "linear" not in vars(model))
                need(item["observer_restored"], "final_linear_binding")
                if edit is not None:
                    roles = edit.report()
                    item.update(assignments=roles["assignments"], candidate_identity=roles["candidate_identity"])
                    output.json(str(seed) + "/ROLE_OBSERVATIONS.json", roles)
            except BaseException as error:
                item["failure"] = failure(error)
                if first is None:
                    first = item["failure"]
        try:
            after = snapshot(bindings)
            need(before is not None and before == after, "all_original_input_bytes_unchanged")
            after_arrays = {k: array_identity(v) for k, v in source_arrays.items()}
            need(before_arrays == after_arrays, "all_converted_arrays_unchanged")
            if complete:
                need(conversion_event["returned"] is True and len(reads) == 12
                     and all(r["opened"] and r["returned"] for r in reads)
                     and len(cleanup) == 3 and all(c["restored"] and c["observer_restored"]
                     and c.get("assignments") == 8029 for c in cleanup.values()), "complete_evaluation_and_restoration")
        except BaseException as error:
            if first is None:
                first = failure(error)
            else:
                state["final_identity_failure"] = failure(error)
        if first is not None:
            try:
                partial = retain_partial(state, output, source_arrays.get("ids"))
            except BaseException as error:
                partial = dict(complete=False, failure=failure(error))
        output.close()
    return dict(schema="hepta.usps.complete-frozen-candidate-evaluation.v1",
        passed=complete and first is None and not output.errors, failure=first, plan=plan,
        actual_work=work.report(), phase_windows=windows, npz_reads=reads, candidate_admission=admission,
        conversion=conversion, conversion_observation=conversion_event, input_before=before, input_after=after,
        array_before=before_arrays, array_after=after_arrays, model_cleanup=cleanup, summaries=summaries,
        last_attempt=None if complete and first is None else state.get("last_record"),
        final_identity_failure=state.get("final_identity_failure"), partial_preservation=partial,
        interval_primitive_work={k: v - interval_before.get(k, 0) for k, v in COUNTS.items()},
        io_before_final_result=output.report(), elapsed_before_result_ns=time.perf_counter_ns() - wall,
        cpu_before_result_ns=time.process_time_ns() - cpu, new_fit_calls=0, explicit_sampler_draws=0,
        all_three_including_training_rejections=True, population_improvement_proven=False,
        production_adopted=False, scientific_pass_is_not_candidate_acceptance=True,
        evaluation_role="fixed_external_distribution_retest", official_test_domain_previously_exposed=True,
        real_holdout_qualified=False,
        scope="Previously exposed fixed USPS domain; no refit or selection. Mean conditional CE is not uniform-root CE.")
