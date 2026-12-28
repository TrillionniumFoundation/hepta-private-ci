"""Continuing owner for actual, fixed-map state-feedback contexts."""
from dataclasses import replace
from pathlib import Path
from threading import Lock
import time
import uuid

from . import gain
from .owner_input import FeedbackInputAuthority
from .owner_port import FeedbackReadoutPort
from .owner_records import (CENTER, Context, FEEDBACK_EPSILON, FeedbackContract, Live,
                            MAX_CONTEXTS, OPERATION_DEADLINE_NS, Snapshot, TRANSITIONS)
from ..epoch_control_journal import ControlJournal
from ..epoch_risk import RiskContinuity
from ..epoch_worker import EpochHostWorker
from ..model_observation import origin_view
from ..records import digest, encoded, identity, require

MAX_EVENTS, MAX_BYTES, MAX_EVENT_BYTES = 4096, 16*1024*1024, 65536


class FeedbackOwner:
    def __init__(self, port, inputs, risk, workers, contract, directory):
        require(type(port) is FeedbackReadoutPort and type(contract) is FeedbackContract
                and port.build_identity == contract.build_identity, "feedback_real_readout_port")
        require(type(inputs) is FeedbackInputAuthority
                and inputs.contract_identity == contract.identity
                and inputs.registry is not port.registry, "feedback_derived_input_authority")
        require(type(risk) is RiskContinuity, "feedback_actual_existing_risk_observer")
        require(type(workers) is tuple and len(workers) == 2
                and len({id(worker) for worker in workers}) == 2
                and all(type(worker) is EpochHostWorker and worker.quiescent() is True
                        and worker.status()["slot"] == slot
                        for slot, worker in enumerate(workers)), "feedback_two_quiescent_host_workers")
        root = Path(directory)
        require(root.is_absolute(), "feedback_owner_directory")
        root.mkdir(mode=0o700)
        self._label, self._lock = uuid.uuid4().hex, Lock()
        self._port, self._inputs, self._risk = port, inputs, risk
        self._workers, self._contract, self._root = workers, contract, root
        self._events, self._event_bytes, self._journal_failed = [], 0, False
        self._journal = ControlJournal(root/"EVENTS.jsonl")
        self._origins, self._context_labels, self._readout_labels = {}, [], []
        self._adopted, self._last_failure = None, None
        self._publications = []
        self._issuer = object()
        self._worker_tokens = tuple(worker.claim(self._label) for worker in workers)
        self._port_token, self._risk_token = port.claim(self._label), risk.claim(self._label)
        observed = risk.observe(self._risk_token, phase="feedback_owner_created")
        self._live = Live(Snapshot(self._label, contract.identity, None, (), (), (), observed, False),
                          (), (None,)*4, ())
        self._record("owner_created", dict(contract=contract.identity,
            function=contract.function.identity, alpha="111/128",
            actual_gain_epsilon=str(contract.gain_bound.epsilon),
            common_epsilon=str(FEEDBACK_EPSILON), readout_port=port.identity,
            model_registry=port.registry.identity, input_registry=inputs.registry.identity,
            risk_observer=risk.identity, memory_calls=0, host_pair_calls=0, hia_calls=0))

    @property
    def contract(self):
        return self._contract

    def snapshot(self):
        with self._lock:
            return self._live.snapshot

    def histories(self):
        with self._lock:
            return dict(states=self._live.states, latest=self._live.latest,
                closed_contexts=self._live.closed_contexts, origins=tuple(self._origins.values()),
                publications=tuple(self._publications))

    def events(self):
        with self._lock:
            return tuple(self._events)

    def _mark_publication(self, kind, context):
        # Observed after the single Live assignment, before releasing either guard.
        # A failure here cannot undo the already visible assignment.
        self._publications.append((len(self._publications), time.monotonic_ns(), kind,
            context.identity, context.transition, context.publication_sequence, context.state))

    def _record(self, event, data):
        require(not self._journal_failed, "feedback_owner_journal_unavailable")
        sequence = len(self._events)
        value = dict(owner=self._label, global_sequence=sequence,
                     monotonic_ns=time.monotonic_ns(), data=data)
        raw = encoded(dict(event=event, **value))
        require(sequence < MAX_EVENTS and len(raw) <= MAX_EVENT_BYTES
                and self._event_bytes+len(raw) <= MAX_BYTES, "feedback_owner_journal_capacity")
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
                and self._event_bytes+events*MAX_EVENT_BYTES <= MAX_BYTES,
                "feedback_owner_journal_reservation")

    def _checked(self, expected):
        require(type(expected) is Snapshot and expected is self._live.snapshot,
                "feedback_stale_or_foreign_snapshot")
        require(not expected.poisoned, "feedback_owner_poisoned")
        return self._live

    def _deadline(self, deadline, phase):
        require(time.monotonic_ns() < deadline, "feedback_owned_operation_deadline:"+phase)

    def _quiet(self):
        require(all(worker.quiescent() is True for worker in self._workers),
                "feedback_governed_workers_not_confirmed_quiescent")

    def _model_keys(self, context=None):
        keys = {self._contract.endpoint(b"\0"*16).authority_key(self._port.build_identity)}
        if context is not None:
            for name in (context.anchor.identity, *context.used_readouts):
                require(name in self._origins, "feedback_state_lineage_origin_missing")
                keys.add(self._origins[name].authority_key)
        return tuple(sorted(keys))

    def _consume_readout(self, label):
        require(label not in self._readout_labels, "feedback_owner_readout_label_consumed")
        self._readout_labels.append(label)

    def _claim_readout(self, lease, origin):
        require(lease.owns_origin(origin) and origin.identity not in self._origins
                and self._contract.same_model(origin.endpoint)
                and origin.build_identity == self._contract.build_identity,
                "feedback_actual_whole_owned_origin")
        self._origins[origin.identity] = origin

    def _failed(self, old, observed, event, error, published, details):
        base = self._live if published else old
        self._live = replace(base, snapshot=replace(base.snapshot, poisoned=True,
            consumed_contexts=tuple(self._context_labels),
            readout_attempts=tuple(self._readout_labels),
            consumed_readouts=tuple(self._origins), risk_observation_json=observed))
        record = dict(error_type=type(error).__name__, error=str(error)[:2048],
            state_already_published=published,
            preserved_transition=None if base.snapshot.context is None else base.snapshot.context.transition,
            preserved_state=None if base.snapshot.context is None else base.snapshot.context.state,
            attempted_readouts=tuple(self._readout_labels), claimed_origins=tuple(self._origins),
            global_claims_and_risk_not_reset=True, **details)
        if not self._journal_failed:
            try:
                self._record(event, record)
            except BaseException as secondary:
                record["secondary_journal_error"] = (type(secondary).__name__, str(secondary)[:1024])
        self._last_failure = record
        return record

    def adopt_and_enter(self, permit, *, expected):
        return self._enter(permit, expected=expected, adopt=True)

    def enter(self, permit, *, expected):
        return self._enter(permit, expected=expected, adopt=False)

    def _enter(self, permit, *, expected, adopt):
        with self._lock:
            old = self._checked(expected)
            require((self._adopted is None) is adopt, "feedback_explicit_first_adoption")
            prior = old.snapshot.context
            require(prior is None or prior.lifecycle == "converged",
                    "feedback_previous_context_not_closed")
            require(self._inputs.owns(permit), "feedback_owned_derived_input_scope")
            name = permit.grant.label
            require(name not in self._context_labels and len(self._context_labels) < MAX_CONTEXTS,
                    "feedback_context_consumed_or_capacity")
            self._quiet()
            self._room(12)
            deadline = time.monotonic_ns()+OPERATION_DEADLINE_NS
            ordinal = len(old.closed_contexts)
            self._context_labels.append(name)
            context_id = identity(dict(owner=self._label, ordinal=ordinal,
                label=name, contract=self.contract.identity, input_scope=permit.identity))
            readout_label = self._label+".anchor."+str(ordinal)
            self._consume_readout(readout_label)
            observed, published, prior_adopted = old.snapshot.risk_observation_json, False, self._adopted
            try:
                self._record("context_attempt", dict(context=context_id, ordinal=ordinal,
                    input_scope=permit.identity, input_source=permit.grant.input_source,
                    external_query=digest(permit.grant.query), readout_label=readout_label,
                    adopt_requested=adopt, initialization="actual_public_cold_center",
                    full_cold_history=True, statistical_unit_created=False))
                observed = self._risk.observe(self._risk_token, phase="before_feedback_context")
                with self._port.governed(self._port_token, self._inputs.registry,
                        (permit.key,), self._model_keys(), attempt=self._label+":entry:"+str(ordinal)) as lease:
                    endpoint = self.contract.endpoint(permit.grant.query)
                    self._deadline(deadline, "before_anchor_readout")
                    lease.check("before_anchor_input_use")
                    anchor = lease.readout(endpoint, label=readout_label, scheduler="atomic_batch")
                    self._claim_readout(lease, anchor)
                    require(anchor.endpoint.query == permit.grant.query, "actual_anchor_query")
                    self._record("anchor_readout_returned", dict(context=context_id,
                        origin=origin_view(anchor), current_readouts=len(self._origins)))
                    full_map = identity(dict(schema="hepta.memory-feedback.context-map.v1",
                        contract=self.contract.identity, artifact_function=self.contract.function.identity,
                        anchor_values=anchor.drive_q24, anchor_origin=anchor.identity,
                        context=context_id, parameter_generation=0, parameter_age=0))
                    self._quiet()
                    observed = self._risk.observe(self._risk_token, phase="after_feedback_anchor")
                    sequence = self._record("context_publication_ready", dict(context=context_id,
                        full_map=full_map, anchor=anchor.identity, state=CENTER, local_transition=0,
                        complete_cold_history=((0, CENTER),), input_scope=permit.identity,
                        input_authority=lease.input_guard.observation(),
                        model_authority=lease.model_guard.observation(), risk=digest(observed)))
                    context = Context(context_id, name, ordinal, permit, anchor, full_map,
                        0, sequence, CENTER, "active", ())
                    next_snapshot = Snapshot(self._label, self.contract.identity, context,
                        tuple(self._context_labels), tuple(self._readout_labels),
                        tuple(self._origins), observed, False)
                    next_live = Live(next_snapshot, ((0, CENTER),), (None,)*4, old.closed_contexts)
                    lease.publication()
                    self._deadline(deadline, "before_context_publication")
                    if adopt:
                        self._adopted = anchor
                    self._live = next_live
                    published = True
                    self._mark_publication("cold_context", context)
                self._record("context_publication_returned", dict(context=context_id,
                    sequence=sequence, local_transition=0, state=CENTER,
                    initializer_publications=1, transition_publications=0))
                return self._live.snapshot
            except BaseException as error:
                if not published:
                    self._adopted = prior_adopted
                self._failed(old, observed, "context_failed", error, published,
                    dict(context=context_id, initializer_published=published))
                raise

    def advance(self, *, value_ages, feature_ages, memory_ages, parameter_age, expected):
        from .owner_transition import advance
        return advance(self, value_ages=value_ages, feature_ages=feature_ages,
            memory_ages=memory_ages, parameter_age=parameter_age, expected=expected)

    def diagnose(self, *, expected, close=False):
        from .owner_transition import diagnose
        return diagnose(self, expected=expected, close=close)

    def seal_journal(self):
        with self._lock:
            self._quiet()
            require(self._live.snapshot.poisoned or
                (self._live.snapshot.context is not None
                 and self._live.snapshot.context.lifecycle == "converged"),
                "feedback_seal_requires_terminal_owner")
            return self._journal.seal()
