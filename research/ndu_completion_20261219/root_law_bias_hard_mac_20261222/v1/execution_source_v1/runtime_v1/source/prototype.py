"""Executable thin integration with real STEP600 inputs and the existing complete q+ endpoint operator."""
from contextlib import contextmanager
import hashlib
import time
import numpy as np
import torch
from bias_edit import BiasEdit
from fit_reference import fit_reference
from forward_ledger import need
from interval_math import COUNTS
from pinned_inputs import arrays, model_identity, public_rows
from weight_inputs import SEEDS, inputs_snapshot, admitted_model
from weight_witness import ROUTES, attempt as witness_attempt, check_set
from endpoint_pass import evaluate_seed, failure, stacked
from root_work import Work, ObservedOutput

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


def identity(value):
    data = value.detach().numpy() if isinstance(value, torch.Tensor) else value
    return dict(shape=list(data.shape), dtype=data.dtype.str,
                sha256=hashlib.sha256(np.ascontiguousarray(data).tobytes()).hexdigest())


def teachers(pin, reads):
    data = arrays(pin, reads, "root_reference_training_targets_labels", ("target", "label"),
                  ("x", "id", "target", "label"))
    target, label = data["target"], data["label"]
    need(target.shape == (512, 64) and target.dtype == np.float32 and np.isfinite(target).all()
         and ((0 <= target) & (target <= 1)).all() and label.shape == (512,)
         and label.dtype == np.int64 and ((0 <= label) & (label < 10)).all(), "fixed_training_teachers")
    return target.astype(np.float64), label


def retain_partial(state, output, ids):
    result = dict(files=[], attempted=False, skipped_due_to_prior_io_error=bool(output.errors))
    if output.errors:
        return result
    reference = state.get("active_reference_arrays")
    if reference is not None:
        result["attempted"] = True
        output.arrays("PARTIAL_REFERENCE.npz", reference)
        result["files"].append("PARTIAL_REFERENCE.npz")
    pending = state.get("pending_volume")
    if pending is not None and pending["pairs"] and not pending["save_attempted"]:
        result["attempted"] = True
        output.arrays("PARTIAL_VOLUME.npz", stacked(pending["pairs"], pending["indices"], ids))
        result["files"].append("PARTIAL_VOLUME.npz")
    current = {role + "_" + key: value for role, member in state.get("active_arrays", {}).items()
               for key, value in member.items()}
    if current:
        result["attempted"] = True
        output.arrays("PARTIAL_ENDPOINT.npz", current)
        result["files"].append("PARTIAL_ENDPOINT.npz")
    return result


def execute(bindings, output, checkpoint):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    work, reads, witnesses, windows = Work(), [], [], []
    output = ObservedOutput(output, work)
    state = dict(models={}, originals={}, edits={}, bindings={})
    summaries, references, proposals, source_arrays, before_arrays, cleanup = {}, {}, {}, {}, {}, {}
    first, before, after, after_arrays, partial, complete = None, None, None, None, None, False
    interval_before = dict(COUNTS)
    try:
        with phase(windows, "fixed_original_training_admission"):
            checkpoint()
            before = inputs_snapshot(bindings)
            public, ids = public_rows(bindings["data"], reads)
            targets, labels = teachers(bindings["data"], reads)
            source_arrays.update(public=public, ids=ids, targets=targets, labels=labels)
            before_arrays = {k: identity(v) for k, v in source_arrays.items()}
            output.json("INPUT_ORDER.json", dict(ids=ids.tolist(), indices=list(range(512)),
                training_data=bindings["data"], unexposed_holdout=False,
                teachers_role="offline root objective and later scoring; never supplied to live features"))
        with phase(windows, "three_root_reverse_reference_proposals"):
            for seed in SEEDS:
                checkpoint()
                model, original, metadata = admitted_model(bindings, seed, reads)
                state["models"][seed], state["originals"][seed] = model, original
                state["bindings"][seed] = ("linear" in vars(model), vars(model).get("linear"))
                candidate, proposal = fit_reference(seed, model, original, public, targets, labels,
                                                     ids, output, checkpoint, state)
                references[str(seed)], proposals[str(seed)] = state["reference_summary"], proposal
                state["edits"][seed] = BiasEdit(model, original, candidate)
                need(metadata["step"] == 600, "original_shared_checkpoint")
            need(len(reads) == 11 and all(r["opened"] and r["returned"] for r in reads)
                 and len({r["path"] for r in reads}) == 10, "eleven_reads_ten_pinned_inputs")
        with phase(windows, "thirty_selected_path_operator_witnesses"):
            for seed in SEEDS:
                model, edit = state["models"][seed], state["edits"][seed]
                for role in ROLES:
                    for route in ROUTES:
                        record, error = dict(complete=False), None
                        spec = dict(seed=seed, weight_role=role, route=route,
                                    input_index=0, identifier=int(ids[0]))
                        witnesses.append(record)
                        state["last_record"] = record
                        try:
                            witness_attempt(model, public[:1], spec, edit, checkpoint, record)
                        except BaseException as caught:
                            error = caught
                        finally:
                            try:
                                output.append("WITNESSES_TRACE.jsonl.gz", record)
                            except BaseException as caught:
                                record["trace_or_work_failure"] = failure(caught)
                                if error is None:
                                    error = caught
                        if error is not None:
                            raise error
                output.arrays(str(seed) + "/CANDIDATE_BIAS.npz",
                              dict(image_refiner_2_bias=edit.candidate_array()))
            check_set(witnesses)
            need(all(w["spec"]["identifier"] == int(ids[0]) for w in witnesses), "witness_ID")
            output.close_stream("WITNESSES_TRACE.jsonl.gz")
            need(not output.errors, "witness_evidence_closed")
        with phase(windows, "all_actual_integer_qplus_endpoint_pairs"):
            for seed in SEEDS:
                summaries[str(seed)] = evaluate_seed(seed, state["models"][seed], state["edits"][seed],
                    public, targets, labels, ids, witnesses, output, work, checkpoint, state)
        check_set(witnesses)
        need(all(w.get("full_endpoint_comparison", {}).get("terminal_equal") is True
                 and w["full_endpoint_comparison"]["actor_fields_equal"] is True for w in witnesses),
             "thirty_actual_path_endpoint_matches")
        output.json("WITNESSES_COMPLETE.json", witnesses)
        need(set(summaries) == set(references) == set(proposals) == {str(s) for s in SEEDS}, "all_three_proposals")
        work.check()
        checkpoint()
        complete = True
    except BaseException as error:
        first = failure(error)
    finally:
        for seed, model in state["models"].items():
            item = dict(restored=False, observer_restored=False, gradients_clean=False)
            cleanup[str(seed)] = item
            try:
                edit = state["edits"].get(seed)
                if edit is not None:
                    with torch.inference_mode():
                        edit("baseline")
                need(model_identity(model) == state["originals"][seed], "final_original_model_bytes")
                item["restored"] = True
                need(not any(p.requires_grad or p.grad is not None for p in model.parameters()),
                     "final_reference_grad_state")
                item["gradients_clean"] = True
                owned, prior = state["bindings"][seed]
                item["observer_restored"] = (("linear" in vars(model) and vars(model)["linear"] is prior)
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
            after = inputs_snapshot(bindings)
            need(before is not None and after == before, "input_files_unchanged")
            after_arrays = {k: identity(v) for k, v in source_arrays.items()}
            need(after_arrays == before_arrays, "all_loaded_inputs_unchanged")
            if complete:
                need(len(cleanup) == 3 and all(r["restored"] and r["observer_restored"]
                     and r["gradients_clean"] and r.get("assignments") == 2069 for r in cleanup.values()),
                     "complete_shared_role_restoration")
        except BaseException as error:
            if first is None:
                first = failure(error)
            else:
                state["final_identity_failure"] = failure(error)
        if first is not None:
            try:
                partial = retain_partial(state, output, source_arrays.get("ids"))
            except BaseException as error:
                partial = dict(failure=failure(error))
        output.close()
    passed = complete and first is None and not output.errors
    return dict(schema="hepta.root-law-bias.experiment.v1", passed=passed, failure=first,
        actual_work=work.report(), phase_windows=windows, source_npz_reads=reads,
        input_before=before, input_after=after, array_before=before_arrays, array_after=after_arrays,
        reference_summaries=references, proposals=proposals, endpoint_summaries=summaries, model_cleanup=cleanup,
        last_attempt=None if passed else state.get("last_record"), partial_preservation=partial,
        final_identity_failure=state.get("final_identity_failure"),
        failed_reference_summary=None if passed else state.get("reference_summary"),
        interval_work={k: v - interval_before.get(k, 0) for k, v in COUNTS.items()},
        all_witnesses_compared=sum("full_endpoint_comparison" in w for w in witnesses),
        io_before_final_result=output.report(), elapsed_before_result_ns=time.perf_counter_ns() - wall,
        cpu_before_result_ns=time.process_time_ns() - cpu, reverse_macs=None,
        optimizer_steps=0, explicit_sampler_draws=0, integer_program_gradient_claimed=False,
        scientific_pass_is_not_proposal_acceptance=True, real_holdout_qualified=False, production_adopted=False)
