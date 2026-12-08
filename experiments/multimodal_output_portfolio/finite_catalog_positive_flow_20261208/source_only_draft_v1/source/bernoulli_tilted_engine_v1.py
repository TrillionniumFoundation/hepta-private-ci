"""Finite-budget driver for the proved critic-free tilted actor sampler.

Callbacks supply a frozen original conditional kernel and fresh independent
randomness. Only returned outer edges carry gradient tokens. The engine does
not import a model, call a provider, or turn execution failures into a cap.
"""

from dataclasses import dataclass
import math
from typing import Callable


PROFILE = "hepta.harmonic-actor.bernoulli-tilted-engine.v1"


@dataclass(frozen=True)
class Proposal:
    state: object
    identity: str
    score_token: object | None


@dataclass(frozen=True)
class Outcome:
    status: str
    gradient_edges: tuple[Proposal, ...]
    completed_outer_edges: int
    primitives: int
    proposals: int
    leaf_queries: int
    final_state: object


class PrimitiveCapReached(Exception):
    """The single declared global primitive counter was exhausted."""


class TiltedActorSampler:
    """One auxiliary path; all recursive queries share one primitive budget.

    proposal(state, call_id, outer) must leave state unchanged and return a
    fresh sample from the original action/transition law. A gradient token is
    required exactly when outer is true. leaf_probability(state, call_id)
    performs the whole declared terminal query and returns 1/G in [1/2, 1].
    coin(p, call_id, role) draws an independent Bernoulli(p) and returns bool.
    terminal(state) is a fixed, actor-independent STOP/terminal predicate.
    emit records every event; failures in any callback propagate unchanged.
    """

    def __init__(self, *, primitive_cap: int, proposal: Callable,
                 leaf_probability: Callable, coin: Callable,
                 terminal: Callable, emit: Callable):
        if type(primitive_cap) is not int or primitive_cap < 1:
            raise ValueError("A positive integer global primitive cap is required")
        self.cap = primitive_cap
        self.proposal = proposal
        self.leaf_probability = leaf_probability
        self.coin = coin
        self.terminal = terminal
        self.emit = emit
        self.primitives = self.proposals = self.leaves = self.sequence = 0
        self.started = False
        self._cap_signal = PrimitiveCapReached()

    def _event(self, kind, **fields):
        event = {"schema": PROFILE, "sequence": self.sequence, "kind": kind,
                 "primitive_count": self.primitives, **fields}
        self.sequence += 1
        self.emit(event)

    def _charge(self, kind, remaining, parent):
        if self.primitives == self.cap:
            self._event("primitive_cap", next_kind=kind, remaining=remaining,
                        parent_call_id=parent, primitive_cap=self.cap)
            raise self._cap_signal
        self.primitives += 1
        if kind == "leaf":
            self.leaves += 1
        else:
            self.proposals += 1
        call_id = self.primitives
        self._event("primitive_started", call_id=call_id, operation=kind,
                    remaining=remaining, parent_call_id=parent)
        return call_id

    def _coin(self, probability, call_id, role):
        if (type(probability) not in (int, float) or not math.isfinite(probability)
                or not 0 <= probability <= 1):
            raise ValueError("Invalid declared Bernoulli probability")
        result = self.coin(float(probability), call_id, role)
        if type(result) is not bool or (probability == 0 and result) or (probability == 1 and not result):
            raise ValueError("Coin callback returned an impossible or non-Boolean result")
        self._event("coin_returned", call_id=call_id, role=role,
                    probability=float(probability), result=result)
        return result

    def _proposal(self, state, call_id, outer):
        edge = self.proposal(state, call_id, outer)
        if (type(edge) is not Proposal or type(edge.identity) is not str or not edge.identity
                or (edge.score_token is not None) != outer):
            raise ValueError("Proposal identity or outer-only gradient token is invalid")
        self._event("proposal_returned", call_id=call_id, edge_identity=edge.identity,
                    outer=outer, gradient_token_present=edge.score_token is not None)
        return edge

    def _query(self, state, remaining, parent):
        if remaining == 0 or self.terminal(state):
            call_id = self._charge("leaf", remaining, parent)
            probability = self.leaf_probability(state, call_id)
            if (type(probability) not in (int, float) or not math.isfinite(probability)
                    or not .5 <= probability <= 1):
                raise ValueError("The complete boundary oracle must return 1/G in [1/2,1]")
            return self._coin(probability, call_id, "leaf")
        while True:
            call_id = self._charge("oracle_proposal", remaining, parent)
            edge = self._proposal(state, call_id, False)
            child = self._query(edge.state, remaining - 1, call_id)
            if child:
                self._event("oracle_returned", call_id=call_id, result=True)
                return True
            if self._coin(.5, call_id, "oracle_failure_stop"):
                self._event("oracle_returned", call_id=call_id, result=False)
                return False
            self._event("oracle_retry", call_id=call_id, unchanged_parent_call_id=parent)

    def sample(self, state, horizon):
        if self.started:
            raise RuntimeError("A sampler instance owns exactly one auxiliary path")
        if type(horizon) is not int or not 0 <= horizon <= 64:
            raise ValueError("Declared finite horizon must be an integer in [0,64]")
        self.started = True
        self._event("path_started", horizon=horizon, primitive_cap=self.cap)
        edges, remaining = [], horizon
        status = "complete_fixed_boundary"
        try:
            while remaining > 0 and not self.terminal(state):
                alive = False
                while True:
                    call_id = self._charge("outer_proposal", remaining, None)
                    if not alive and self._coin(.5, call_id, "outer_race"):
                        alive = True
                    edge = self._proposal(state, call_id, True)
                    success = self._query(edge.state, remaining - 1, call_id)
                    if not success:
                        self._event("outer_rejected", call_id=call_id, phase="alive" if alive else "race")
                        continue
                    if not alive:
                        self._event("outer_killed", call_id=call_id)
                        return self._outcome("complete_auxiliary_kill", edges, state)
                    edges.append(edge)
                    self._event("outer_edge_returned", call_id=call_id,
                                edge_identity=edge.identity, completed_outer_edges=len(edges))
                    state, remaining = edge.state, remaining - 1
                    break
        except PrimitiveCapReached as error:
            if error is not self._cap_signal:
                raise
            status = "primitive_cap_zero_gradient"
        return self._outcome(status, edges, state)

    def _outcome(self, status, edges, state):
        selected = () if status == "primitive_cap_zero_gradient" else tuple(edges)
        if self.primitives != self.proposals + self.leaves:
            raise RuntimeError("Complete primitive accounting differs")
        self._event("path_finished", status=status, completed_outer_edges=len(edges),
                    gradient_edges=len(selected), proposals=self.proposals, leaf_queries=self.leaves,
                    unreturned_work_included_in_cost=True,
                    inner_score_tokens_added_to_gradient=False)
        return Outcome(status, selected, len(edges), self.primitives,
                       self.proposals, self.leaves, state)
