"""One continuing owner for finite immutable-artifact cold query contexts.

The initial adopt_and_enter is explicit controlled local artifact adoption.
Subsequent enter calls can change only the query. No old 16-transition owner,
risk ledger, source registry or claimed execution is reset or reconstructed.
"""
from dataclasses import replace
from pathlib import Path
from threading import Lock
import time
import uuid

from .authority import AuthorityRegistry
from .builder import MemoryBuilder
from .epoch_input import InputAuthority
from .epoch_records import (ArtifactBinding, CENTER, EpochContext, EpochContract, EpochLive,
    EpochSnapshot, EpochVersion, MAX_AUDIT_BYTES, MAX_CONTEXTS, MAX_ENTRY_ATTEMPTS,
    MAX_EVENTS, MAX_EVENT_BYTES, label)
from .epoch_risk import RiskContinuity
from .epoch_worker import EpochHostWorker
from .records import Endpoint, decoded, digest, encoded, identity, project, require


class EpochOwner:
    def __init__(self, builder, inputs, risk, workers, scheduler, planned_endpoint):
        require(type(builder) is MemoryBuilder and type(builder.registry) is AuthorityRegistry,
                "epoch_actual_memory_builder")
        require(type(inputs) is InputAuthority
                and inputs.build_identity == builder.build_identity
                and inputs.registry is not builder.registry
                and inputs.registry.identity != builder.registry.identity,
                "epoch_separate_owned_input_authority")
        require(type(risk) is RiskContinuity and type(planned_endpoint) is Endpoint,
                "epoch_actual_risk_and_planned_endpoint")
        contract = EpochContract(scheduler, builder.build_identity)
        require(type(workers) is tuple and len(workers) == contract.math.B
                and len({id(worker) for worker in workers}) == len(workers)
                and all(type(worker) is EpochHostWorker for worker in workers),
                "epoch_exact_claimed_synchronous_workers")
        require(all(worker.quiescent() is True and worker.status()["slot"] == slot
                    for slot, worker in enumerate(workers)), "epoch_initial_worker_state")
        self._lock, self._label = Lock(), uuid.uuid4().hex
        self._builder, self._inputs, self._risk = builder, inputs, risk
        self._registry, self._contract = builder.registry, contract
        self._planned, self._artifact = planned_endpoint, None
        self._workers = workers
        self._events, self._event_bytes, self._origins = [], 0, {}
        self._materialization_issuer = object()
        self._risk_token = risk.claim(self._label)
        self._worker_tokens = tuple(worker.claim(self._label) for worker in workers)
        observation = risk.observe(self._risk_token, phase="owner_created")
        self._live = EpochLive(EpochSnapshot(self._label, None, None, (), (),
            observation, False), (), (None,)*4, None, ())
        self._record("owner_created", dict(contract=contract.identity,
            planned_model=self._planned_model_identity(), risk_observer=risk.identity,
            input_registry=inputs.registry.identity, model_registry=self._registry.identity,
            workers=tuple(worker.identity for worker in workers),
            local_artifact_adoption=False, actual_pair_calls=0, actual_memory_calls=0))

    @property
    def contract(self):
        return self._contract

    def snapshot(self):
        with self._lock:
            return self._live.snapshot

    def histories(self):
        with self._lock:
            return dict(states=self._live.states, latest=self._live.latest,
                completed_contexts=self._live.completed_contexts,
                origins=tuple(self._origins.values()), artifact=self._artifact,
                input_permit=self._live.input_permit)

    def events(self):
        with self._lock:
            return tuple(self._events)

    def _planned_model_identity(self):
        return identity(dict(schema="hepta.memory-router.planned-epoch-model.v1",
            artifact=digest(self._planned.artifact), manifest=digest(self._planned.manifest),
            selected=digest(self._planned.selected_json), build=self.contract.build_identity))

    def _same_planned_model(self, endpoint):
        return (type(endpoint) is Endpoint and endpoint.artifact == self._planned.artifact
                and endpoint.manifest == self._planned.manifest
                and endpoint.selected_json == self._planned.selected_json)

    def _record(self, event, value):
        sequence = len(self._events)
        raw = encoded(dict(sequence=sequence, event=event, owner=self._label,
            monotonic_ns=time.monotonic_ns(), data=value))
        require(len(raw) <= MAX_EVENT_BYTES and sequence < MAX_EVENTS
                and self._event_bytes+len(raw) <= MAX_AUDIT_BYTES, "epoch_audit_capacity")
        self._events.append(raw)
        self._event_bytes += len(raw)
        return sequence

    def _room(self, count):
        require(len(self._events)+count <= MAX_EVENTS
                and self._event_bytes+count*MAX_EVENT_BYTES <= MAX_AUDIT_BYTES,
                "epoch_audit_reservation")

    def _checked(self, expected):
        require(type(expected) is EpochSnapshot and expected is self._live.snapshot,
                "stale_or_foreign_epoch_snapshot")
        require(not expected.poisoned, "epoch_owner_poisoned")
        return self._live

    def _quiet(self):
        require(all(worker.quiescent() is True for worker in self._workers),
                "epoch_previous_governed_use_not_quiescent")

    def _observe_risk(self, phase):
        return self._risk.observe(self._risk_token, phase=phase)

    def _build_observation(self, build_label, before):
        matches = []
        for raw in self._builder.attempts():
            value = decoded(raw)
            if (value["execution_id"] not in before
                    and Path(value["directory"]).name == build_label
                    and value["execution_id"].endswith("."+build_label)):
                matches.append((raw, value))
        require(len(matches) == 1, "epoch_build_completion_observation_unavailable")
        raw, value = matches[0]
        child = value.get("child")
        quiet = (value.get("dispatch_started") is False
                 or (type(child) is dict and child.get("confirmed_quiescent") is True
                     and child.get("authority_completion_recorded") is True))
        self._record("memory_build_observed", dict(directory=value["directory"],
            execution_id=value["execution_id"], original_attempt_sha256=digest(raw),
            status=value.get("status"), error=value.get("error"),
            confirmed_quiescent=quiet,
            observed_calls=value.get("observed_calls", value.get("counters"))))
        return quiet

    def _readout(self, permit, build_label, guard):
        # Builder ownership and attempt access occur before the final model guard.
        before = {decoded(raw)["execution_id"] for raw in self._builder.attempts()}
        token = guard.dispatch("epoch_memory_initial", build_label)
        try:
            origin = self._builder.initial(permit.grant.endpoint,
                scheduler=self.contract.scheduler, label=build_label)
        except BaseException as primary:
            try:
                if self._build_observation(build_label, before):
                    guard.complete(token, status="failed_confirmed_quiescent")
            except BaseException as observation_error:
                self._record("memory_completion_unconfirmed", dict(label=build_label,
                    original_error=(type(primary).__name__, str(primary)[:1024]),
                    observation_error=(type(observation_error).__name__,
                                       str(observation_error)[:1024])))
            raise
        # Returning from the actual builder requires its exact PID completion.
        guard.complete(token, status="returned")
        require(self._builder.is_initial_origin(origin), "epoch_actual_owned_readout")
        require(self._build_observation(build_label, before), "epoch_readout_quiescence")
        return origin

    def adopt_and_enter(self, permit, context_label, *, expected):
        return self._enter(permit, context_label, expected=expected, adopt=True)

    def enter(self, permit, context_label, *, expected):
        return self._enter(permit, context_label, expected=expected, adopt=False)

    def _enter(self, permit, context_label, *, expected, adopt):
        with self._lock:
            old = self._checked(expected)
            require((self._artifact is None) is adopt, "epoch_explicit_one_time_adoption")
            require(old.snapshot.context is None
                    or old.snapshot.context.lifecycle == "converged", "epoch_previous_context_not_closed")
            require(self._inputs.owns(permit), "epoch_owned_input_permit")
            endpoint = permit.grant.endpoint
            require(self._same_planned_model(endpoint), "epoch_query_cannot_edit_artifact")
            if self._artifact is not None:
                require(self._artifact.same_model(endpoint), "epoch_adopted_model_changed")
            label(context_label)
            require(context_label not in old.snapshot.claimed_labels, "epoch_context_label_consumed")
            require(len(old.snapshot.claimed_labels) < MAX_ENTRY_ATTEMPTS
                    and len(old.completed_contexts) < MAX_CONTEXTS, "epoch_global_entry_capacity")
            self._quiet()
            self._room(10)
            claimed = (*old.snapshot.claimed_labels, context_label)
            ordinal = len(old.completed_contexts)
            context_id = identity(dict(owner=self._label, label=context_label, ordinal=ordinal,
                model=self._planned_model_identity(), input_scope=permit.identity))
            build_label = self._label+"."+str(len(claimed)-1)
            observation = old.snapshot.risk_observation_json
            prior_artifact = self._artifact
            self._live = replace(old, snapshot=replace(old.snapshot, claimed_labels=claimed))
            try:
                self._record("context_attempt", dict(context=context_id, label=context_label,
                    ordinal=ordinal, adopt=adopt, input_scope=permit.identity,
                    input_source=permit.grant.input_source, query=digest(endpoint.query),
                    build_label=build_label, query_is_statistical_unit=False))
                observation = self._observe_risk("before_query_readout")
                with self._inputs.guard(permit, phase="epoch_readout",
                        attempt=self._label+":entry:"+str(len(claimed)-1)) as input_guard:
                    origin = self._readout(permit, build_label, input_guard)
                    require(origin.endpoint == endpoint
                            and origin.build_identity == self.contract.build_identity
                            and origin.identity not in self._origins, "epoch_fresh_complete_origin")
                    self._origins[origin.identity] = origin
                    self._live = replace(self._live, snapshot=replace(self._live.snapshot,
                        claimed_origins=tuple(self._origins)))
                    with self._registry.guard((origin.authority_key,), phase="epoch_entry_publication",
                            attempt=self._label+":entry:"+str(len(claimed)-1)) as model_guard:
                        observation = self._observe_risk("after_query_readout")
                        self._quiet()
                        artifact = ArtifactBinding(self._label, origin) if adopt else prior_artifact
                        version = EpochVersion(self._label, self.contract.identity, artifact.identity,
                            context_id, origin, project(self.contract.math.base, origin.drive_q24))
                        version.check(self.contract, artifact)
                        input_guard.publication()
                        model_guard.publication()
                        sequence = self._record("context_ready", dict(context=context_id,
                            artifact=artifact.identity, map=version.identity, origin=origin.identity,
                            local_transition=0, state=CENTER, risk=digest(observation),
                            input_authority=input_guard.observation(),
                            model_authority=model_guard.observation()))
                        context = EpochContext(context_id, context_label, ordinal, permit.identity,
                            version, 0, sequence, CENTER, "active", ())
                        snapshot = EpochSnapshot(self._label, artifact.identity, context,
                            claimed, tuple(self._origins), observation, False)
                        self._artifact = artifact
                        self._live = EpochLive(snapshot, ((0, CENTER),), (None,)*4,
                                               permit, old.completed_contexts)
                self._record("context_returned", dict(context=context_id, state=CENTER,
                    local_transition=0, actual_readout_origin=origin.identity))
                return self._live.snapshot
            except BaseException as error:
                self._artifact = prior_artifact
                self._live = replace(old, snapshot=replace(old.snapshot,
                    claimed_labels=claimed, claimed_origins=tuple(self._origins),
                    risk_observation_json=observation, poisoned=True))
                self._record("context_failed", dict(context=context_id,
                    error_type=type(error).__name__, error=str(error)[:1024],
                    prior_context=None if old.snapshot.context is None else old.snapshot.context.identity,
                    prior_state=None if old.snapshot.context is None else old.snapshot.context.state,
                    actual_claimed_origins=tuple(self._origins), global_claims_retained=True))
                raise

    def advance(self, *, value_ages, feature_ages, expected):
        from .epoch_transition import advance
        return advance(self, value_ages=value_ages, feature_ages=feature_ages, expected=expected)

    def diagnose(self, *, expected):
        from .epoch_transition import diagnose
        return diagnose(self, expected=expected, close=False)

    def finish(self, *, expected):
        from .epoch_transition import diagnose
        return diagnose(self, expected=expected, close=True)
