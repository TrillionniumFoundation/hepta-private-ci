"""One owner member per modality with an immutable learned/persistence choice."""
from dataclasses import asdict, replace
import time
from real_adapters import NeuralAdapter
from video_adapter import VideoAdapter
from state_codec import clone_tree, tree_digest
from durable_state_v1.budget_types import action_set_digest
from shared_capture_conditional_selector_v1.known_image_copy import KnownImageCopyAdapter
from shared_capture_conditional_selector_v1.return_contract import digest, sha
from .persistence_video import PastFrameVideoAdapter
from .future_admission import authorize, committed_value
from .future_catalog import AXES, action_cost

SCHEMA = 'hepta.future-output-choice-state.v1'


class FutureChoiceAdapter:
    def __init__(self, kind, model, binding, raw_input_digest, raw_provider, last_frame_digest=None):
        if kind not in ('image', 'video'):
            raise ValueError('image or video future-output member')
        self.kind = kind
        self.allowed_actions = ('initialize', 'readout', 'stop') if kind == 'image' else (
            'initialize', 'readout', 'advance', 'stop')
        self.binding = asdict(binding)
        for value in (*self.binding.values(), raw_input_digest):
            sha(value, 'exact original request and future-execution binding')
        if binding.legal_actions_digest != action_set_digest(self.allowed_actions):
            raise ValueError('explicit registered union actions')
        cls = KnownImageCopyAdapter if kind == 'image' else PastFrameVideoAdapter
        inner_binding = replace(binding, legal_actions_digest=action_set_digest(cls.allowed_actions),
            support_digest=digest(dict(parent_support=binding.support_digest,
                internal_delegate='future-'+kind+'-persistence', separately_registered=False)))
        if kind == 'image':
            if last_frame_digest is not None:
                raise ValueError('image uses its exact observed grayscale input')
            self.learned = NeuralAdapter(kind, model, binding, raw_input_digest)
            self.persistence = cls(inner_binding, raw_input_digest)
        else:
            sha(last_frame_digest, 'independent observed-frame3 tensor identity')
            self.learned = VideoAdapter(model, binding, raw_input_digest)
            self.persistence = cls(inner_binding, raw_input_digest, last_frame_digest)
        self.raw_input_digest, self.raw_provider = raw_input_digest, raw_provider
        self.identity = digest(dict(schema='hepta.future-output-choice-adapter.v1', kind=kind,
            binding=self.binding, learned=self.learned.identity, persistence=self.persistence.identity,
            raw_input_digest=raw_input_digest, deferred_input=True))
        self.joint, self.raw_attempts, self.raw_returns = None, 0, 0
        self.host_history, self.poisoned = [], False

    @property
    def physical_calls(self):
        return self.learned.physical_calls + self.persistence.physical_calls

    def attach(self, joint):
        if self.joint is not None or joint.members[self.kind].adapter is not self:
            raise ValueError('one registered modality attachment')
        self.joint = joint

    def initial_payload(self):
        return dict(schema=SCHEMA, kind=self.kind, adapter_digest=self.identity, phase='NEW',
                    action_index=0, branch=None, plan_digest=None, inner=None, history=[])

    def validate(self, payload):
        if (type(payload) is not dict or set(payload) != set(self.initial_payload()) or
                payload['schema'] != SCHEMA or payload['kind'] != self.kind or
                payload['adapter_digest'] != self.identity or type(payload['action_index']) is not int or
                type(payload['history']) is not list):
            raise ValueError('exact future-output branch payload')
        mode = payload['branch']
        if mode is None:
            if (payload['phase'], payload['action_index'], payload['inner'],
                    payload['plan_digest'], payload['history']) != ('NEW', 0, None, None, []):
                raise ValueError('neutral state precedes branch execution')
        else:
            sha(payload['plan_digest'], 'persisted selected future plan')
            if mode == 'absent':
                if (payload['phase'], payload['action_index'], payload['inner'], payload['history']) != (
                        'TERMINAL', 1, None, []):
                    raise ValueError('absent branch only stops at cleanup')
            elif mode in ('learned', 'persistence'):
                delegate = getattr(self, mode)
                delegate.validate(payload['inner'])
                if (payload['phase'] != payload['inner']['phase'] or
                        payload['action_index'] != payload['inner']['action_index'] or
                        tree_digest(payload['history']) != tree_digest(payload['inner']['history'])):
                    raise ValueError('outer state equals the actual delegate state')
                if self.kind == 'image' and mode == 'persistence' and payload['history']:
                    if tree_digest(payload['history'][0]) != self.raw_input_digest:
                        raise ValueError('restored persistence equals the original observed image')
            else:
                raise ValueError('fixed future-output branch set')
        clone_tree(payload)
        return tree_digest(payload)

    def validate_raw_input(self, raw):
        if raw is not None or self.raw_provider is None:
            raise ValueError('only a deferred bound past initializer capability')

    def quote(self, action, payload):
        self.validate(payload)
        if self.poisoned or action not in self.allowed_actions or payload['phase'] == 'TERMINAL':
            raise ValueError('available single-attempt branch action')
        value = committed_value(self.joint)
        plan = value['selected_plan']
        mode = plan[self.kind+'_mode']
        if payload['branch'] is not None and (payload['branch'] != mode or
                payload['plan_digest'] != digest(plan)):
            raise ValueError('selected branch cannot change within the request')
        if mode == 'absent':
            if action != 'stop' or payload['phase'] != 'NEW':
                raise ValueError('absent modality is only cleaned up')
            cost = dict.fromkeys(AXES, 0)
        else:
            delegate = getattr(self, mode)
            inner = delegate.initial_payload() if payload['inner'] is None else payload['inner']
            cost = delegate.quote(action, inner)
            wanted = dict.fromkeys(AXES, 0) if action == 'stop' else dict(zip(AXES,
                action_cost(plan['image_mode'], plan['video_mode'], self.kind, action)))
            if cost != wanted:
                raise ValueError('actual delegate quote differs from future catalog')
        authorize(self.joint, self, action, cost, require_pending=False)
        return cost

    def execute_admitted(self, action, payload, raw_input=None):
        started = time.perf_counter()
        record = dict(action=action, completed=False, raw_read=False)
        self.host_history.append(record)
        try:
            cost = self.quote(action, payload)
            value = authorize(self.joint, self, action, cost, require_pending=True)
            if raw_input is not None:
                raise ValueError('only the deferred original past input')
            plan = value['selected_plan']
            mode = plan[self.kind+'_mode']
            record['branch'] = mode
            if mode == 'absent':
                out, emission = self.initial_payload(), None
                out.update(phase='TERMINAL', action_index=1, branch='absent', plan_digest=digest(plan))
            else:
                delegate = getattr(self, mode)
                inner = delegate.initial_payload() if payload['inner'] is None else payload['inner']
                raw = None
                if action == 'initialize':
                    self.validate_raw_input(None)
                    self.raw_attempts += 1
                    if self.raw_attempts != 1:
                        raise ValueError('one paid raw-input attempt')
                    raw = self.raw_provider()
                    self.raw_returns += 1
                    record['raw_read'] = True
                    record['raw_validated'] = False
                    delegate.validate_raw_input(raw)
                    record['raw_validated'] = True
                result = delegate.execute_admitted(action, inner, raw)
                if result['observed_cost'] != cost:
                    raise ValueError('delegate actual cost differs from reserved quote')
                state = result['payload']
                out = dict(schema=SCHEMA, kind=self.kind, adapter_digest=self.identity, branch=mode,
                    plan_digest=digest(plan), phase=state['phase'], action_index=state['action_index'],
                    inner=state, history=state['history'])
                emission = result['emission']
            state_digest = self.validate(out)
            record.update(completed=True, logical_output_bytes=cost['output_bytes'],
                          includes_internal_quotes_admission_raw_hash_clones=True)
            return dict(payload=out, emission=emission, observed_cost=cost,
                        elapsed_seconds=time.perf_counter()-started, state_digest=state_digest)
        except BaseException as error:
            self.poisoned = True
            record.update(error_type=type(error).__name__, error=str(error)[:1024],
                          physical_total_unknown=True, automatic_retry=False)
            raise
        finally:
            record['wall_seconds'] = time.perf_counter()-started
