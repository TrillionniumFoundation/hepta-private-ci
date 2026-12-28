"""Independent bounded owner with full immutable Memory origins and exact CAS.

State and audit are in-process. Worker prefixes and builder files are retained
by the controlled caller; this module is not crash recovery or a remote lease.
"""
from dataclasses import replace
from threading import Lock
import uuid

from tools.hcsn.direct_stem_20261227.hia_renewal import state_router as router
from tools.hcsn.direct_stem_20261227.hia_renewal.state_router_session import INITIAL, _state
from .authority import AuthorityError, AuthorityRegistry
from .bound_step import block
from .builder import MemoryBuilder
from .records import (BoundContract, BoundSnapshot, BoundVersion, Live, Verdict,
                      canonical, encoded, project, require)

MAX_EVENTS, MAX_BYTES = 512, 4_194_304


class BoundSession:
    def __init__(self, builder, initial_origin, workers, scheduler, initial=INITIAL):
        require(type(builder) is MemoryBuilder and type(builder.registry) is AuthorityRegistry,
                "owned_actual_memory_builder_required")
        require(builder.is_initial_origin(initial_origin), "actual_initial_origin_required")
        self._builder, self._registry, self._lock = builder, builder.registry, Lock()
        self._contract = BoundContract(scheduler, builder.build_identity)
        require(type(workers) is tuple and len(workers) == self.contract.math.B,
                "one_governed_backend_per_slot")
        require(all(callable(getattr(worker, "step", None))
                    and callable(getattr(worker, "quiescent", None)) for worker in workers),
                "backend_step_and_quiescence_required")
        require(all(worker.quiescent() is True for worker in workers), "initial_backend_busy")
        self._workers, self._events, self._event_bytes = workers, [], 0
        state = _state(initial)
        label = uuid.uuid4().hex
        active = BoundVersion(self.contract.identity, 0, None, initial_origin,
                              project(self.contract.math.base, initial_origin.drive_q24))
        with self._registry.guard((initial_origin.authority_key,),
                                  phase="initial_owner", attempt=label) as guard:
            guard.publication()
            snapshot = BoundSnapshot(label, 0, active, None, state, False)
            self._live = Live(snapshot, ((0, state),), (), (initial_origin,), (), None)

    @property
    def contract(self):
        return self._contract

    @property
    def builder(self):
        return self._builder

    def snapshot(self):
        with self._lock:
            return self._live.snapshot

    def histories(self):
        with self._lock:
            live = self._live
            return live.states, live.maps, live.origins, live.used_origins

    def events(self):
        with self._lock:
            return tuple(self._events)

    def _record(self, event, value):
        raw = encoded(dict(sequence=len(self._events), event=event, data=value))
        if len(raw) > 65536 or len(self._events) >= MAX_EVENTS or self._event_bytes+len(raw) > MAX_BYTES:
            raise RuntimeError("bound_owner_audit_capacity")
        self._events.append(raw)
        self._event_bytes += len(raw)

    def _room(self, events):
        if len(self._events)+events > MAX_EVENTS or self._event_bytes+events*65536 > MAX_BYTES:
            raise ValueError("bound_owner_audit_capacity")

    def _checked(self, expected):
        if self._live.snapshot.poisoned:
            raise RuntimeError("bound_owner_poisoned")
        if type(expected) is not BoundSnapshot or expected is not self._live.snapshot:
            raise ValueError("stale_or_foreign_bound_snapshot")
        return self._live

    def _keys(self, live, extra):
        origins = {origin.identity: origin for origin in live.origins}
        required = [origins[key] for key in live.used_origins]
        required += list(extra)
        return tuple(sorted({origin.authority_key for origin in required}))

    def stage(self, proposal, *, expected):
        with self._lock:
            live = self._checked(expected)
            self._room(2)
            old, budget = live.snapshot, self.contract.math.nu_max
            active = old.active
            owned_proposal = self.builder.owns_proposal(proposal)
            proposal_id = proposal.identity if owned_proposal else None
            def verdict(accepted, reason, candidate=None, drift=None):
                value = Verdict(accepted, reason, active.identity, candidate, drift, budget)
                self._record("stage_decision", dict(verdict=value,
                    proposal=proposal_id, transition=old.transition))
                return value
            try:
                require(owned_proposal, "owned_actual_proposal_required")
                require(proposal.active_version == active.identity
                        and proposal.active_origin == active.origin.identity, "proposal_active_anchor_changed")
                require(proposal.origin.build_identity == self.contract.build_identity, "proposal_build_changed")
                parameters = project(self.contract.math.base, proposal.origin.drive_q24)
                drift = router.functional_drift(active.parameters, parameters)
                require(drift <= proposal.mode_bound, "mode_bound_does_not_cover_full_map")
                extra = (active.origin, proposal.origin)+(() if old.staged is None else (old.staged.origin,))
                with self._registry.guard(self._keys(live, extra), phase="stage",
                        attempt=old.owner_label+":stage:"+str(len(self._events))) as guard:
                    key = canonical(parameters)
                    if key == canonical(active.parameters):
                        return verdict(False, "no_functional_change", drift=drift)
                    if old.staged is not None and key == canonical(old.staged.parameters):
                        if proposal is live.staged_proposal:
                            return verdict(True, "already_staged", old.staged.identity, drift)
                        return verdict(False, "pending_function_alias", drift=drift)
                    if drift > budget or proposal.mode_bound > budget:
                        return verdict(False, "aggregate_functional_drift", drift=drift)
                    if proposal.origin.identity not in {origin.identity for origin in live.origins}:
                        require(len(live.origins) < self.contract.max_origins, "bound_origin_capacity")
                        origins = (*live.origins, proposal.origin)
                    else:
                        origins = live.origins
                    require(active.generation+1 < 2**63, "bound_generation")
                    candidate = BoundVersion(self.contract.identity, active.generation+1,
                        active.identity, proposal.origin, parameters)
                    guard.publication()
                    result = verdict(True, "admitted", candidate.identity, drift)
                    self._live = replace(live, snapshot=replace(old, staged=candidate),
                                         origins=origins, staged_proposal=proposal)
                    return result
            except (ValueError, AuthorityError) as error:
                self._live = live
                return verdict(False, str(error))

    def advance(self, *, value_ages, feature_ages, parameter_age, expected):
        with self._lock:
            live = self._checked(expected)
            self._room(8)
            old, math = live.snapshot, self.contract.math
            k = old.transition
            require(k < self.contract.max_transitions, "bound_transition_capacity")
            for ages in (value_ages, feature_ages):
                require(type(ages) is tuple and len(ages) == 8
                        and all(type(age) is int and 0 <= age <= min(k, math.D) for age in ages),
                        "bound_read_age")
            require(type(parameter_age) is int and 0 <= parameter_age <= min(k, math.P),
                    "bound_parameter_age")
            logical = old.staged or old.active
            parameter_time = k-parameter_age
            value_indices = tuple(k-age for age in value_ages)
            feature_indices = tuple(k-age for age in feature_ages)
            cells = tuple(range((k % math.H)*math.B, (k % math.H+1)*math.B))
            blocks = []
            try:
                executed = logical if parameter_age == 0 else dict(live.maps)[parameter_time]
                history = dict(live.states)
                values = tuple(history[value_indices[r]][r] for r in range(8))
                features = tuple(history[feature_indices[r]][r] for r in range(8))
                keys = self._keys(live, (old.active.origin, logical.origin, executed.origin))
                self._record("transition_open", dict(index=k, logical=logical.identity,
                    executed=executed.identity, logical_origin=logical.origin.identity,
                    executed_origin=executed.origin.identity, parameter_time=parameter_time,
                    value_indices=value_indices, feature_indices=feature_indices,
                    prestate=old.state, value_state=values, feature_state=features))
                with self._registry.guard(keys, phase="advance",
                        attempt=old.owner_label+":advance:"+str(k)) as guard:
                    updated = list(old.state)
                    for slot, cell in enumerate(cells):
                        returned = block(self._workers[slot], slot, cell, logical, executed,
                            old, cells, parameter_time, value_indices, feature_indices,
                            values, features, guard, self._record)
                        blocks.append(returned)
                        updated[2*cell:2*cell+2] = returned.result
                    state = tuple(updated)
                    states = tuple((t, words) for t, words in (*live.states, (k+1, state))
                                   if t >= k+1-math.D)
                    maps = tuple((t, version) for t, version in (*live.maps, (k, logical))
                                 if t >= k+1-math.P)
                    lineage = tuple(sorted(set(live.used_origins) | {executed.origin.identity}))
                    published = Live(BoundSnapshot(old.owner_label, k+1, logical, None, state, False),
                                     states, maps, live.origins, lineage, None)
                    transition = dict(index=k, updated_cells=cells, logical=logical, executed=executed,
                        parameter_transition=parameter_time, value_indices=value_indices,
                        feature_indices=feature_indices, prestate=old.state, value_state=values,
                        feature_state=features, next_state=state, blocks=tuple(blocks),
                        prior_used_origins=live.used_origins, used_origins=lineage,
                        authority=guard.observation())
                    guard.publication()
                    self._record("transition_ready", dict(index=k, next_state=state,
                        logical=logical.identity, executed=executed.identity,
                        used_origins=lineage, completed_blocks=len(blocks)))
                    self._live = published
                    return transition
            except BaseException as error:
                self._live = replace(live, snapshot=replace(old, poisoned=True))
                self._record("transition_failed", dict(index=k, error_type=type(error).__name__,
                    error=str(error)[:1024], completed_blocks=len(blocks),
                    preserved_state=old.state, preserved_active=old.active.identity,
                    preserved_pending=None if old.staged is None else old.staged.identity))
                raise
