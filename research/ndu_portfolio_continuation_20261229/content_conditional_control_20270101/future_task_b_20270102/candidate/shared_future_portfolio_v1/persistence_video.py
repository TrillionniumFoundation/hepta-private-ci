"""Actual fixed-past-frame video emissions for the distinct future task.

This kernel runs only after its caller reserves and verifies the owner action.
It has no model, future reader, cost refund or external delivery authority.
"""
from dataclasses import asdict
import re
import time

import torch
from real_adapters import BINDING_KEYS, canonical_digest, cost
from state_codec import clone_tree, tree_digest
from durable_state_v1.budget_types import action_set_digest

SCHEMA = 'hepta.future-video-persistence-state.v1'
ALLOWED_ACTIONS = ('initialize', 'readout', 'stop')
FIELDS = {'schema', 'kind', 'adapter_digest', 'phase', 'action_index', 'past', 'history'}


class PastFrameVideoAdapter:
    kind = 'video'
    allowed_actions = ALLOWED_ACTIONS

    def __init__(self, binding, raw_input_digest, last_frame_tensor_digest):
        values = asdict(binding)
        if set(values) != BINDING_KEYS or values['legal_actions_digest'] != action_set_digest(ALLOWED_ACTIONS):
            raise ValueError('explicit three-action persistence delegate binding')
        if any(type(v) is not str or re.fullmatch(r'[0-9a-f]{64}', v) is None
               for v in (*values.values(), raw_input_digest, last_frame_tensor_digest)):
            raise ValueError('exact request and past-frame identities')
        self.binding, self.raw_input_digest = values, raw_input_digest
        self.last_frame_tensor_digest = last_frame_tensor_digest
        self.identity = canonical_digest(dict(kind='video', binding=values,
            input_digest=raw_input_digest, last_frame_tensor_digest=last_frame_tensor_digest,
            observed_frame=3, predicted_frames=[4, 5, 6, 7], dtype='float32',
            initialize_once=True, no_advance_kernel=True, model_calls=0))
        self.physical_calls, self.host_history = 0, []

    def initial_payload(self):
        return dict(schema=SCHEMA, kind='video', adapter_digest=self.identity,
                    phase='NEW', action_index=0, past=None, history=[])

    @staticmethod
    def _tensor(value, shape):
        if (not isinstance(value, torch.Tensor) or tuple(value.shape) != shape
                or value.dtype != torch.float32 or value.device.type != 'cpu'
                or not bool(torch.isfinite(value).all())
                or not bool(((value >= 0) & (value <= 1)).all())):
            raise ValueError('bounded exact CPU FP32 pixels')

    def validate_raw_input(self, raw):
        self._tensor(raw, (1, 4, 3, 32, 32))
        if tree_digest(raw) != self.raw_input_digest:
            raise ValueError('persistence input differs from the original observed past')
        if tree_digest(raw[:, 3]) != self.last_frame_tensor_digest:
            raise ValueError('frame3 differs from independently prepared past-only identity')

    def validate(self, payload):
        if (type(payload) is not dict or set(payload) != FIELDS or
                payload['schema'] != SCHEMA or payload['kind'] != 'video' or
                payload['adapter_digest'] != self.identity):
            raise ValueError('exact persistence payload identity')
        phase, number, history = payload['phase'], payload['action_index'], payload['history']
        if type(number) is not int or type(history) is not list or len(history) > 4:
            raise ValueError('bounded physical action and output counts')
        count, past = len(history), payload['past']
        if phase == 'NEW':
            if number != 0 or count or past is not None:
                raise ValueError('empty uninitialized persistence state')
        elif past is None:
            if phase != 'TERMINAL' or number != 1 or count:
                raise ValueError('only an initial stop has no observed frame')
        else:
            self._tensor(past, (1, 3, 32, 32))
            if tree_digest(past) != self.last_frame_tensor_digest:
                raise ValueError('restored frame is still the original frame3')
            for frame in history:
                self._tensor(frame, (1, 3, 32, 32))
                if not torch.equal(frame, past):
                    raise ValueError('every persistence output equals the bound past frame')
            if phase == 'READOUT_READY':
                if count >= 4 or number != 1+count:
                    raise ValueError('one initialization plus committed readouts')
            elif phase == 'TERMINAL':
                if number != (5 if count == 4 else 2+count):
                    raise ValueError('complete four outputs or one explicit early stop')
            else:
                raise ValueError('persistence has no feedback or hidden advance phase')
        return tree_digest(payload)

    def quote(self, action, payload):
        self.validate(payload)
        legal = {'NEW': ('initialize', 'stop'), 'READOUT_READY': ('readout', 'stop'), 'TERMINAL': ()}
        if action not in legal[payload['phase']]:
            raise ValueError('unavailable persistence action')
        return cost(0, 0, 0, 12288 if action == 'readout' else 0)

    def execute_admitted(self, action, payload, raw_input=None):
        started = time.perf_counter()
        quoted = self.quote(action, payload)
        if action != 'initialize' and raw_input is not None:
            raise ValueError('readout and stop accept no raw or future input')
        output, emission = clone_tree(payload), None
        explicit_clone_bytes = 0
        if action == 'initialize':
            self.validate_raw_input(raw_input)
            output.update(past=raw_input[:, 3].detach().contiguous().clone(), phase='READOUT_READY')
            explicit_clone_bytes += 12288
        elif action == 'readout':
            emission = output['past'].detach().clone()
            output['history'].append(emission.detach().clone())
            explicit_clone_bytes += 24576
            if len(output['history']) == 4:
                output['phase'] = 'TERMINAL'
        else:
            output['phase'] = 'TERMINAL'
        output['action_index'] += 1
        state_digest = self.validate(output)
        elapsed = time.perf_counter()-started
        self.host_history.append(dict(action=action, completed=True, wall_seconds=elapsed,
            explicit_new_frame_clone_bytes=explicit_clone_bytes, neural_calls=0,
            quote_validate_hash_clone_included_in_call_elapsed=True, not_zero_total_cpu_cost=True))
        return dict(payload=output, emission=emission, observed_cost=quoted,
                    elapsed_seconds=elapsed, state_digest=state_digest)
