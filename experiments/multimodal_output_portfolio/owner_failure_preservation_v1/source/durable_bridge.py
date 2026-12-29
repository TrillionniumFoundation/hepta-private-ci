"""Persist actual tensor state and output in the owner's completion transaction."""
from dataclasses import asdict, replace
import hashlib
import io
from pathlib import Path
import time

import torch

from durable_state_v1.budget_types import Binding, Cost
from durable_state_v1 import durable_owner
from model_store import RESOURCE_PROFILE
from owner_bridge import CommittedStep, require_binding
from real_adapters import NeuralAdapter, canonical_digest
from state_codec import MAX_BYTES, clone_tree, tensor_storage_receipt, tree_digest


def encode(value):
    copied = clone_tree(value)
    if any(row['logical_bytes'] != row['storage_bytes'] for row in tensor_storage_receipt(copied)):
        raise ValueError('serialized state retains unrelated backing storage')
    stream = io.BytesIO()
    torch.save(copied, stream)
    raw = stream.getvalue()
    if not 0 < len(raw) <= MAX_BYTES:
        raise ValueError('bounded serialized state required')
    return raw


def decode(raw):
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_BYTES:
        raise ValueError('bounded owner state bytes required')
    value = torch.load(io.BytesIO(raw), weights_only=True, map_location='cpu')
    return clone_tree(value)


def local_binding(original):
    return Binding(**asdict(original))


def resource_profile():
    return dict(RESOURCE_PROFILE, schema='hepta.durable-real-forward-resource-profile.v1',
        units=dict(RESOURCE_PROFILE['units'],output_bytes=
            'newly produced logical tensor bytes committed once to durable outbox; replay reads are not new production'),
        external_delivery_acknowledgement=False, serializer_maximum_bytes=MAX_BYTES,
        retained_payload_storage_is_additional_to_four_axes=True,
        owner_profile=durable_owner.PROFILE,
        owner_source_sha256=hashlib.sha256(Path(durable_owner.__file__).read_bytes()).hexdigest(),
        bridge_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())


def make_adapter(store, kind, input_digest, objective_digest):
    _, original = store.adapter(kind, input_digest, objective_digest)
    rebound = replace(original,resource_profile_digest=canonical_digest(resource_profile()))
    return NeuralAdapter(kind,store.models[kind],rebound,input_digest), rebound


class DurableProcess:
    def __init__(self, owner, adapter, binding, payload, frontier):
        require_binding(adapter, binding)
        adapter.validate(payload)
        if tree_digest(payload) != frontier.state_digest:
            raise ValueError('actual tensor payload differs from committed state digest')
        self.owner, self.adapter, self.binding = owner, adapter, binding
        self.payload, self.frontier = payload, frontier
        self.physical_history, self.failed = [], False

    @classmethod
    def register(cls, owner, run_id, process_id, adapter, binding):
        binding = local_binding(binding)
        require_binding(adapter, binding)
        payload = adapter.initial_payload()
        adapter.validate(payload)
        frontier = owner.register_state(run_id, process_id, binding, tree_digest(payload),
                                        encode(payload), adapter.allowed_actions)
        return cls(owner, adapter, binding, payload, frontier)

    @classmethod
    def restore(cls, owner, run_id, process_id, adapter, binding):
        binding = local_binding(binding)
        require_binding(adapter, binding)
        saved = owner.restore_state(run_id, process_id, binding)
        return cls(owner, adapter, binding, decode(saved['payload']), saved['frontier'])

    def step(self, action, raw_input=None, operation_id=None):
        if self.failed or tree_digest(self.payload) != self.frontier.state_digest:
            raise ValueError('failed or uncommitted local state')
        quoted = self.adapter.quote(action, self.payload)
        if action == 'initialize':
            self.adapter.validate_raw_input(raw_input)
        elif raw_input is not None:
            raise ValueError('generation accepts only its own pending emission')
        operation = operation_id or f"{self.frontier.process_id}:{self.payload['action_index']:03d}"
        ticket = self.owner.admit(self.frontier, operation, action, Cost(**quoted))
        before_calls = self.adapter.physical_calls
        try:
            result = self.adapter.execute_admitted(action, self.payload, raw_input)
            self.adapter.validate(result['payload'])
            if result['state_digest'] != tree_digest(result['payload']) or result['observed_cost'] != quoted:
                raise ValueError('executed state or actual cost differs from admitted contract')
            serialize_started = time.perf_counter()
            state_bytes = encode(result['payload'])
            emission_bytes = b'' if result['emission'] is None else encode(result['emission'])
            serialization_seconds = time.perf_counter()-serialize_started
        except BaseException as primary_error:
            self.failed = True
            failure = dict(operation_id=operation, action=action, outcome='failed',
                reserved_cost=quoted, observed_neural_calls=self.adapter.physical_calls-before_calls,
                primary_error_type=type(primary_error).__name__,
                owner_failure_commit_confirmed=False, failure_record_error_type=None)
            try:
                self.owner.fail_pending(ticket)
                failure['owner_failure_commit_confirmed'] = True
            except BaseException as failure_error:
                failure['failure_record_error_type'] = type(failure_error).__name__
            self.physical_history.append(failure)
            raise
        outcome = 'stopped' if result['payload']['phase'] == 'TERMINAL' else 'succeeded'
        commit_started = time.perf_counter()
        try:
            completed = self.owner.complete_state(ticket, result['state_digest'], state_bytes,
                                                  emission_bytes, outcome)
        except BaseException:
            # A durable commit may already exist. Only query its operation id;
            # never repeat neural work or complete/fail after an ambiguous error.
            self.failed = True
            self.physical_history.append(dict(operation_id=operation, action=action,
                outcome='commit_unconfirmed', reserved_cost=quoted, observed_cost=result['observed_cost']))
            raise
        self.payload, self.frontier = result['payload'], completed
        record = dict(process_id=completed.process_id, operation_id=operation, action=action, outcome=outcome,
            quoted_cost=quoted, observed_cost=result['observed_cost'], state_digest=result['state_digest'],
            emission_digest=tree_digest(result['emission']), numerical_kernel_seconds=result['elapsed_seconds'],
            serialization_seconds=serialization_seconds, commit_seconds=time.perf_counter()-commit_started,
            stored_state_bytes=len(state_bytes), stored_emission_bytes=len(emission_bytes),
            external_delivery_acknowledged=False)
        self.physical_history.append(record)
        return CommittedStep(record, clone_tree(result['emission']))

    def committed_emission(self, operation_id):
        stored = self.owner.read_committed(self.frontier.run_id, operation_id, self.binding)
        if stored['process_id'] != self.frontier.process_id:
            raise ValueError('committed operation belongs to a different process')
        if stored['acknowledged']:
            raise ValueError('local consumer has already acknowledged this output')
        return None if not stored['emission'] else decode(stored['emission'])
