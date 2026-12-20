"""Prepared fixed-677d promise monitor with an explicit public boundary.
Counts/emissions never consult promises. No entropy, model or R inversion runs here.
"""
from dataclasses import dataclass
from fractions import Fraction as F
import episode_policy_adapter as A
from promise_event_compiler import (
    PROFILE, Catalog, state_key, need, pair, rat, public_promise_envelope)

PROBABILITY_MODES = ("declared_exact", "unknown_preaction_error_rate")
PUBLIC_FIELDS = (
    "profile", "promise_process_id", "promise_family_id", "domain",
    "policy_root_key_hex", "phase", "remaining_refines", "pending_action",
    "public_event_schema", "public_event_sha256", "evaluator_information",
    "column_revealed_to_evaluator", "revealed_column_id", "probability_mode",
    "probability_A", "probability_A_interval", "initial_quality_commitment",
    "promise_value", "promise_intervals", "promise_measure", "promise_status",
    "evaluator_posterior", "evaluator_posterior_intervals",
    "recursive_value_intervals", "source_conditional_law_is_interface_assumption",
    "source_cost_and_physical_duration", "terminal_truth_observed",
    "new_recursive_operator_calls_during_episode", "permissions")
PRIVATE_FIELDS_NEVER_PUBLIC = (
    "private_column_id", "private_column_promise", "preaction_source_outcome",
    "preaction_source_call_cap", "source_result", "source_word", "source_error",
    "native", "inner", "private_key_for_promise", "execution_mode")


@dataclass(frozen=True)
class PromiseState:
    owner: str
    inner: object
    family_key: tuple
    public_key_for_evaluation: tuple
    private_key_for_promise: tuple
    column_revealed: bool

    def __getattr__(self, name):
        # Trusted T uses this private state; the evaluator receives only public_view.
        return getattr(self.inner, name)


class EpisodePolicyAdapter:
    def __init__(self, plan_raw, domain, catalog, execution_mode,
                 probability_mode, all_A_catalog=None):
        need(type(catalog) is Catalog and execution_mode in (
            "complete_column_enumeration", "single_episode_assumed_exact_source_law"),
            "explicit_catalog_and_execution_semantics")
        need(probability_mode in PROBABILITY_MODES, "explicit_probability_knowledge")
        self.base = A.EpisodePolicyAdapter(plan_raw, domain)
        self.domain, self.plan, self.controller = domain, self.base.plan, self.base.controller
        self.catalog, self.execution_mode = catalog, execution_mode
        self.probability_mode, self.all_A_catalog = probability_mode, all_A_catalog
        self.owner = PROFILE + ":" + catalog.identity + ":" + domain + ":" + probability_mode
        roots = {root for d, root in catalog.families if d == domain}
        need(roots == set(self.controller.roots), "same_observed_root_catalog")
        if probability_mode == "unknown_preaction_error_rate":
            need(type(all_A_catalog) is Catalog
                 and all_A_catalog.visibility == catalog.visibility
                 and set(all_A_catalog.families) == set(catalog.families),
                 "two_endpoints_of_one_probability_family")
            for root in roots:
                low, high = catalog.families[domain, root], all_A_catalog.families[domain, root]
                p64 = rat(self.controller.roots[root]["success_probability_A"])
                need(low.probability_A == p64 and high.probability_A == 1
                     and low.columns == high.columns
                     and low.saved_column_bindings == high.saved_column_bindings
                     and low.root_frame == high.root_frame
                     and low.original_kappa == high.original_kappa,
                     "unknown_rate_uses_exact_p64_and_all_A_endpoints")
        else:
            need(all_A_catalog is None, "exact_profile_has_no_implicit_error_envelope")

    def _checked(self, state):
        need(type(state) is PromiseState and state.owner == self.owner, "promise_state_owner")
        native = self.base.native(state.inner)
        family = self.catalog.families[state.family_key]
        need(state.family_key[0] == self.domain and family.root == native["root"]
             and family.visibility == self.catalog.visibility, "persistent_promise_family")
        phase = state.inner.phase
        kind = (("BEGIN" if state.inner.remaining == 2 else "OBSERVE") if phase == "READY"
                else "ACTION" if phase in ("WAIT_OBSERVE", "WAIT_TERMINAL") else "TERMINAL")
        need(phase in ("READY", "WAIT_OBSERVE", "WAIT_TERMINAL", "DONE"), "known_monitor_phase")
        reveal = family.visibility == "J_visible_at_first_continuation" and state.inner.remaining < 2
        action = state.inner.pending_action if kind == "ACTION" else None
        need(state.column_revealed == reveal
             and state.public_key_for_evaluation == state_key(
                 kind, state.inner.event_frame, action, native["column_id"] if reveal else None)
             and state.private_key_for_promise == state_key(
                 kind, state.inner.event_frame, action, native["column_id"]),
             "promise_lookup_is_the_actual_observed_state")
        need(state.public_key_for_evaluation in family.public
             and state.private_key_for_promise in family.private, "reachable_fixed_law_state")
        return family

    def _bind(self, inner, kind, previous=None):
        native = self.base.native(inner)
        if previous is None:
            lookup = (self.domain, inner.event_frame)
            need(lookup in self.catalog.root_frames, "actual_full_root_matches_catalog")
            family_key = self.catalog.root_frames[lookup]
            revealed = False
        else:
            old = self._checked(previous)
            family_key = previous.family_key
            need(native["root"] == old.root and
                 native["column_id"] == self.base.native(previous.inner)["column_id"],
                 "unchanged_observed_root_and_private_column")
            revealed = previous.column_revealed or (
                kind == "OBSERVE" and self.catalog.visibility == "J_visible_at_first_continuation")
        family = self.catalog.families[family_key]
        action = inner.pending_action if kind == "ACTION" else None
        public = state_key(kind, inner.event_frame, action, native["column_id"] if revealed else None)
        private = state_key(kind, inner.event_frame, action, native["column_id"])
        need(public in family.public and private in family.private, "actual_event_in_complete_law")
        if previous is not None:
            old_public = family.public[previous.public_key_for_evaluation]
            old_private = family.private[previous.private_key_for_promise]
            need(any(key == public and mass > 0 for key, mass in old_public.children)
                 and any(key == private and mass > 0 for key, mass in old_private.children),
                 "positive_physical_public_and_private_transition")
        return PromiseState(self.owner, inner, family_key, public, private, revealed)

    def begin(self, h0, mask, outputs, source_result):
        inner = self.base.begin(h0, mask, outputs, source_result)
        return self._bind(inner, "BEGIN")

    def counts(self, state, h, remaining, mask, complete, legal):
        self._checked(state)
        return self.base.counts(state.inner, h, remaining, mask, complete, legal)

    def act(self, state, h, remaining, mask, complete, legal, ticket):
        self._checked(state)
        action, inner = self.base.act(state.inner, h, remaining, mask, complete, legal, ticket)
        return action, self._bind(inner, "ACTION", state)

    def branch(self, state, h, remaining, mask, complete, legal, action):
        counts = self.counts(state, h, remaining, mask, complete, legal)
        need(type(action) is int and 0 <= action <= 4, "enumerated_action")
        got, pending = self.act(state, h, remaining, mask, complete, legal, sum(counts[:action]))
        need(got == action, "same_enumerated_action")
        return pending

    def observe(self, state, h1, mask, output):
        self._checked(state)
        inner = self.base.observe(state.inner, h1, mask, output)
        return self._bind(inner, "OBSERVE", state)

    def observe_terminal(self, state, current, output=None):
        self._checked(state)
        inner = self.base.observe_terminal(state.inner, current, output)
        return self._bind(inner, "TERMINAL", state)

    def public_view(self, state):
        """The only evaluator-facing view. It is never formed by filtering private metadata."""
        family = self._checked(state)
        row = family.public[state.public_key_for_evaluation]
        if self.probability_mode == "declared_exact":
            point = list(map(pair, row.quality))
            intervals = [[pair(v), pair(v)] for v in row.quality]
            posterior = [[j, pair(w)] for j, w in row.posterior]
            posterior_intervals = [[j, pair(w), pair(w)] for j, w in row.posterior]
            probability = pair(family.probability_A)
            probability_interval = [probability, probability]
            recursive = {name: list(map(pair, bounds)) for name, bounds in row.recursive_values}
            status = "conditional mean for one declared physical law; source law remains an assumption"
        else:
            envelope = public_promise_envelope(self.catalog, self.all_A_catalog, state)
            point, posterior, probability, recursive = None, None, None, None
            intervals = envelope["quality_intervals"]
            posterior_intervals = envelope["posterior_intervals"]
            probability_interval = envelope["one_fixed_input_conditional_probability_interval"]
            status = "parameterized interval for one fixed unknown preaction error rate; no point promise"
        view = {
            "profile": PROFILE, "promise_process_id": self.catalog.identity,
            "promise_family_id": family.identity, "domain": self.domain,
            "policy_root_key_hex": family.root, "phase": state.inner.phase,
            "remaining_refines": state.inner.remaining,
            "pending_action": state.inner.pending_action,
            "public_event_schema": A.FRAME_SCHEMA,
            "public_event_sha256": A.digest(state.inner.event_frame),
            "evaluator_information": family.visibility,
            "column_revealed_to_evaluator": state.column_revealed,
            "revealed_column_id": state.public_key_for_evaluation[-1] if state.column_revealed else None,
            "probability_mode": self.probability_mode,
            "probability_A": probability, "probability_A_interval": probability_interval,
            "initial_quality_commitment": list(map(pair, family.original_kappa)),
            "promise_value": point, "promise_intervals": intervals,
            "promise_measure": "original physical law; never risk-tilted",
            "promise_status": status, "evaluator_posterior": posterior,
            "evaluator_posterior_intervals": posterior_intervals,
            "recursive_value_intervals": recursive,
            "source_conditional_law_is_interface_assumption": True,
            "source_cost_and_physical_duration": None, "terminal_truth_observed": False,
            "new_recursive_operator_calls_during_episode": 0, "permissions": "DENY_ALL"}
        need(tuple(view) == PUBLIC_FIELDS
             and not any(k in view for k in PRIVATE_FIELDS_NEVER_PUBLIC), "public_field_whitelist")
        need(state.column_revealed or view["revealed_column_id"] is None, "no_early_selected_J")
        return view

    def metadata(self, state):
        """Private audit record, never the payload supplied to the public evaluator."""
        family = self._checked(state)
        private = family.private[state.private_key_for_promise]
        view = self.public_view(state)
        old = self.base.metadata(state.inner)
        old.update({
            "profile": PROFILE, "promise_process_id": self.catalog.identity,
            "promise_family_id": family.identity, "promise_value": view["promise_value"],
            "promise_intervals": view["promise_intervals"],
            "private_column_promise": list(map(pair, private.quality)),
            "private_promise_exact_conditional_on_J_and_preserved_future_kernel": True,
            "promise_value_not_yet_installed": False,
            "promise_measure": view["promise_measure"], "promise_status": view["promise_status"],
            "promise_probability_A": view["probability_A"],
            "promise_probability_A_interval": view["probability_A_interval"],
            "evaluator_information": family.visibility,
            "column_revealed_to_evaluator": state.column_revealed,
            "evaluator_posterior": view["evaluator_posterior"],
            "recursive_value_intervals": view["recursive_value_intervals"],
            "public_view": view, "record_visibility": "private_audit_only",
            "execution_mode": self.execution_mode,
            "new_recursive_operator_calls_during_episode": 0,
            "source_conditional_law_is_interface_assumption": True,
            "source_cost_and_physical_duration": None,
            "terminal_truth_observed": False, "permissions": "DENY_ALL"})
        return old

    def audit_terminal_settlement(self, state, quality_pairs, net_q32_raw):
        family = self._checked(state)
        need(state.phase == "DONE" and type(net_q32_raw) is int
             and 0 <= net_q32_raw <= 1 << 32, "irreversible_terminal_only")
        need(type(quality_pairs) is list and len(quality_pairs) == 4, "terminal_quality_shape")
        quality = tuple(rat(v) for v in quality_pairs)
        need(all(0 <= x <= 1 for x in quality), "terminal_quality_domain")
        reward = F(net_q32_raw, 1 << 32)
        support = family.private[state.private_key_for_promise].terminal_support
        need(any(q == quality and r == reward for _, q, r in support),
             "reported_terminal_settlement_in_original_joint_support")
        return {"settlement_matches_saved_support": True,
                "caller_provided_truth_not_independently_certified": True,
                "additional_action_or_recursive_time_step": False}
