"""Finite native policy and real model progress share one durable controller."""
from dataclasses import asdict
import json

import contract as prior
from native_codec import action_rows
from native_runner import write
from state_codec import tree_digest

from durable_state_v1.budget_types import Binding, Cost, action_set_digest
from joint_state_v1.joint_owner import CONTROL_ACTIONS
from joint_real_forward_v1.joint_bridge import JointForward, make_adapter, resource_profile
from joint_real_forward_v1.ndu_contract import (
    charged_operations, compile_graph, cost_schema, objective, state_key)


MAX_PLAN_BYTES = 1_048_576


class NDUController:
    def __init__(self, joint, store, input_digests, mac_budget, source_digest, native_sha256):
        self.joint, self.store = joint, store
        self.input_digests, self.budget = input_digests, mac_budget
        self.source_digest, self.native_sha256 = source_digest, native_sha256
        self.plan = None
        self.observe()

    @staticmethod
    def bindings(store, input_digests, budget, source_digest, native_sha256):
        if (store.generation != prior.MODEL_GENERATION
                or store.manifest_sha256 != prior.INPUT_MANIFEST_SHA256
                or set(input_digests) != set(prior.KINDS)):
            raise ValueError('frozen actual model generation and requests required')
        obj = prior.digest(objective(budget))
        controller = Binding(store.generation, obj, action_set_digest(CONTROL_ACTIONS),
            prior.digest(dict(input_manifest=store.manifest_sha256, input_digests=input_digests,
                controller_source=source_digest, native_binary_sha256=native_sha256)),
            prior.digest(dict(costs=cost_schema(), physical_profile=resource_profile())))
        adapters = {kind: make_adapter(store, kind, input_digests[kind], obj) for kind in prior.KINDS}
        return controller, adapters

    @classmethod
    def create(cls, owner, run_id, store, input_digests, budget, source_digest, native_sha256):
        binding, adapters = cls.bindings(store, input_digests, budget, source_digest, native_sha256)
        owner.create_run(run_id, Cost(**dict(zip(prior.AXES, prior.limits(budget)))),
            binding.objective_digest, maximum_operations=80, maximum_retained_bytes=64*1024*1024)
        state = dict(schema='hepta.joint-controller-state.v1', phase='NEW', slot=0,
            progress=[0, 0, 0], objective_digest=binding.objective_digest,
            model_generation=store.generation, controller_source=source_digest,
            native_binary_sha256=native_sha256, mac_budget=budget, plan_json=None,
            plan_digest=None, graph_digest=None, native_result_json=None,
            setup_work=None, setup_fee_ticks=prior.SETUP_TICKS+prior.NATIVE_MAX_OPERATIONS,
            model_state_digests={k: tree_digest(a.initial_payload()) for k, (a, _) in adapters.items()},
            slot_records=[], cleanup_records=[])
        joint = JointForward.register(owner, run_id, binding, state, adapters)
        return cls(joint, store, input_digests, budget, source_digest, native_sha256)

    @classmethod
    def restore(cls, owner, run_id, store, input_digests, budget, source_digest, native_sha256):
        binding, adapters = cls.bindings(store, input_digests, budget, source_digest, native_sha256)
        joint = JointForward.restore(owner, run_id, binding, adapters)
        return cls(joint, store, input_digests, budget, source_digest, native_sha256)

    def observe(self):
        joint, state = self.joint, self.joint.control
        joint.verify_local()
        progress, slot, phase = tuple(state['progress']), state['slot'], state['phase']
        prior.integer(slot, 0, prior.HORIZON, 'committed slot')
        prior.validate_progress(progress)
        if (state['objective_digest'] != prior.digest(objective(self.budget))
                or state['model_generation'] != self.store.generation
                or state['controller_source'] != self.source_digest
                or state['native_binary_sha256'] != self.native_sha256
                or state['mac_budget'] != self.budget or len(state['slot_records']) != slot
                or sum(progress) > slot):
            raise ValueError('committed controller contract or cursor changed')
        if phase in ('CLEANED', 'TERMINAL') and slot != prior.HORIZON:
            raise ValueError('cleanup or close occurred before the declared horizon')
        view = joint.owner.inspect(joint.frontier.run_id)
        if (view['run']['objective'] != joint.binding.objective_digest
                or view['run']['initial'] != dict(zip(prior.AXES, prior.limits(self.budget)))
                or view['run']['remaining'] != dict(zip(prior.AXES, prior.remaining(self.budget, progress)))
                or view['run']['maximum_operations'] != 80
                or view['run']['used_operations'] != charged_operations(phase, slot, progress)):
            raise ValueError('committed budget or operation count differs from actual progress')
        rows = {row['process_id']: row for row in view['processes']}
        if set(rows) != {'controller', *prior.KINDS}:
            raise ValueError('unexpected joint members')
        for index, kind in enumerate(prior.KINDS):
            member, row = joint.members[kind], rows[kind]
            cleanup = phase in ('CLEANED', 'TERMINAL') and progress[index] < prior.MAX_PROGRESS[index]
            expected_phase = 'TERMINAL' if cleanup else prior.phase(kind, progress[index])
            expected_status = 'stopped' if expected_phase == 'TERMINAL' else 'active'
            if (member.payload['phase'] != expected_phase
                    or member.payload['action_index'] != progress[index]+int(cleanup)
                    or state['model_state_digests'][kind] != member.frontier.state_digest
                    or row['binding'] != asdict(member.binding)
                    or {k: row[k] for k in asdict(member.frontier)} != asdict(member.frontier)
                    or row['status'] != expected_status or row['pending_operation'] is not None):
                raise ValueError('model tensor state is inconsistent with committed controller')
        control = rows['controller']
        if (control['binding'] != asdict(joint.binding)
                or {k: control[k] for k in asdict(joint.frontier)} != asdict(joint.frontier)
                or control['status'] != ('stopped' if phase == 'TERMINAL' else 'active')
                or control['pending_operation'] is not None):
            raise ValueError('stale or pending durable controller')
        if phase != 'NEW':
            self.load_plan()
        return view

    def load_plan(self):
        state = self.joint.control
        raw = state['plan_json']
        if type(raw) is not str or not 0 < len(raw.encode()) <= MAX_PLAN_BYTES:
            raise ValueError('bounded persisted plan required')
        plan = json.loads(raw)
        if type(plan) is not dict or not 1 <= len(plan) <= 4096 or prior.digest(plan) != state['plan_digest']:
            raise ValueError('persisted native plan identity')
        for key, action in plan.items():
            values = key.split(':')
            if len(values) != 4 or any(not v.isascii() or not v.isdecimal() for v in values):
                raise ValueError('invalid persisted phase key')
            slot, *progress = map(int, values)
            if state_key(slot, progress) != key or action not in dict(prior.legal_actions(slot, tuple(progress), self.budget)):
                raise ValueError('persisted plan selects an unavailable phase action')
        self.plan = plan

    def setup(self, native, output_directory):
        self.observe()
        if self.joint.control['phase'] != 'NEW' or native.expected != self.native_sha256:
            raise ValueError('setup already completed or native identity differs')
        def update(state, successors, records):
            graph = compile_graph(self.budget)
            write(output_directory/'GRAPH.json', prior.canonical(graph)+b'\n')
            solution, receipt = native.solve(graph, output_directory/'native_plan')
            if not solution['numerical_gate_passed']:
                raise ValueError('native policy failed the unchanged loss gate')
            edges = action_rows(graph)
            plan = {state_key(node['layer'], node['progress']): edges[node['id']][solution['states'][node['id']]['choice']]['action']
                    for node in graph['nodes'] if edges[node['id']]}
            raw = prior.canonical(plan).decode()
            if len(raw.encode()) > MAX_PLAN_BYTES:
                raise ValueError('native plan exceeds durable controller payload limit')
            summary = {k: solution[k] for k in ('input_sha256', 'output_sha256', 'optimal', 'policy',
                'gap_upper', 'completed_operations', 'numerical_gate_passed', 'authority')}
            summary['receipt'] = receipt
            return dict(state, phase='READY', plan_json=raw, plan_digest=prior.digest(plan),
                graph_digest=graph['semantic_graph_digest'], native_result_json=prior.canonical(summary).decode(),
                setup_work=solution['completed_operations'],
                setup_fee_ticks=prior.SETUP_TICKS+prior.NATIVE_OPERATION_TICKS*solution['completed_operations'],
                model_state_digests=successors)
        result = self.joint.execute('setup', 'setup', (), update)
        self.observe()
        return result

    def dispatch(self, raw_input_for_kind):
        self.observe()
        state, joint = self.joint.control, self.joint
        if state['phase'] != 'READY' or state['slot'] >= prior.HORIZON:
            raise ValueError('no next generation slot')
        slot, progress = state['slot'], tuple(state['progress'])
        action = self.plan[state_key(slot, progress)]
        following = dict(prior.legal_actions(slot, progress, self.budget))[action]
        actions = ()
        if action != 'wait':
            kind, local = action.split('.')
            raw = raw_input_for_kind(kind) if local == 'initialize' else None
            actions = ((kind, local, raw),)
        def update(old, successors, records):
            row = dict(slot=slot, progress_before=progress, action=action, progress_after=following,
                fee_ticks=prior.slot_fee_ticks(action), physical_records=records)
            return dict(old, slot=slot+1, progress=list(following), model_state_digests=successors,
                        slot_records=[*old['slot_records'], prior.canonical(row).decode()])
        result = joint.execute('slot:'+str(slot).zfill(2), 'wait' if action == 'wait' else 'dispatch', actions, update)
        self.observe()
        return result

    def finish(self):
        self.observe()
        state = self.joint.control
        if state['slot'] != prior.HORIZON or state['phase'] not in ('READY', 'CLEANED'):
            raise ValueError('fixed horizon must finish before cleanup')
        unfinished = tuple((kind, 'stop', None) for kind, value, maximum in
            zip(prior.KINDS, state['progress'], prior.MAX_PROGRESS) if value < maximum)
        if state['phase'] == 'READY' and unfinished:
            self.joint.execute('cleanup', 'cleanup', unfinished, lambda old, successors, records:
                dict(old, phase='CLEANED', model_state_digests=successors,
                     cleanup_records=[prior.canonical(record).decode() for record in records]))
            self.observe()
        self.joint.execute('close', 'close', (), lambda old, successors, records:
                           dict(old, phase='TERMINAL', model_state_digests=successors))
        return self.observe()
