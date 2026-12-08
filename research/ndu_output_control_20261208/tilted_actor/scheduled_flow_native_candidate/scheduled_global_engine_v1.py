"""Independent scheduled-flow global actor sampler; no neural/provider calls.

At content depth t, the frozen policy-independent coefficient is betas[t]
and instant utility is 1-betas[t]. The virtual public root has beta=1.
Callbacks must supply the original conditional law and fresh innovations;
the generic driver cannot establish those facts about a native implementation.
"""

from dataclasses import dataclass
import math


PROFILE = "hepta.harmonic-actor.scheduled-flow-global-engine.v1"


@dataclass(frozen=True)
class PublicRoot:
    state: object
    identity: str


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
    public_root_queries: int
    content_proposals: int
    leaf_queries: int
    final_state: object
    beta_schedule: tuple[float, ...]


class PrimitiveCapReached(Exception):
    """Only the unique signal owned by this sampler is a mathematical cap."""


class ScheduledGlobalSampler:
    """One complete global sample, with an immutable deterministic beta list.

    Callback signatures are public_root(id), proposal(state,id,outer),
    leaf_probability(state,id), coin(p,id,role), terminal(state), emit(event).
    These use this module's PublicRoot/Proposal types, not old episode types.
    A general coin must support every registered beta in (0,1], as well as
    leaf probabilities in [1/2,1]. No fixed-half native compatibility is claimed.
    """

    def __init__(self, *, betas, primitive_cap, public_root, proposal,
                 leaf_probability, coin, terminal, emit):
        if type(betas) not in (tuple, list) or len(betas) > 64:
            raise ValueError("Predeclare at most 64 content coefficients")
        if any(type(b) not in (int, float) or not math.isfinite(b)
               or not 0 < b <= 1 for b in betas):
            raise ValueError("Every frozen beta must lie in (0,1]")
        if type(primitive_cap) is not int or primitive_cap < 1:
            raise ValueError("One positive integer global primitive cap is required")
        if not all(callable(f) for f in (public_root, proposal, leaf_probability, coin, terminal, emit)):
            raise TypeError("Every conditional-law and audit callback is required")
        self.betas = tuple(float(b) for b in betas)
        self.horizon, self.cap = len(self.betas), primitive_cap
        self.public_root, self.proposal = public_root, proposal
        self.leaf_probability, self.coin, self.terminal, self.emit = leaf_probability, coin, terminal, emit
        self.primitives = self.roots = self.proposals = self.leaves = self.sequence = 0
        self.started = False
        self._cap_signal = PrimitiveCapReached()

    def _beta(self, remaining):
        if not 1 <= remaining <= self.horizon:
            raise RuntimeError("A content coefficient was requested at the wrong depth")
        return self.betas[self.horizon - remaining]

    def _event(self, kind, **fields):
        record = {"schema": PROFILE, "sequence": self.sequence, "kind": kind,
                  "primitive_count": self.primitives, **fields}
        self.sequence += 1
        self.emit(record)

    def _charge(self, operation, remaining, parent):
        if self.primitives == self.cap:
            self._event("primitive_cap", next_kind=operation, remaining=remaining,
                        parent_call_id=parent, primitive_cap=self.cap)
            raise self._cap_signal
        self.primitives += 1
        if operation == "public_root":
            self.roots += 1
        elif operation == "leaf":
            self.leaves += 1
        else:
            self.proposals += 1
        self._event("primitive_started", call_id=self.primitives, operation=operation,
                    remaining=remaining, parent_call_id=parent)
        return self.primitives

    def _coin(self, probability, call_id, role, remaining):
        if type(probability) not in (int, float) or not math.isfinite(probability) or not 0 <= probability <= 1:
            raise ValueError("Invalid Bernoulli probability")
        result = self.coin(float(probability), call_id, role)
        if type(result) is not bool or (probability == 0 and result) or (probability == 1 and not result):
            raise ValueError("The coin callback returned an impossible outcome")
        self._event("coin_returned", call_id=call_id, role=role, remaining=remaining,
                    probability=float(probability), result=result)
        return result

    def _terminal(self, state):
        result = self.terminal(state)
        if type(result) is not bool:
            raise TypeError("The frozen terminal predicate must return bool")
        return result

    def _proposal(self, state, call_id, outer):
        edge = self.proposal(state, call_id, outer)
        if (type(edge) is not Proposal or type(edge.identity) is not str or not edge.identity
                or (edge.score_token is not None) != outer):
            raise ValueError("Wrong proposal type, identity or outer-only gradient scope")
        self._event("proposal_returned", call_id=call_id, edge_identity=edge.identity,
                    outer=outer, gradient_token_present=edge.score_token is not None)
        return edge

    def _query(self, state, remaining, parent):
        if remaining == 0 or self._terminal(state):
            call_id = self._charge("leaf", remaining, parent)
            probability = self.leaf_probability(state, call_id)
            if type(probability) not in (int, float) or not math.isfinite(probability) or not .5 <= probability <= 1:
                raise ValueError("The complete terminal oracle must return 1/G in [1/2,1]")
            return self._coin(probability, call_id, "leaf", remaining)
        beta = self._beta(remaining)
        while True:
            call_id = self._charge("oracle_proposal", remaining, parent)
            edge = self._proposal(state, call_id, False)
            if self._query(edge.state, remaining - 1, call_id):
                self._event("oracle_returned", call_id=call_id, result=True)
                return True
            if self._coin(beta, call_id, "oracle_failure_stop", remaining):
                self._event("oracle_returned", call_id=call_id, result=False)
                return False
            self._event("oracle_retry", call_id=call_id, unchanged_parent_call_id=parent)

    def sample_global(self):
        if self.started:
            raise RuntimeError("One sampler owns exactly one complete auxiliary sample")
        self.started = True
        self._event("global_path_started", horizon=self.horizon, primitive_cap=self.cap,
                    virtual_data_root_beta=1, virtual_data_root_actor_score=0,
                    content_betas=list(self.betas), content_beta_hex=[b.hex() for b in self.betas],
                    content_instant_utility_formula="1-beta_at_same_depth")
        edges, state, remaining = [], None, self.horizon
        status = "complete_fixed_boundary"
        try:
            while True:
                call_id = self._charge("public_root", self.horizon + 1, None)
                root = self.public_root(call_id)
                if type(root) is not PublicRoot or type(root.identity) is not str or not root.identity:
                    raise ValueError("A public initial state without a score token is required")
                self._event("public_root_returned", call_id=call_id, public_identity=root.identity,
                            gradient_token_present=False)
                if not self._query(root.state, self.horizon, call_id):
                    self._event("public_root_rejected", call_id=call_id, public_identity=root.identity)
                    continue
                state = root.state
                self._event("public_root_accepted", call_id=call_id, public_identity=root.identity,
                            accepted_inner_future_reused=False)
                break
            while remaining > 0 and not self._terminal(state):
                alive, beta = False, self._beta(remaining)
                while True:
                    call_id = self._charge("outer_proposal", remaining, None)
                    if not alive and self._coin(beta, call_id, "outer_race", remaining):
                        alive = True
                    edge = self._proposal(state, call_id, True)
                    if not self._query(edge.state, remaining - 1, call_id):
                        self._event("outer_rejected", call_id=call_id, phase="alive" if alive else "race")
                        continue
                    if not alive:
                        self._event("outer_killed", call_id=call_id)
                        return self._finish("complete_auxiliary_kill", edges, state)
                    edges.append(edge)
                    self._event("outer_edge_returned", call_id=call_id,
                                edge_identity=edge.identity, completed_outer_edges=len(edges))
                    state, remaining = edge.state, remaining - 1
                    break
        except PrimitiveCapReached as error:
            if error is not self._cap_signal:
                raise
            status = "primitive_cap_zero_gradient"
        return self._finish(status, edges, state)

    def _finish(self, status, edges, state):
        if self.primitives != self.roots + self.proposals + self.leaves:
            raise RuntimeError("The complete global primitive accounting differs")
        selected = () if status == "primitive_cap_zero_gradient" else tuple(edges)
        self._event("global_path_finished", status=status, completed_outer_edges=len(edges),
                    gradient_edges=len(selected), public_root_queries=self.roots,
                    content_proposals=self.proposals, leaf_queries=self.leaves,
                    all_rejected_root_and_inner_work_included=True,
                    virtual_root_and_inner_tokens_added_to_gradient=False,
                    primitive_cap_common_scaling_or_scalar_target_claimed=False,
                    fixed_half_work_or_variance_constants_claimed=False)
        return Outcome(status, selected, len(edges), self.primitives, self.roots,
                       self.proposals, self.leaves, state, self.betas)
