"""Finite continuing owner for source-bound online feedback head edits.

One fixed corner-anchored context retains global origins, exposure, risk
observations, logical clock and C prefix. It has no reset or recovery API.
"""
from dataclasses import replace
from pathlib import Path
from threading import Lock
import time
import uuid

from research.cell_federation.memory_router_adapter.authority import AuthorityRegistry
from research.cell_federation.memory_router_adapter.epoch_control_journal import ControlJournal
from research.cell_federation.memory_router_adapter.epoch_risk import RiskContinuity
from research.cell_federation.memory_router_adapter.epoch_worker import EpochHostWorker
from research.cell_federation.memory_router_adapter.records import (
    AuthorityKey, digest, encoded, identity, require)
from .records_v1 import (CENTER, MAX_CLOCK, MAX_MODELS, MAX_ORIGINS,
    OPERATION_DEADLINE_NS, PROFILE, WITNESS_QUERY, GainEvidence, Live, MapAtClock,
    Model, Snapshot, Version)

MAX_EVENTS, MAX_BYTES, MAX_LINE = 2048, 16*1024*1024, 65536
MAX_OPERATIONS = 64


class EditableFeedbackOwner:
    def __init__(self, port, input_registry, input_key, risk, workers, directory):
        from .port_v1 import EditableReadoutPort
        require(type(port) is EditableReadoutPort, "editable_actual_bound_native_port")
        require(type(input_registry) is AuthorityRegistry
                and input_registry is not port.registry
                and type(input_key) is AuthorityKey and input_key.build == port.build_identity,
                "editable_external_input_authority")
        require(type(risk) is RiskContinuity, "editable_existing_read_only_risk_observer")
        require(type(workers) is tuple and len(workers) == 2
                and len({id(x) for x in workers}) == 2
                and all(type(x) is EpochHostWorker and x.quiescent() is True
                        and x.status()["slot"] == slot for slot, x in enumerate(workers)),
                "editable_two_actual_host_pair_workers")
        root = Path(directory)
        require(root.is_absolute(), "editable_absolute_owner_directory")
        root.mkdir(mode=0o700)
        self._root, self._label, self._lock = root, uuid.uuid4().hex, Lock()
        self._port, self._inputs, self._input_key, self._risk = port, input_registry, input_key, risk
        self._workers, self._issuer = workers, object()
        self._worker_tokens = tuple(x.claim(self._label) for x in workers)
        self._port_token, self._risk_token = port.claim(self._label), risk.claim(self._label)
        self._origins, self._gains, self._models = {}, {}, {}
        self._attempts, self._publications, self._events = [], [], []
        self._event_bytes, self._journal_failed, self._last_failure = 0, False, None
        self._sealed = False
        self._journal = ControlJournal(root/"EVENTS.jsonl")
        self._input_scope = identity(dict(owner=self._label, profile=digest(PROFILE),
            registry=input_registry.identity, key=input_key, anchor_query=digest(WITNESS_QUERY),
            scope="fixed named synthetic corner and encodings of actual retained states"))
        context = identity(dict(owner=self._label, input_scope=self._input_scope,
                                profile=digest(PROFILE)))
        observation = risk.observe(self._risk_token, phase="editable_owner_created")
        initial = Snapshot(self._label, 0, context, 0, None, None, 0, CENTER, None, False, observation)
        self._live = Live(initial, (), (), (None,)*4)
        self._record("owner_created", dict(profile=digest(PROFILE), context=context,
            input_scope=self._input_scope, risk=digest(observation),
            actual_memory_calls=0, actual_pair_calls=0,
            state_initialized=False, authority_granted=False, statistical_trial_created=False))

    def snapshot(self):
        with self._lock:
            return self._live.snapshot

    def histories(self):
        with self._lock:
            return dict(states=self._live.states, maps=self._live.maps,
                latest=self._live.latest, origins=tuple(self._origins.values()),
                gains=tuple(self._gains.values()), state_models=self._live.state_models,
                attempts=tuple(self._attempts), publications=tuple(self._publications),
                last_failure=self._last_failure)

    def events(self):
        with self._lock:
            return tuple(self._events)

    def _record(self, event, data):
        require(not self._journal_failed, "editable_journal_failed")
        sequence = len(self._events)
        value = dict(owner=self._label, sequence=sequence,
                     monotonic_ns=time.monotonic_ns(), data=data)
        raw = encoded(dict(event=event, **value))
        require(sequence < MAX_EVENTS and len(raw) <= MAX_LINE
                and self._event_bytes+len(raw) <= MAX_BYTES, "editable_journal_capacity")
        self._events.append(raw)
        self._event_bytes += len(raw)
        try:
            self._journal.event(event, value)
        except BaseException:
            self._journal_failed = True
            raise
        return sequence

    def _room(self, events):
        require(not self._journal_failed and len(self._events)+events <= MAX_EVENTS
                and self._event_bytes+events*MAX_LINE <= MAX_BYTES,
                "editable_bounded_journal_reservation")

    def _checked(self, expected, *, initialized=True):
        require(type(expected) is Snapshot and expected is self._live.snapshot,
                "editable_stale_or_foreign_frontier")
        require(not self._sealed and not expected.poisoned and expected.revision < MAX_CLOCK,
                "editable_poisoned_or_exhausted_frontier")
        require((expected.active is not None) is initialized, "editable_initialization_scope")
        return self._live

    def _quiet(self):
        require(all(x.quiescent() is True for x in self._workers),
                "editable_governed_host_workers_not_quiescent")

    def _deadline(self, deadline, phase):
        require(time.monotonic_ns() < deadline, "editable_deadline:"+phase)

    def _resources(self, origins, gains=0):
        require(len(self._origins)+origins <= MAX_ORIGINS
                and len(self._gains)+gains <= 2*MAX_OPERATIONS,
                "editable_evidence_capacity_before_dispatch")

    def _operation(self, kind):
        require(len(self._attempts) < MAX_OPERATIONS, "editable_operation_capacity")
        label = self._label+"."+kind+"."+str(len(self._attempts))
        self._attempts.append(label)
        return label

    def _model(self, model):
        require(type(model) is Model, "editable_complete_model")
        key = model.identity
        require(key in self._models or len(self._models) < MAX_MODELS,
                "editable_retained_model_capacity")
        if key in self._models:
            require(self._models[key] == model, "editable_model_identity_conflict")
        else:
            self._models[key] = model
        return key

    def _model_keys(self, *extra):
        current = self._live.snapshot
        models = {key:self._models[key] for key in self._live.state_models}
        if current.active is not None:
            models[current.active.gain.model.identity] = current.active.gain.model
        if current.pending is not None:
            candidate = current.pending.native.candidate_model
            models[candidate.identity] = candidate
        for model in extra:
            models[model.identity] = model
        require(models and len(models) <= MAX_MODELS, "editable_complete_authority_scope")
        return tuple(sorted({model.endpoint(WITNESS_QUERY).authority_key(self._port.build_identity)
                             for model in models.values()}))

    def _claim_origin(self, lease, origin, model):
        require(lease.owns_origin(origin) and origin.identity not in self._origins
                and model.contains(origin.endpoint) and origin.build_identity == self._port.build_identity,
                "editable_owned_actual_readout")
        require(len(self._origins) < MAX_ORIGINS, "editable_origin_capacity")
        self._origins[origin.identity] = origin

    def _claim_gain(self, lease, gain):
        require(type(gain) is GainEvidence and lease.owns_gain(gain)
                and gain.build_identity == self._port.build_identity,
                "editable_owned_native_gain_evidence")
        require(gain.identity in self._gains or len(self._gains) < 2*MAX_OPERATIONS,
                "editable_gain_evidence_capacity")
        self._gains[gain.identity] = gain

    def _mark(self, kind):
        current = self._live.snapshot
        self._publications.append((kind, time.monotonic_ns(), current.revision,
            current.transition, current.prefix, current.frontier, current.state))

    def _failed(self, old, observation, error, published, **details):
        # A BaseException can fall after the Live assignment but before the
        # caller sets its local flag. The actual locked pointer is authoritative.
        base = self._live
        actual_publication = base is not old
        self._live = replace(base, snapshot=replace(base.snapshot, poisoned=True,
            revision=min(MAX_CLOCK, base.snapshot.revision+1),
            risk_observation_json=observation))
        failure = dict(type=type(error).__name__, error=str(error)[:2048],
            already_published=actual_publication, local_publication_flag=published,
            publication_flag_disagrees=(published != actual_publication),
            transition=base.snapshot.transition,
            prefix=base.snapshot.prefix, state=base.snapshot.state,
            pending=None if base.snapshot.pending is None else base.snapshot.pending.identity,
            attempts=tuple(self._attempts), retained_origins=tuple(self._origins),
            retained_models=tuple(self._models), global_books_not_reset=True, **details)
        if not self._journal_failed:
            try:
                self._record("operation_failed", failure)
            except BaseException as secondary:
                failure["secondary_journal_error"] = (type(secondary).__name__, str(secondary)[:1024])
        self._last_failure = failure

    def enter(self, model, *, expected):
        with self._lock:
            old = self._checked(expected, initialized=False)
            model_key = self._model(model)
            self._quiet()
            self._room(12)
            self._resources(1, 1)
            label = self._operation("anchor")
            deadline = time.monotonic_ns()+OPERATION_DEADLINE_NS
            observation, published = old.snapshot.risk_observation_json, False
            try:
                observation = self._risk.observe(self._risk_token, phase="before_editable_entry")
                with self._port.governed(self._port_token, self._inputs, (self._input_key,),
                        self._model_keys(model), attempt=label) as lease:
                    lease.check("before_actual_anchor")
                    self._deadline(deadline, "before_anchor")
                    origin, gain = lease.anchor(model, WITNESS_QUERY, label=label)
                    self._claim_origin(lease, origin, model)
                    self._claim_gain(lease, gain)
                    require(origin.endpoint.query == WITNESS_QUERY and gain.model == model
                            and gain.anchor_words == origin.drive_q24
                            and gain.execution_id == origin.execution_id,
                            "editable_actual_anchor_gain_same_execution")
                    version = Version(0, 0, None, gain)
                    observation = self._risk.observe(self._risk_token, phase="after_editable_entry")
                    sequence = self._record("entry_publication_ready", dict(
                        frontier=old.snapshot.frontier, anchor=origin.identity,
                        gain=gain.identity, state=CENTER, transition=0, prefix=0,
                        input_authority=lease.input_guard.observation(),
                        model_authority=lease.model_guard.observation(), risk=digest(observation)))
                    snapshot = replace(old.snapshot, revision=old.snapshot.revision+1,
                        active=version, anchor=origin, risk_observation_json=observation)
                    live = Live(snapshot, ((0, CENTER),), (MapAtClock(0, version, 0),),
                                (None,)*4, (model_key,))
                    self._quiet()
                    lease.publication()
                    self._deadline(deadline, "before_entry_publication")
                    self._live = live
                    published = True
                    self._mark("entry")
                self._record("entry_returned", dict(sequence=sequence, frontier=snapshot.frontier))
                return snapshot
            except BaseException as error:
                self._failed(old, observation, error, published, operation="entry")
                raise

    def stage(self, candidate, *, expected):
        from .stage_v1 import stage
        return stage(self, candidate, expected=expected)

    def advance(self, *, value_ages, feature_ages, memory_ages, parameter_age, expected):
        from .transition_v1 import advance
        return advance(self, value_ages=value_ages, feature_ages=feature_ages,
            memory_ages=memory_ages, parameter_age=parameter_age, expected=expected)

    def diagnose(self, *, expected):
        from .transition_v1 import diagnose
        return diagnose(self, expected=expected)

    def seal(self, *, expected):
        """Close this owner's journal after its writer and host workers are quiet."""
        from .views_v1 import snapshot_view
        with self._lock:
            require(expected is self._live.snapshot and not self._sealed
                    and not expected.poisoned, "editable_seal_current_usable_snapshot")
            self._quiet()
            status = self._port.status()
            require(status["governed_lease_active"] is False,
                    "editable_seal_no_active_governed_lease")
            old = self._live
            try:
                self._record("owner_seal", dict(snapshot=snapshot_view(expected),
                    native_port_failed=status["failed"], model_calls=0, pair_calls=0,
                    scope="owner journal only; unknown native tails are separate"))
                self._sealed = True
                result = self._journal.seal()
                require(result["records"] == len(self._events),
                        "editable_sealed_owner_record_count")
                return dict(journal=result, snapshot=snapshot_view(expected),
                    native_port_failed=status["failed"], retry_allowed=False)
            except BaseException as error:
                self._sealed = True
                self._journal_failed = True
                self._failed(old, old.snapshot.risk_observation_json, error, False,
                             operation="seal", native_port_failed=status["failed"])
                raise
