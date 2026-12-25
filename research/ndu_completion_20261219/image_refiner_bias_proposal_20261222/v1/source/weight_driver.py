"""One fixed shared-bias proposal per seed; all training and counterfactual costs are retained."""
from contextlib import contextmanager
import hashlib
import time
import numpy as np
import torch
from bias_edit import BiasEdit
from forward_ledger import need
from interval_math import COUNTS
from pinned_inputs import model_identity, raw
from seed_summary import SeedSummary
from weight_inputs import SEEDS, inputs_snapshot, public_and_targets, scoring_labels, admitted_model
from weight_phases import failure, observed, fit_seed, endpoint_pair
from weight_witness import ROUTES, attempt as witness_attempt, check_set
from weight_work import Work

ROLES = ("baseline", "candidate")


@contextmanager
def phase(records, name):
    event = dict(name=name, complete=False)
    records.append(event)
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    try:
        yield
        event["complete"] = True
    finally:
        event.update(wall_ns=time.perf_counter_ns() - wall, cpu_ns=time.process_time_ns() - cpu)


def array_identity(value):
    a = value.detach().numpy() if isinstance(value, torch.Tensor) else value
    return dict(shape=list(a.shape), dtype=a.dtype.str,
                sha256=hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest())


def stacked(pairs, indices, ids):
    need(pairs and len(pairs) == len(indices) <= 32, "bounded_pair_volume")
    values = dict(input_index=np.asarray(indices, dtype=np.int64), ids=ids[indices].copy())
    for role in ROLES:
        keys = set(pairs[0][role])
        need(all(set(p[role]) == keys for p in pairs), "same_complete_array_inventory")
        for key in sorted(keys):
            values[role + "_" + key] = np.stack([p[role][key] for p in pairs])
    return values


def retain_partial(state, output, ids):
    kept = dict(attempted=False, arrays_written=[], scope="Best effort within the original caps; never retry a failed write.")
    if output.errors:
        kept["reason"] = "prior_output_error_no_payload_retry"
        return kept
    pending = state.get("pending_volume")
    if pending is not None and pending["pairs"] and not pending["save_attempted"]:
        kept["attempted"] = True
        output.arrays("PARTIAL_VOLUME.npz", stacked(pending["pairs"], pending["indices"], ids))
        kept["arrays_written"].append("PARTIAL_VOLUME.npz")
    values = {role + "_" + key: a for role, member in state.get("active_arrays", {}).items()
              for key, a in member.items()}
    if values:
        kept["attempted"] = True
        output.arrays("PARTIAL_ENDPOINT.npz", values)
        kept["arrays_written"].append("PARTIAL_ENDPOINT.npz")
    return kept


def execute(bindings, output, checkpoint):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    work, reads, witnesses, windows, summaries = Work(), [], [], [], {}
    state = dict(accumulators={}, proposals={}, models={}, originals={}, edits={}, bindings={})
    first, input_before, input_after, complete = None, None, None, False
    source_arrays, array_before, array_after, cleanup, partial = {}, {}, {}, {}, None
    interval_before = dict(COUNTS)
    try:
        with phase(windows, "input_admission"):
            checkpoint()
            input_before = inputs_snapshot(bindings)
            public, ids, targets = public_and_targets(bindings["data"], reads)
            source_arrays.update(public=public, ids=ids, targets=targets)
            array_before.update({k: array_identity(v) for k, v in source_arrays.items()})
            output.json("INPUT_ORDER.json", dict(input_indices=list(range(512)), ids=ids.tolist(),
                training_data=bindings["data"], unexposed_holdout=False,
                label_not_yet_decoded=True, target_role="offline_fit_and_endpoint_score_only"))
        with phase(windows, "admission_and_analytic_training"):
            for seed in SEEDS:
                checkpoint()
                model, original, metadata = admitted_model(bindings, seed, reads)
                state["models"][seed], state["originals"][seed] = model, original
                state["bindings"][seed] = ("linear" in vars(model), vars(model).get("linear"))
                proposed = fit_seed(seed, model, original, public, targets, ids,
                                    output, work, checkpoint, state)
                state["edits"][seed] = BiasEdit(model, original, proposed)
                state["proposals"][seed]["STEP600_metadata_schema"] = metadata["schema"]
        with phase(windows, "thirty_actual_selected_paths"):
            for seed in SEEDS:
                model, edit = state["models"][seed], state["edits"][seed]
                for role in ROLES:
                    for route in ROUTES:
                        spec = dict(seed=seed, weight_role=role, route=route,
                                    input_index=0, identifier=int(ids[0]))
                        record = dict(complete=False)
                        witnesses.append(record)
                        state["last_record"] = record
                        observed("witness", record, work,
                            lambda: witness_attempt(model, public[:1], spec, edit, checkpoint, record),
                            lambda row: output.append("WITNESSES_TRACE.jsonl.gz", row))
                output.arrays(str(seed) + "/CANDIDATE_BIAS.npz",
                              dict(image_refiner_2_bias=edit.candidate_array()))
            check_set(witnesses)
            need(all(r["spec"]["identifier"] == int(ids[0]) for r in witnesses), "witness_input_identity")
            output.close_stream("WITNESSES_TRACE.jsonl.gz")
            need(not output.errors, "witness_stream_closed")
        with phase(windows, "post_witness_label_admission"):
            labels = scoring_labels(bindings["data"], reads, witnesses)
            source_arrays["labels"] = labels
            array_before["labels"] = array_identity(labels)
            need(len(reads) == 12 and all(r["opened"] and r["returned"] for r in reads)
                 and len({r["path"] for r in reads}) == 10, "twelve_reads_ten_pinned_inputs")
        with phase(windows, "complete_new_old_endpoint_laws"):
            for seed in SEEDS:
                summary = SeedSummary(seed)
                model, edit = state["models"][seed], state["edits"][seed]
                for start in range(0, 512, 32):
                    trace = str(seed) + "/TRACE_" + str(start).zfill(3) + ".jsonl.gz"
                    pending = dict(seed=seed, start=start, pairs=[], indices=[], save_attempted=False)
                    state["pending_volume"] = pending
                    for index in range(start, start + 32):
                        arrays, pair = endpoint_pair(seed, index, model, edit, public, targets[index],
                            int(labels[index]), ids, witnesses, output, trace, work, checkpoint, state)
                        summary.add(index, int(ids[index]), pair)
                        pending["pairs"].append(arrays)
                        pending["indices"].append(index)
                        state.pop("active_arrays", None)
                        work.rows += 1
                    need(pending["indices"] == list(range(start, start + 32)), "complete_volume_order")
                    payload = stacked(pending["pairs"], pending["indices"], ids)
                    pending["save_attempted"] = True
                    output.arrays(str(seed) + "/ARRAYS_" + str(start).zfill(3) + ".npz", payload)
                    output.close_stream(trace)
                    need(not output.errors and output.records[trace] == 32, "complete_volume_written")
                    work.volumes += 1
                    state.pop("pending_volume")
                    checkpoint()
                summaries[str(seed)] = summary.finish()
                output.json(str(seed) + "/SUMMARY.json", summaries[str(seed)])
        check_set(witnesses)
        need(all(r.get("full_endpoint_comparison", {}).get("terminal_equal") is True
                 and r["full_endpoint_comparison"]["actor_fields_equal"] is True for r in witnesses),
             "all_thirty_selected_complete_endpoint_comparisons")
        output.json("WITNESSES_COMPLETE.json", witnesses)
        work.check()
        need(set(summaries) == {str(s) for s in SEEDS}, "three_independent_summaries")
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
                owned, previous = state["bindings"][seed]
                item["observer_restored"] = (("linear" in vars(model) and vars(model)["linear"] is previous)
                    if owned else "linear" not in vars(model))
                need(item["observer_restored"], "final_linear_binding")
                if edit is not None:
                    roles = edit.report()
                    item.update(assignments=edit.assignments, candidate_identity=edit.candidate_identity)
                    output.json(str(seed) + "/MODEL_ROLES.json", roles)
            except BaseException as error:
                item["failure"] = failure(error)
                if first is None:
                    first = item["failure"]
        try:
            input_after = inputs_snapshot(bindings)
            need(input_before is not None and input_before == input_after, "all_input_bytes_unchanged")
            array_after = {k: array_identity(v) for k, v in source_arrays.items()}
            need(array_before == array_after, "all_decoded_input_arrays_unchanged")
            if complete:
                need(len(cleanup) == 3 and all(v["restored"] and v["observer_restored"]
                     and v.get("assignments") == 2069 for v in cleanup.values()), "full_role_restore_count")
        except BaseException as error:
            if first is None:
                first = failure(error)
            else:
                state["final_identity_failure"] = failure(error)
        if first is not None:
            try:
                partial = retain_partial(state, output, source_arrays.get("ids"))
            except BaseException as error:
                partial = dict(failure=failure(error), complete=False)
        output.close()
    passed = complete and first is None and not output.errors
    return dict(schema="hepta.image-bias.experiment.v1", passed=passed, failure=first,
        actual_work=work.report(), planned_scope="3 fixed 64-bias proposals; original 512 training inputs; all endpoints",
        phase_windows=windows, npz_reads=reads, input_before=input_before, input_after=input_after,
        array_before=array_before, array_after=array_after, model_cleanup=cleanup,
        last_attempt=None if passed else state.get("last_record"),
        final_identity_failure=state.get("final_identity_failure"), partial_preservation=partial,
        partial_fit_work={str(k): dict(v.work) for k, v in state["accumulators"].items()},
        proposals_completed=len(state["proposals"]), summaries=summaries,
        all_witnesses_compared=sum("full_endpoint_comparison" in r for r in witnesses),
        interval_primitive_work={k: v - interval_before.get(k, 0) for k, v in COUNTS.items()},
        io_before_final_result=output.report(), elapsed_before_result_ns=time.perf_counter_ns() - wall,
        cpu_before_result_ns=time.process_time_ns() - cpu, elapsed_includes_registered_work_and_evidence_io=True,
        optimizer_steps=0, explicit_sampler_draws=0, scientific_pass_is_not_proposal_acceptance=True,
        production_adopted=False, real_holdout_qualified=False,
        scope="Shared generator-bias training and complete actual recomputation; no old V3 lower bound or oracle live actor.")
