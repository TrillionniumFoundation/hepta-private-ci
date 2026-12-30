"""Trusted adapter bridge: reserve, execute, then atomically persist all results."""
from dataclasses import asdict, dataclass, replace
import hashlib
from pathlib import Path
import time

import torch

from durable_state_v1.budget_types import Binding, Cost
from .bounded_codec import decode, encode
from .identity import BindingScope
from .three_contract import WIRE
from .value_state import validate_control as validate_controller
from joint_state_v1 import joint_owner
from joint_state_v1.joint_owner import Completion, CONTROL_ACTIONS
from model_store import RESOURCE_PROFILE
from owner_bridge import require_binding
from real_adapters import NeuralAdapter, canonical_digest
from state_codec import clone_tree, tree_digest


@dataclass
class Member:
    adapter: object
    binding: Binding
    payload: dict
    frontier: object


@dataclass(frozen=True)
class CommittedBatch:
    batch_id: str
    records: tuple
    emissions: dict
    controller_digest: str


def resource_profile():
    return dict(RESOURCE_PROFILE, schema='hepta.joint-real-forward-resources.v1',
        units=dict(RESOURCE_PROFILE['units'], output_bytes=
            'new logical tensor bytes committed once to joint durable outbox; replay is not production'),
        owner_profile=joint_owner.PROFILE, controller_has_separate_owner_operations=True,
        model_state_controller_state_and_outbox_share_completion_transaction=True,
        retained_serialized_storage_is_additional_to_four_axes=True,
        retained_wire_profile=WIRE,
        replay_bytes_are_not_new_production=True, external_delivery_acknowledged=False,
        owner_source_sha256=hashlib.sha256(Path(joint_owner.__file__).read_bytes()).hexdigest(),
        bridge_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())


def make_adapter(store, kind, input_digest, objective_digest):
    _, original = store.adapter(kind, input_digest, objective_digest)
    binding = Binding(**asdict(replace(original,
        resource_profile_digest=canonical_digest(resource_profile()))))
    return NeuralAdapter(kind, store.models[kind], binding, input_digest), binding


def validate_emission(adapter, result, quote):
    emission, payload = result['emission'], result['payload']
    if emission is None:
        if quote['output_bytes']:
            raise ValueError('admitted output was not produced')
        return
    if not isinstance(emission, torch.Tensor):
        raise ValueError('actual model emission must be a tensor')
    if emission.numel()*emission.element_size() != quote['output_bytes']:
        raise ValueError('logical output bytes differ from admitted output')
    retained = payload['history'][-1]
    if adapter.kind == 'text':
        if emission.dtype != torch.uint8 or int(emission.item()) != retained:
            raise ValueError('emitted byte differs from retained generated history')
    elif (not torch.equal(emission, retained)
          or emission.untyped_storage().data_ptr() == retained.untyped_storage().data_ptr()):
        raise ValueError('emitted tensor differs from or aliases retained history')


class JointForward:
    def __init__(self, owner, binding, control, frontier, members, storage_binding):
        self.storage_binding = storage_binding
        self.owner, self.binding = owner, binding
        self.control, self.frontier, self.members = control, frontier, members
        self.failed, self.pending, self.history = False, None, []
        self.verify_local()

    @staticmethod
    def validate_control(payload):
        validate_controller(payload)
        if (type(payload) is not dict or payload.get('schema') != 'hepta.joint-controller-state.v1'
                or payload.get('phase') not in ('NEW', 'READY', 'CLEANED', 'TERMINAL')):
            raise ValueError('bounded joint controller state required')
        clone_tree(payload)
        return tree_digest(payload)

    @staticmethod
    def check_storage_binding(scope, controller_binding, members):
        if type(scope) is not BindingScope or set(members) != {'image', 'video'}:
            raise ValueError('explicit new three-member setup storage identity required')
        actual = {'controller': controller_binding, **members}
        if actual != scope.bound():
            raise ValueError('all three five-field Bindings must use the new setup storage profile')

    def verify_local(self):
        self.check_storage_binding(self.storage_binding, self.binding,
            {key: member.binding for key, member in self.members.items()})
        if self.failed or self.pending is not None:
            raise ValueError('joint worker failed or has an unresolved operation')
        if self.validate_control(self.control) != self.frontier.state_digest:
            raise ValueError('local controller state differs from its committed frontier')
        for member in self.members.values():
            require_binding(member.adapter, member.binding)
            member.adapter.validate(member.payload)
            if tree_digest(member.payload) != member.frontier.state_digest:
                raise ValueError('local actual model state differs from its committed frontier')

    @classmethod
    def register(cls, owner, run_id, controller_binding, control, adapters, storage_binding):
        cls.check_storage_binding(storage_binding, controller_binding,
                                  {key: pair[1] for key, pair in adapters.items()})
        if not 1 <= len(adapters) <= 4 or 'controller' in adapters:
            raise ValueError('one to four distinct model members required')
        binding = Binding(**asdict(controller_binding))
        control = clone_tree(control)
        frontier = owner.register_state(run_id, 'controller', binding,
            cls.validate_control(control), encode(control), CONTROL_ACTIONS)
        members = {}
        for kind, (adapter, original) in adapters.items():
            local = Binding(**asdict(original))
            require_binding(adapter, local)
            if local.objective_digest != binding.objective_digest:
                raise ValueError('controller and model must share one objective binding')
            payload = adapter.initial_payload()
            adapter.validate(payload)
            current = owner.register_state(run_id, kind, local, tree_digest(payload),
                                            encode(payload), adapter.allowed_actions)
            members[kind] = Member(adapter, local, payload, current)
        return cls(owner, binding, control, frontier, members, storage_binding)

    @classmethod
    def restore(cls, owner, run_id, controller_binding, adapters, storage_binding):
        cls.check_storage_binding(storage_binding, controller_binding,
                                  {key: pair[1] for key, pair in adapters.items()})
        binding = Binding(**asdict(controller_binding))
        requested = [('controller', binding)]
        for kind, (adapter, original) in adapters.items():
            local = Binding(**asdict(original))
            require_binding(adapter, local)
            if local.objective_digest != binding.objective_digest:
                raise ValueError('restored objective bindings differ')
            requested.append((kind, local))
        saved = owner.restore_portfolio(run_id, requested)
        control, members = decode(saved[0]['payload']), {}
        for (kind, local), row in zip(requested[1:], saved[1:]):
            payload = decode(row['payload'])
            adapter = adapters[kind][0]
            adapter.validate(payload)
            if (payload['phase'] == 'TERMINAL') != (row['status'] == 'stopped'):
                raise ValueError('restored tensor phase and durable process status disagree')
            members[kind] = Member(adapter, local, payload, row['frontier'])
        return cls(owner, binding, control, saved[0]['frontier'], members, storage_binding)

    def execute(self, batch_id, control_action, actions, update_control):
        """The trusted callback computes the successor only after joint admission.

        actions contains (member_name, action_name, bound_raw_input_or_None).
        A callback may run the frozen native planner for setup. It cannot emit.
        """
        self.verify_local()
        actions = tuple(actions)
        if len(actions) > 4 or len({row[0] for row in actions}) != len(actions):
            raise ValueError('distinct bounded model actions required')
        requests = [(self.frontier, batch_id+':controller', control_action, Cost())]
        quotes = []
        for kind, action, raw in actions:
            member = self.members[kind]
            quote = member.adapter.quote(action, member.payload)
            if action == 'initialize':
                member.adapter.validate_raw_input(raw)
            elif raw is not None:
                raise ValueError('generation may consume only its committed internal state')
            quotes.append(quote)
            requests.append((member.frontier, batch_id+':'+kind, action, Cost(**quote)))
        tickets = self.owner.admit_batch(batch_id, requests)
        self.pending = (batch_id, tickets)
        results, records, emissions, completions = {}, [], {}, []
        calls_before = {kind: self.members[kind].adapter.physical_calls for kind, _, _ in actions}
        try:
            for ticket, (kind, action, raw), quote in zip(tickets[1:], actions, quotes):
                member = self.members[kind]
                result = member.adapter.execute_admitted(action, member.payload, raw)
                member.adapter.validate(result['payload'])
                if (result['state_digest'] != tree_digest(result['payload'])
                        or result['observed_cost'] != quote):
                    raise ValueError('actual model result differs from admitted state or cost')
                validate_emission(member.adapter, result, quote)
                started = time.perf_counter()
                raw_state = encode(result['payload'])
                raw_output = b'' if result['emission'] is None else encode(result['emission'])
                outcome = 'stopped' if result['payload']['phase'] == 'TERMINAL' else 'succeeded'
                completions.append(Completion(ticket, result['state_digest'], raw_state, raw_output, outcome))
                results[kind] = result
                emissions[kind] = clone_tree(result['emission'])
                records.append(dict(process_id=kind, operation_id=ticket.operation_id, action=action,
                    quoted_cost=quote, observed_cost=result['observed_cost'], outcome=outcome,
                    state_digest=result['state_digest'], emission_digest=tree_digest(result['emission']),
                    numerical_kernel_seconds=result['elapsed_seconds'],
                    serialization_seconds=time.perf_counter()-started,
                    state_bytes=len(raw_state), emission_bytes=len(raw_output)))
            successors = {kind: (results[kind]['state_digest'] if kind in results else member.frontier.state_digest)
                          for kind, member in self.members.items()}
            next_control = clone_tree(update_control(clone_tree(self.control), successors, tuple(records)))
            control_digest = self.validate_control(next_control)
            control_outcome = 'stopped' if control_action == 'close' else 'succeeded'
            completions.insert(0, Completion(tickets[0], control_digest, encode(next_control), b'', control_outcome))
        except BaseException:
            self.failed = True
            failure = dict(batch_id=batch_id, outcome='execution_or_serialization_failed',
                reserved_costs=quotes, completed_records=records, actual_total_cost_confirmed=False,
                observed_neural_calls={kind: self.members[kind].adapter.physical_calls-before
                                       for kind, before in calls_before.items()})
            try:
                self.owner.fail_batch(batch_id, tickets)
                failure['failure_committed'] = True
            except BaseException as failure_error:
                failure['failure_committed'] = False
                failure['failure_record_error'] = type(failure_error).__name__
            self.history.append(failure)
            raise
        started = time.perf_counter()
        try:
            frontiers = self.owner.complete_batch(batch_id, completions)
        except BaseException:
            self.failed = True
            self.history.append(dict(batch_id=batch_id, outcome='commit_unconfirmed',
                                     completed_records=records, automatic_reexecution=False))
            raise
        self.control, self.frontier = next_control, frontiers[0]
        for (kind, _, _), current in zip(actions, frontiers[1:]):
            self.members[kind].payload, self.members[kind].frontier = results[kind]['payload'], current
        self.pending = None
        self.history.append(dict(batch_id=batch_id, outcome='committed', records=records,
            controller_digest=control_digest, commit_seconds=time.perf_counter()-started,
            external_delivery_acknowledged=False))
        return CommittedBatch(batch_id, tuple(records), emissions, control_digest)

    def committed_emission(self, kind, operation_id):
        member = self.members[kind]
        row = self.owner.read_committed(member.frontier.run_id, operation_id, member.binding)
        if row['process_id'] != kind or row['acknowledged']:
            raise ValueError('output belongs to another member or was already acknowledged')
        return None if not row['emission'] else decode(row['emission'])
