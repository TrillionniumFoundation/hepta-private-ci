"""Generic exact finite-DAG action envelopes, independent of Q-family ranks.

The caller authenticates the domain. This module validates its state/action
axis and nesting; it does not infer that arbitrary policies are weight-space
endpoints. The unchanged original prepare_law normalizes raw masses once.
The unchanged original _row consumes those normalized probabilities directly.
"""
from dataclasses import dataclass
from fractions import Fraction
from types import MappingProxyType
from catalog_contracts import need, hash_word, digest_object
from frozen_value_core import prepare_law as original_prepare_law
from frozen_value_core import _row as original_row
from frozen_value_core import TERMINAL

CORE_SHA256 = "b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314"


@dataclass(frozen=True)
class PreparedFixedLaw:
    identity: str
    domain: object
    name: str
    raw_law_digest: str
    core: object


@dataclass(frozen=True)
class ActionEnvelope:
    domain: object
    node_id: str
    members: tuple
    allowed: tuple


@dataclass(frozen=True)
class BoundState:
    law_identity: str
    envelope: ActionEnvelope
    lower: tuple
    upper: tuple
    reverse_parents: tuple
    parent_node_id: object
    changed_states: tuple
    recomputed_states_descending: tuple


class _OneRowAction:
    __slots__ = ("index", "action")

    def __init__(self, index, action):
        self.index, self.action = index, action

    def __getitem__(self, index):
        need(index == self.index, "original _row accesses only its declared state")
        return self.action


def prepare_fixed_law(raw, states, masks, domain, name, budget):
    domain.validate()
    need(name in ("independent", "learned"), "declared fixed law axis")
    need(len(states) == len(masks) == domain.states, "fixed world extent")
    raw_digest = digest_object(raw)
    local_counts = {}
    budget.add("raw_law_prepare_intents")
    core = original_prepare_law(raw, states, masks, local_counts)
    budget.add("raw_law_graphs_validated", local_counts["law_graphs_validated"])
    budget.add("raw_law_edges_validated", local_counts["all_action_edges_validated"])
    need(core["n"] == domain.states, "prepared law extent")
    for i in range(core["n"]):
        budget.check()
        for reward in core["rewards"][i]:
            budget.fraction(reward, "stored reward")
        for row in core["edges"][i]:
            if row is not None:
                for p, child, fee in row:
                    budget.fraction(p, "normalized original mass")
                    budget.fraction(fee, "stored fee")
                    need(p >= 0 and fee >= 0 and i < child < core["n"],
                         "prepared positive-axis DAG")
    identity = digest_object({
        "domain": domain.digest, "world": domain.world_digest,
        "case_id": domain.case_id, "law": name, "raw_law": raw_digest,
        "normalization_source": CORE_SHA256,
    })
    return PreparedFixedLaw(identity, domain, name, raw_digest, MappingProxyType(core))


def validate_envelope(law, envelope, budget):
    need(envelope.domain == law.domain, "same authenticated domain and state axis")
    need(type(envelope.node_id) is str and envelope.node_id != "", "node identity")
    need(type(envelope.members) is tuple and envelope.members,
         "nonempty declared domain members")
    need(type(envelope.allowed) is tuple and len(envelope.allowed) == law.core["n"],
         "complete action-envelope axis")
    for i, actions in enumerate(envelope.allowed):
        budget.add("allowed_state_sets_validated")
        need(type(actions) is tuple and 1 <= len(actions) <= 6 and
             all(type(a) is int and 0 <= a < 6 for a in actions) and
             tuple(sorted(set(actions))) == actions, "unique sorted legal action set")
        for a in actions:
            budget.add("allowed_action_members_validated")
            need(law.core["masks"][i][a], "allowed action is actually legal")


def backup(law, state, action, values, budget, stage):
    need(stage in ("bounds", "baseline", "advantage"), "declared backup stage")
    need(type(state) is int and 0 <= state < law.core["n"], "backup state")
    need(type(action) is int and 0 <= action < 6 and
         law.core["masks"][state][action], "backup legal action")
    need(len(values) == law.core["n"], "complete successor value axis")
    budget.add("row_backups_total")
    budget.add("row_backups_" + stage)
    if action not in TERMINAL:
        row = law.core["edges"][state][action]
        budget.add("row_backup_edge_terms", len(row))
        for p, child, fee in row:
            budget.fraction(values[child], "backup successor")
    value = original_row(law.core, _OneRowAction(state, action), state, values)
    return budget.fraction(value, "completed original row backup")


def build_reverse_graph(law, envelope, budget):
    """Every positive edge of every allowed action, including duplicates before union."""
    budget.add("reverse_graphs_built")
    parents = [set() for _ in range(law.core["n"])]
    for i, actions in enumerate(envelope.allowed):
        budget.add("reverse_graph_state_scans")
        for action in actions:
            budget.add("reverse_graph_action_scans")
            if action in TERMINAL:
                continue
            for p, child, fee in law.core["edges"][i][action]:
                budget.add("reverse_graph_raw_edge_scans")
                if p > 0:
                    parents[child].add(i)
    graph = tuple(tuple(sorted(row)) for row in parents)
    budget.add("reverse_graph_unique_edges", sum(map(len, graph)))
    return graph


def _recompute(law, envelope, lower, upper, states_descending, budget):
    for i in states_descending:
        budget.add("bound_states_recomputed")
        low = high = None
        for action in envelope.allowed[i]:
            lo_a = backup(law, i, action, lower, budget, "bounds")
            hi_a = backup(law, i, action, upper, budget, "bounds")
            if low is None:
                low, high = lo_a, hi_a
            else:
                budget.add("action_extrema_comparisons", 2)
                if lo_a < low:
                    low = lo_a
                if hi_a > high:
                    high = hi_a
        budget.add("computed_bound_order_checks")
        need(low <= high, "computed lower value does not exceed upper")
        lower[i], upper[i] = low, high


def full_bounds(law, envelope, budget):
    validate_envelope(law, envelope, budget)
    budget.add("full_bound_intents")
    n = law.core["n"]
    lower, upper = [Fraction(0)] * n, [Fraction(0)] * n
    states = tuple(range(n - 1, -1, -1))
    _recompute(law, envelope, lower, upper, states, budget)
    graph = build_reverse_graph(law, envelope, budget)
    result = BoundState(law.identity, envelope, tuple(lower), tuple(upper), graph,
                        None, tuple(range(n)), states)
    budget.add("full_bounds_completed")
    return result


def child_bounds(law, parent, envelope, budget):
    validate_envelope(law, envelope, budget)
    need(parent.law_identity == law.identity and parent.envelope.domain == law.domain,
         "no cross-law or cross-domain cache reuse")
    n = law.core["n"]
    need(len(parent.lower) == len(parent.upper) == len(parent.reverse_parents) == n,
         "complete parent cache")
    need(envelope.node_id != parent.envelope.node_id, "new child identity")
    budget.add("child_bound_intents")
    changed = []
    for i, (old, new) in enumerate(zip(parent.envelope.allowed, envelope.allowed)):
        budget.add("child_subset_state_checks")
        need(set(new) <= set(old), "child allowed actions are a subset of parent")
        if new != old:
            changed.append(i)
    budget.add("changed_action_states", len(changed))
    closure = set(changed)
    pending = list(reversed(changed))
    while pending:
        child = pending.pop()
        budget.add("ancestor_vertices_visited")
        for predecessor in parent.reverse_parents[child]:
            budget.add("ancestor_parent_edges_scanned")
            if predecessor not in closure:
                closure.add(predecessor)
                pending.append(predecessor)
    # Copies are local. The immutable parent is never mutated, even on failure.
    lower, upper = list(parent.lower), list(parent.upper)
    descending = tuple(sorted(closure, reverse=True))
    _recompute(law, envelope, lower, upper, descending, budget)
    # Explicit full graph rebuild for the next child. This is not a speed claim.
    graph = build_reverse_graph(law, envelope, budget)
    result = BoundState(law.identity, envelope, tuple(lower), tuple(upper), graph,
                        parent.envelope.node_id, tuple(changed), descending)
    budget.add("child_bounds_completed")
    return result


def pack_bound(bound):
    return {
        "law_identity": bound.law_identity,
        "domain_kind": bound.envelope.domain.kind,
        "domain_digest": bound.envelope.domain.digest,
        "node_id": bound.envelope.node_id,
        "catalog_members": list(bound.envelope.members),
        "parent_node_id": bound.parent_node_id,
        "allowed_actions": [list(row) for row in bound.envelope.allowed],
        "lower_exact": [str(x) for x in bound.lower],
        "upper_exact": [str(x) for x in bound.upper],
        "changed_states": list(bound.changed_states),
        "recomputed_states_descending": list(bound.recomputed_states_descending),
        "positive_allowed_reverse_parents": [list(row) for row in bound.reverse_parents],
        "original_evaluate_called": False,
    }
