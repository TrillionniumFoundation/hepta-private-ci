"""One isolated candidate reuses the original complete operators and their finally restoration."""
import time
import torch
from backtrack_math import need
from e96_staged_decision import assess
from robust_decision import combine
from ray_fresh_support import FreshBaseline, input_identity, SELECTED
from e96_bias_edit import E96BiasEdit
from ray_endpoint_pass import evaluate_seed, failure
from pinned_inputs import model_identity
from prototype import retain_partial
from root_work import ObservedOutput
from weight_witness import ROUTES, attempt as witness_attempt


class TrialOutput:
    def __init__(self, output, seed, k):
        self.output, self.seed = output, seed
        self.prefix = str(seed) + "/k" + str(k) + "/"

    def __getattr__(self, name):
        return getattr(self.output, name)

    def mapped(self, name):
        label = str(self.seed) + "/"
        tail = name[len(label):] if name.startswith(label) else name
        need(tail and "/" not in tail and tail not in (".", ".."), "one_trial_file_name")
        return self.prefix + tail

    @property
    def records(self):
        result = {}
        for name, count in self.output.records.items():
            if name.startswith(self.prefix):
                tail = name[len(self.prefix):]
                key = str(self.seed) + "/" + tail if tail.startswith("TRACE_") else tail
                result[key] = count
        return result

    def json(self, name, value):
        return self.output.json(self.mapped(name), value)

    def arrays(self, name, value):
        return self.output.arrays(self.mapped(name), value)

    def append(self, name, value):
        return self.output.append(self.mapped(name), value)

    def close_stream(self, name):
        return self.output.close_stream(self.mapped(name))

    def close(self):
        for name in list(self.output.streams):
            if name.startswith(self.prefix):
                self.output.close_stream(name)


def run_ray_pair(proposed, model, original, public, targets, labels, ids, raw_output, work, checkpoint, edits, binding):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    seed, k = proposed["seed"], proposed["k"]
    baseline_cache = FreshBaseline(seed, k, ids)
    view = TrialOutput(raw_output, seed, k)
    output = ObservedOutput(view, work)
    state, witnesses, edit, primary = {}, [], None, None
    observer_binding = ("linear" in vars(model), vars(model).get("linear"))
    report = dict(seed=seed, k=k, complete=False, restored=False, observer_restored=False,
                  gradients_clean=False, evidence_closed=False, failure=None, cleanup_errors=[],
                  prefix=view.prefix, summary=None, decision=None, partial_preservation=None,
                  baseline_reuse_kind=baseline_cache.active["kind"],
                  baseline_origin_k=baseline_cache.active["origin_k"],
                  coefficient_profile=binding["coefficient_profile"], robust_decision=None)
    try:
        checkpoint()
        need((seed, k) in SELECTED and binding["seed"] == seed
             and binding["selected_k"] == k and binding["baseline_model_identity"] == original
             and binding["input_identity"] == input_identity(public, targets, labels, ids),
             "same_training_rows_and_frozen_k0_model")
        output.json("RESERVATION.json", work.reserve(seed, k, False))
        need(proposed["qualified"] is True and model_identity(model) == original,
             "qualified_candidate_starts_from_original_baseline")
        need(proposed["schema"] == "hepta.e96.robust-vertex.word-slot.v1"
             and len(proposed["actual_steps"]) == 96, "explicit_E96_verified_slot")
        edit = E96BiasEdit(model, original, proposed)
        edits[seed] = edit
        need(edit.expected_candidate == binding["candidate_model_identity"], "full_fixed_21_role_candidate")
        output.json("PROPOSAL.json", proposed)
        for role in ("baseline", "candidate"):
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
        expected = [(role, route) for role in ("baseline", "candidate") for route in ROUTES]
        need([(r["spec"]["weight_role"], r["spec"]["route"]) for r in witnesses] == expected
             and all(r["complete"] and r["spec"]["seed"] == seed
                     and r["spec"]["identifier"] == int(ids[0]) for r in witnesses),
             "ten_complete_trial_witnesses")
        output.arrays("CANDIDATE_BIAS.npz", edit.candidate_arrays())
        output.close_stream("WITNESSES_TRACE.jsonl.gz")
        need(output.records["WITNESSES_TRACE.jsonl.gz"] == 10 and not output.errors,
             "trial_witness_evidence_closed")
        summary = evaluate_seed(seed, model, edit, public, targets, labels, ids,
                                witnesses, output, work, checkpoint, state, baseline_cache)
        need(all(r.get("full_endpoint_comparison", {}).get("terminal_equal") is True
                 and r["full_endpoint_comparison"]["actor_fields_equal"] is True for r in witnesses),
             "ten_actual_trial_endpoint_matches")
        output.json("WITNESSES_COMPLETE.json", witnesses)
        report["summary"] = summary
        need(baseline_cache.attempts == baseline_cache.returned == 512
             and baseline_cache.volumes == 16 and baseline_cache.open_start is None,
             "complete_new_training_baseline_no_cache")
        report["decision_reference_observation"] = {}
        report["decision"] = assess(summary, proposed, report["decision_reference_observation"])
        report["robust_decision"] = combine(report["decision"], summary["robust_fixed_epsilon"])
        report["reference_Armijo_status"] = report["decision"]["check_evaluation"]["actual_reference_Armijo_quarter"]
        output.json("DECISION.json", report["decision"])
        output.json("ROBUST_DECISION.json", report["robust_decision"])
        work.finish(summary)
        checkpoint()
    except BaseException as error:
        primary, report["failure"] = error, failure(error)
    finally:
        if edit is not None:
            try:
                with torch.inference_mode():
                    edit("baseline")
                need(model_identity(model) == original, "trial_full_baseline_restoration")
                report["restored"] = True
                need(binding["input_identity"] == input_identity(public, targets, labels, ids),
                     "training_inputs_unchanged_after_pair")
                report["input_identity_after"] = dict(binding["input_identity"])
                need(not any(p.requires_grad or p.grad is not None for p in model.parameters()),
                     "trial_gradients_remain_clean")
                report["gradients_clean"] = True
                owned, prior = observer_binding
                report["observer_restored"] = (("linear" in vars(model) and vars(model)["linear"] is prior)
                                               if owned else "linear" not in vars(model))
                need(report["observer_restored"], "trial_observer_binding_restored")
            except BaseException as error:
                report["cleanup_errors"].append(failure(error))
                if primary is None:
                    primary, report["failure"] = error, failure(error)
            try:
                roles = edit.report()
                roles["analytic_proposals_scope"] = "one retained candidate definition; not new computation"
                roles["new_analytic_proposals"] = 0
                output.json("MODEL_ROLES.json", roles)
                if primary is None:
                    expected_copies = 1045 if report["baseline_reuse_kind"] == "hit" else 2069
                    need(roles["assignments"] == expected_copies
                         and len(roles["assignment_events"]) == expected_copies
                         and roles["role_calls_attempted"] == expected_copies
                         and roles["parameter_copy_attempts"] == roles["parameter_copy_returns"] == 2 * expected_copies
                         and roles["poisoned"] is False and roles["phase"] == "baseline"
                         and all(len(e["copies"]) == 2 and e["validated"] is True
                                 and all(c["returned"] is c["validated"] is True for c in e["copies"])
                                 for e in roles["assignment_events"]),
                         "exact_complete_trial_two_parameter_copies")
            except BaseException as error:
                report["cleanup_errors"].append(failure(error))
                if primary is None:
                    primary, report["failure"] = error, failure(error)
        if primary is not None:
            try:
                report["partial_preservation"] = retain_partial(state, output, ids)
            except BaseException as error:
                report["cleanup_errors"].append(failure(error))
        try:
            view.close()
            need(not raw_output.errors, "all_trial_evidence_closed_without_IO_error")
            report["evidence_closed"] = True
        except BaseException as error:
            report["cleanup_errors"].append(failure(error))
            if primary is None:
                primary, report["failure"] = error, failure(error)
    report["fresh_baseline"] = baseline_cache.report()
    report["new_AD_calls"] = 0
    report["new_direction_or_parameter_search"] = False
    report.update(complete=primary is None and report["restored"] and report["gradients_clean"]
                  and report["observer_restored"] and report["evidence_closed"],
                  wall_before_trial_result_ns=time.perf_counter_ns() - wall,
                  cpu_before_trial_result_ns=time.process_time_ns() - cpu,
                  witnesses_compared=sum("full_endpoint_comparison" in w for w in witnesses))
    try:
        output.json("TRIAL_RESULT.json", report)
    except BaseException as error:
        if primary is None:
            primary, report["failure"], report["complete"] = error, failure(error), False
    return report, primary
