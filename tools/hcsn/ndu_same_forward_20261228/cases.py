"""Predeclared validation cases; no case runs at import."""
from dataclasses import replace
import math

import torch

from .fixtures import changed_sample, contract, ids, inputs
from .fixtures import independent_two_group_oracle, negative_brier_logit_derivative
from .evidence import canonical, observe_case_model_work
from .tree import PublicEvent, build_plan, quarter_brier_terminal, value_tree


def metadata_observation(recorder):
    # Fault stubs operate only on report metadata, never on a model or RNG.
    primary = RuntimeError("declared_case_body")
    cleanup = OSError("declared_case_summary")

    def fail_summary():
        raise cleanup

    result = {"model_work": {"retained": "prefix"}, "cleanup_errors": []}
    row = {"label": "metadata_dual_error", "complete": False, "first_error": None}
    observed = None
    try:
        try:
            raise primary
        except BaseException as error:
            row["first_error"] = {"type": type(error).__name__,
                                  "message": str(error)}
            raise
        finally:
            observe_case_model_work(result, row, fail_summary)
    except BaseException as error:
        observed = error
    recorder.check("case_summary_preserves_primary",
                   observed is primary
                   and row["first_error"]["message"] == "declared_case_body"
                   and not row["complete"])
    recorder.check("case_summary_secondary_recorded",
                   result["model_work"] == {"retained": "prefix"}
                   and len(result["cleanup_errors"]) == 1
                   and result["cleanup_errors"][0]["message"] == "declared_case_summary")

    result = {"model_work": None, "cleanup_errors": []}
    row = {"label": "metadata_cleanup_only", "complete": True, "first_error": None}
    observed = None
    try:
        observe_case_model_work(result, row, fail_summary)
    except BaseException as error:
        observed = error
    recorder.check("case_summary_failure_without_primary",
                   observed is cleanup and not row["complete"]
                   and row["first_error"] == result["cleanup_errors"][0])

    result = {"model_work": None, "cleanup_errors": []}
    row = {"label": "metadata_success", "complete": True, "first_error": None}
    payload = {"counts": {"metadata_only": 1}}
    observe_case_model_work(result, row, lambda: payload)
    recorder.check("case_summary_success",
                   result["model_work"] == payload and row["complete"]
                   and row["first_error"] is None and not result["cleanup_errors"])


def arithmetic(recorder, ledger):
    del ledger
    early = contract(rows=2, rate=math.log(2), fee=0)
    late = replace(early, samples=tuple(
        replace(s, events=(PublicEvent(2, "done", "end", 0),))
        for s in early.samples))
    terminal = torch.tensor([-1.0, -3.0], dtype=torch.float64)
    ve, _ = value_tree(build_plan(early), terminal)
    vl, _ = value_tree(build_plan(late), terminal)
    recorder.check("early_hand_value", abs(float(ve) + 176 / 57) < 2e-14)
    recorder.check("late_hand_value", abs(float(vl) + 16 / 5) < 2e-14)
    recorder.check("disclosure_strict", bool(ve > vl))
    zero = replace(late, samples=tuple(
        replace(s, events=(PublicEvent(0, "still", "pending", 0),
                           PublicEvent(2, "done", "end", 1)))
        for s in late.samples))
    vz, _ = value_tree(build_plan(zero), terminal)
    recorder.check("zero_event_retained",
                   len(build_plan(zero).nodes) == len(build_plan(late).nodes) + 1)
    recorder.check("zero_event_identity", float(vz) == float(vl))
    hidden = replace(late, log_growth_rate=0, terminal_total_fee=1 / 4)
    logits = torch.zeros((2, 6), dtype=torch.float64)
    values = quarter_brier_terminal(logits, torch.tensor([0, 5]), 1 / 4)
    vh, _ = value_tree(build_plan(hidden), values)
    recorder.check("fee_once_hand_value", abs(float(vh) + 11 / 24) < 2e-15)
    plan = build_plan(hidden)
    recorder.check("private_targets_share_leaf",
                   len(plan.nodes) == 2 and plan.nodes[1].members == (0, 1))
    relabel = changed_sample(hidden, 0, target=5, group_id="other-private-group")
    recorder.check("private_metadata_not_public_key",
                   build_plan(relabel).nodes == plan.nodes
                   and build_plan(relabel).contract_digest != plan.contract_digest)
    metadata_observation(recorder)


def global_gradient(recorder, ledger):
    model, oracle = ledger.model(), ledger.model()
    oracle.load_state_dict(model.state_dict())
    spec, x = contract(), inputs()
    attempt = ledger.attempt(model, spec)
    oracle_x = x.clone()
    attempt.capture(x, ids(spec))
    captured_input = attempt.report()["input"]
    report_before = canonical(attempt.report())
    detached_report = attempt.report()
    detached_report["input"]["tensor"]["sha256"] = "report-only-input"
    detached_report["model_binding"]["parameters"][0]["sha256"] = "report-only-parameter"
    detached_report["model_binding"]["profile"]["config"]["heads"]["report-only"] = 1
    recorder.check("report_has_no_private_nested_alias",
                   canonical(attempt.report()) == report_before)
    x.add_(1 / 2)  # Mutation of the caller tensor cannot replace the owned input.
    value = attempt.value()
    recorder.check("owned_input_not_caller_alias", attempt.report()["input"] == captured_input)
    result = attempt.backward()
    expected, weights, seed, gradients = independent_two_group_oracle(
        oracle, oracle_x, spec, ledger)
    actual = attempt.observations()
    recorder.check("global_value_oracle", abs(value - expected) < 3e-12)
    recorder.close("all_leaf_cotangents", actual["terminal_gradient"], weights)
    recorder.close("same_forward_logit_seed", actual["logits_gradient"], seed)
    saved = attempt.parameter_gradients()
    recorder.check("all_parameter_names", tuple(saved) == tuple(gradients))
    for name in gradients:
        recorder.close("parameter:" + name, saved[name], gradients[name])
    recorder.check("body_backward_nonzero",
                   any(bool(g.abs().max() > 0) for n, g in saved.items()
                       if n.startswith("body.")))
    progress = result["progress"]
    recorder.check("one_forward_one_backward",
                   progress["forward_attempts"] == 1
                   and progress["backward_attempts"] == 1
                   and progress["hook_removed"]
                   and progress["stage"] == "CONSUMED")
    recorder.reject("recapture", lambda: attempt.capture(x, ids(spec)),
                    "attempt_state_reject")
    recorder.reject("revalue", attempt.value, "attempt_state_reject")
    recorder.reject("rebackward", attempt.backward, "attempt_state_reject")
    retained = attempt.report()["progress"]
    recorder.check("consumption_not_reset",
                   retained["stage"] == "CONSUMED"
                   and retained["first_error"] is None
                   and retained["backward_attempts"] == 1)


def flat_gradient(recorder, ledger):
    model, spec = ledger.model(), contract(early=False)
    attempt = ledger.attempt(model, spec)
    attempt.capture(inputs(), ids(spec))
    attempt.value()
    attempt.backward()
    actual = attempt.observations()
    mean = actual["terminal"].mean()
    growth = math.exp(spec.log_growth_rate)
    scale = 16 * growth / (4 - (growth - 1) * mean).square()
    targets = torch.tensor([s.target for s in spec.samples])
    seed = scale * negative_brier_logit_derivative(
        actual["logits"], targets) / len(spec.samples)
    recorder.check("flat_common_scale_positive", float(scale) > 0)
    recorder.close("flat_common_scale_seed", actual["logits_gradient"], seed)
    recorder.check("one_public_leaf_four_hidden_rows",
                   attempt.report()["progress"]["prepared_nodes"][0]["members"]
                   == [0, 1, 2, 3])


def parameter_change(recorder, ledger):
    model, spec = ledger.model(), contract()
    attempt = ledger.attempt(model, spec)
    attempt.capture(inputs(), ids(spec))
    value = attempt.value()
    with torch.no_grad():
        model.head.bias.add_(1 / 32)
    recorder.reject("changed_parameter", attempt.backward, "parameter_or_profile_changed")
    before = attempt.report()["progress"]
    recorder.check("changed_parameter_preserves_value",
                   attempt.observations()["logits"] is not None
                   and attempt.report()["value_hex"] == value.hex()
                   and before["backward_attempts"] == 0)
    recorder.reject("changed_parameter_no_reentry", attempt.backward, "attempt_state_reject")
    recorder.check("first_failure_preserved",
                   attempt.report()["progress"]["first_error"] == before["first_error"])


def preexisting_grad(recorder, ledger):
    model, spec = ledger.model(), contract()
    parameter = model.body.input_projection.weight
    previous = torch.zeros_like(parameter)
    parameter.grad = previous
    attempt = ledger.attempt(model, spec)
    recorder.reject("unknown_existing_grad", lambda: attempt.capture(inputs(), ids(spec)),
                    "preexisting_gradient")
    recorder.check("unknown_grad_not_cleared",
                   parameter.grad is previous
                   and attempt.report()["progress"]["forward_attempts"] == 0)


def row_order(recorder, ledger):
    model, spec = ledger.model(), contract()
    attempt = ledger.attempt(model, spec)
    recorder.reject("reordered_row_bank",
                    lambda: attempt.capture(inputs(), tuple(reversed(ids(spec)))),
                    "row_order_or_resampling")
    recorder.check("reordered_rows_no_forward",
                   attempt.report()["progress"]["forward_attempts"] == 0)


def partial_valuation(recorder, ledger):
    model, spec = ledger.model(), contract()
    attempt = ledger.attempt(model, spec)
    attempt.capture(inputs(), ids(spec))
    original = attempt._valued_node

    def fail_after_node(*args):
        original(*args)
        raise RuntimeError("declared_valuation_probe")

    # Test-only private seam. The model forward and tree arithmetic are unchanged.
    attempt._valued_node = fail_after_node
    recorder.reject("valuation_failure_prefix", attempt.value, "declared_valuation_probe")
    progress = attempt.report()["progress"]
    values = attempt.observations()
    recorder.check("valuation_prefix_retained",
                   len(progress["node_observations"]) == 1
                   and len(attempt.partial_node_values()) == 1
                   and progress["node_attempts"] == 1
                   and values["logits"] is not None
                   and values["terminal"] is not None
                   and values["root"] is None
                   and progress["hook_removed"])
    recorder.reject("valuation_failure_no_backward", attempt.backward, "attempt_state_reject")
    recorder.check("valuation_failure_zero_backward",
                   attempt.report()["progress"]["backward_attempts"] == 0)


def partial_backward(recorder, ledger):
    model, spec = ledger.model(), contract()
    attempt = ledger.attempt(model, spec)
    attempt.capture(inputs(), ids(spec))
    attempt.value()
    original = attempt._backward_graph
    parameter = model.body.input_projection.weight

    def fail_in_backward(_gradient):
        raise RuntimeError("declared_backward_probe")

    def inject_after_binding():
        # Only this test injects after the original pre-backward binding check.
        # No production callback, parameter-hook exception or public hook is added.
        handle = parameter.register_hook(fail_in_backward)
        try:
            original()
        finally:
            handle.remove()

    attempt._backward_graph = inject_after_binding
    recorder.reject("backward_failure_prefix", attempt.backward, "declared_backward_probe")
    progress = attempt.report()["progress"]
    actual, saved = attempt.observations(), attempt.parameter_gradients()
    live = {n: p.grad for n, p in model.named_parameters() if p.grad is not None}
    recorder.check("actual_parameter_prefix_keys", tuple(saved) == tuple(live))
    for name, gradient in live.items():
        recorder.close("partial_gradient:" + name, saved[name], gradient)
    # Autograd scheduling need not commit every parameter gradient before failure.
    recorder.check("backward_live_prefix_retained",
                   actual["root"] is not None
                   and actual["logits_gradient"] is not None
                   and actual["terminal_gradient"] is not None
                   and parameter.grad is None
                   and not parameter._backward_hooks
                   and progress["backward_attempts"] == 1
                   and progress["backward_completed"] == 0
                   and progress["first_error"]["message"] == "declared_backward_probe")
    recorder.reject("backward_failure_no_reentry", attempt.backward, "attempt_state_reject")
    recorder.check("failed_backward_not_replayed",
                   attempt.report()["progress"]["backward_attempts"] == 1)


def rejection_matrix(recorder, ledger):
    del ledger
    spec = contract()
    sample = spec.samples[0]
    first, last = sample.events

    def changed_event(**changes):
        return changed_sample(spec, 0, events=(replace(first, **changes), last))

    bad = (
        ("hidden_event", changed_event(visibility="private"), "public_event_structure"),
        ("target_key_kind", changed_event(kind="target"), "public_event_structure"),
        ("wrong_ordinal", changed_event(ordinal=1), "public_event_structure"),
        ("different_next_instant", changed_event(tick=2), "noncommon_next_instant"),
        ("duplicate_sample", changed_sample(spec, 1, sample_id=sample.sample_id),
         "sample_binding"),
        ("mixed_split", changed_sample(spec, 0, split="validation"), "sample_binding"),
        ("parameter_law", replace(spec, law_depends_on_parameters=True),
         "unsupported_parameter_dependency"),
        ("parameter_fee", replace(spec, fee_depends_on_parameters=True),
         "unsupported_parameter_dependency"),
        ("parameter_clock", replace(spec, clock_depends_on_parameters=True),
         "unsupported_parameter_dependency"),
        ("direct_parameter_term", replace(spec, direct_parameter_term=1),
         "unsupported_parameter_dependency"),
        ("nonfixed_policy", replace(spec, fixed_policy=False),
         "unsupported_parameter_dependency"),
        ("fee_outside_domain", replace(spec, terminal_total_fee=4), "contract_bounds"),
        ("incomplete_trace", changed_sample(
            spec, 0, events=(first, replace(last, kind="still"))),
         "complete_trace_required"),
    )
    for label, candidate, expected in bad:
        recorder.reject(label, lambda c=candidate: build_plan(c), expected)
    recorder.reject("net_terminal_outside_domain",
                    lambda: value_tree(build_plan(spec),
                                       torch.full((4,), -4.25, dtype=torch.float64)),
                    "terminal_domain")


def rng_change(recorder, ledger):
    # Last case: no later fixture construction hides the unchanged failed RNG state.
    model, spec = ledger.model(), contract()
    attempt = ledger.attempt(model, spec)
    attempt.capture(inputs(), ids(spec))
    ledger.increment("external_rng_draws")
    torch.rand(1)
    after_external = torch.get_rng_state().clone()
    recorder.reject("external_rng_change", attempt.value, "rng_state_changed")
    recorder.check("failed_attempt_does_not_reset_rng",
                   bool(torch.equal(after_external, torch.get_rng_state()))
                   and attempt.observations()["logits"] is not None
                   and attempt.report()["progress"]["backward_attempts"] == 0)


CASES = (
    ("arithmetic_and_public_membership", arithmetic),
    ("shared_body_global_gradient", global_gradient),
    ("flat_profile_common_scale", flat_gradient),
    ("parameter_mutation_refusal", parameter_change),
    ("preexisting_gradient_refusal", preexisting_grad),
    ("row_order_refusal", row_order),
    ("valuation_failure_prefix", partial_valuation),
    ("backward_failure_prefix", partial_backward),
    ("structural_refusal_matrix", rejection_matrix),
    ("rng_mutation_refusal", rng_change),
)
