"""Global-data harmonic objective with one shared primitive budget.

The virtual data root has i=0, beta=1 and zero actor score. Conditional
content uses the unchanged fixed-half engine's oracle and fresh outer edges.
A primitive cap returns a whole zero gradient; it is a biased approximation,
not the common-scaling finite-root cap used by the separate proper-pair study.
"""

from dataclasses import dataclass
import hashlib
from pathlib import Path

import bernoulli_tilted_engine_v1 as parent


PROFILE = "hepta.harmonic-actor.global-virtual-data-root-engine.v1"
PARENT_SOURCE_SHA256 = "610deeb30cc287645b6f391869df5056fb0a7625c620b6d15a5252cc2d09070e"


@dataclass(frozen=True)
class PublicRoot:
    state: object
    identity: str


@dataclass(frozen=True)
class GlobalOutcome:
    status: str
    gradient_edges: tuple[parent.Proposal, ...]
    completed_outer_edges: int
    primitives: int
    public_root_queries: int
    content_proposals: int
    leaf_queries: int
    final_state: object


class GlobalDataRootSampler(parent.TiltedActorSampler):
    """Fresh public classes, conditional oracle and outer path share one counter.

    public_root(call_id) returns PublicRoot from the frozen class law. It must
    return an immutable initial content state and exclude the private target
    or member index. All six original content callback signatures are retained.
    One object performs exactly one global sample and never resets its budget.
    """

    def __init__(self, *, primitive_cap, public_root, proposal,
                 leaf_probability, coin, terminal, emit):
        if hashlib.sha256(Path(parent.__file__).read_bytes()).hexdigest() != PARENT_SOURCE_SHA256:
            raise ValueError("The reviewed conditional engine source changed")
        super().__init__(primitive_cap=primitive_cap, proposal=proposal,
            leaf_probability=leaf_probability, coin=coin, terminal=terminal, emit=emit)
        if not callable(public_root):
            raise TypeError("A frozen public-class callback is required")
        self.public_root = public_root
        self.public_root_queries = 0

    def _event(self, kind, **fields):
        event = {"schema": PROFILE, "conditional_engine_schema": parent.PROFILE,
                 "sequence": self.sequence, "kind": kind, "primitive_count": self.primitives, **fields}
        self.sequence += 1
        self.emit(event)

    def sample(self, state, horizon):
        raise RuntimeError("Use sample_global(horizon) for the declared global-data objective")

    def sample_global(self, horizon):
        if self.started:
            raise RuntimeError("A global sampler instance owns exactly one auxiliary path")
        if type(horizon) is not int or not 0 <= horizon <= 64:
            raise ValueError("Declared content horizon must be an integer in [0,64]")
        self.started = True
        self._event("global_path_started", horizon=horizon, primitive_cap=self.cap,
                    virtual_data_root_beta=1, virtual_data_root_actor_score=0)
        edges, state, remaining = [], None, horizon
        status = "complete_fixed_boundary"
        try:
            while True:
                call_id = self._charge("public_root", horizon + 1, None)
                self.public_root_queries += 1
                root = self.public_root(call_id)
                if type(root) is not PublicRoot or type(root.identity) is not str or not root.identity:
                    raise ValueError("Public root must have an immutable-state identity and no score token")
                self._event("public_root_returned", call_id=call_id, public_identity=root.identity,
                            gradient_token_present=False)
                accepted = self._query(root.state, horizon, call_id)
                if not accepted:
                    self._event("public_root_rejected", call_id=call_id, public_identity=root.identity)
                    continue
                # The accepted inner continuation is discarded. Only its
                # originally proposed public initial state enters the outer walk.
                state = root.state
                self._event("public_root_accepted", call_id=call_id, public_identity=root.identity,
                            accepted_inner_future_reused=False)
                break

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
                        return self._global_outcome("complete_auxiliary_kill", edges, state)
                    edges.append(edge)
                    self._event("outer_edge_returned", call_id=call_id,
                                edge_identity=edge.identity, completed_outer_edges=len(edges))
                    state, remaining = edge.state, remaining - 1
                    break
        except parent.PrimitiveCapReached as error:
            if error is not self._cap_signal:
                raise
            status = "primitive_cap_zero_gradient"
        return self._global_outcome(status, edges, state)

    def _global_outcome(self, status, edges, state):
        selected = () if status == "primitive_cap_zero_gradient" else tuple(edges)
        content_proposals = self.proposals - self.public_root_queries
        if content_proposals < 0 or self.primitives != self.public_root_queries + content_proposals + self.leaves:
            raise RuntimeError("Global public/content/leaf primitive accounting differs")
        self._event("global_path_finished", status=status, completed_outer_edges=len(edges),
                    gradient_edges=len(selected), public_root_queries=self.public_root_queries,
                    content_proposals=content_proposals, leaf_queries=self.leaves,
                    all_rejected_root_and_inner_work_included=True,
                    virtual_root_and_inner_tokens_added_to_gradient=False,
                    primitive_cap_gradient_common_scaling_or_optimum_preservation_claimed=False)
        return GlobalOutcome(status, selected, len(edges), self.primitives,
                             self.public_root_queries, content_proposals, self.leaves, state)
