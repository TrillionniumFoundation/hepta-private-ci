# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Prototype host adapter narrowing, never enlarging, retained HIA invocation budgets."""
from contextlib import contextmanager
from hashlib import sha256
import json
import math
import resource
import time
from owner_metadata_v2 import OwnerRejected, wire
from leased_backend import LeasedBackend, admission_errors

class BudgetBackend(LeasedBackend):
    def __init__(self, service):
        super().__init__(service)
        self._invocation_limit_ms = None

    @contextmanager
    def limited(self, milliseconds):
        if type(milliseconds) is not int or milliseconds <= 0 or self._invocation_limit_ms is not None:
            raise OwnerRejected('E_WSP_COST_BACKEND', 'one positive exclusive invocation limit required')
        self._invocation_limit_ms = milliseconds
        try:
            yield
        finally:
            self._invocation_limit_ms = None

    def timeout(self, context):
        limit = self._invocation_limit_ms
        if type(limit) is not int or limit <= 0:
            raise OwnerRejected('E_WSP_COST_BACKEND', 'unbudgeted native invocation forbidden')
        original = context['budget']['max_native_wall_ms']
        if type(original) is not int or original <= 0:
            raise OwnerRejected('E_WSP_COST_BACKEND', 'invalid retained native cap')
        return min(original, limit)

    @admission_errors
    def invoke(self, lease, function, arguments):
        from hepta.hia_agent_runner import run_native_batch
        from hepta.hia_agent_buffers import validate_arguments
        from hepta.hia_agent_service import decode_data
        from hepta.hia_agent_store import reject, uint64
        service = self.service
        service._reject_hosted_execution()
        if service._scalar_delivery() and not service._selfhost_execution():
            reject('E_HIA_EXECUTION_PROFILE', 'selected delivery does not enable lease execution', 'execution')
        lease = service._lease(lease)
        data, metadata, _program = service._native(lease['artifact'])
        if metadata['output_kind'] != 'shared':
            reject('E_HIA_ABI', 'slot generation is not an executable shared image')
        signature = metadata['signatures'].get(function) if type(function) is str else None
        if signature is None:
            reject('E_HIA_ARGUMENTS', 'call does not match the retained public ABI')
        arguments = decode_data(wire(list(arguments) if type(arguments) is tuple else arguments))
        validate_arguments(signature, arguments)
        context = service._context(metadata['context'])
        timeout_ms = self.timeout(context)
        runner = service._run_selfhost_execution if service._checked_execution() else run_native_batch
        selected = ({'execution_inputs': service._execution_inputs(lease['artifact'], metadata['context'])}
                    if service._checked_execution() else {})
        if self.page_hook:
            self.page_hook(len(self.log), lease, function, arguments)
        started = time.monotonic_ns()
        cpu_before = resource.getrusage(resource.RUSAGE_CHILDREN)
        result = runner(data, metadata['signatures'], [{'function': function, 'arguments': arguments}],
            timeout_ms=timeout_ms,
            memory_bytes=uint64(context['budget']['max_memory_bytes'], 'max_memory_bytes'),
            capture_buffers=True, **selected)
        cpu_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        entry = {'mode': 'buffer', 'planned_native_calls': 1,
                 'native_calls': (result.get('report') or {}).get('measured_calls'),
                 'wall_ns': time.monotonic_ns()-started,
                 'child_cpu_ns': int(1e9*((cpu_after.ru_utime+cpu_after.ru_stime)-(cpu_before.ru_utime+cpu_before.ru_stime))),
                 'timeout_ms': timeout_ms, 'native_cpu_cap_ns': math.ceil(timeout_ms/1000)*1000000000,
                 'original_context_wall_ms': context['budget']['max_native_wall_ms'],
                 'termination_confirmed': result.get('termination_confirmed'),
                 'status': result.get('status')}
        buffers = []
        for captured in result.pop('captured_buffers', []):
            raw = captured.pop('data')
            buffers.append({**captured, 'artifact': service.store.put(raw, 'invocation-buffer', {
                'lease': lease['id'], 'generation': lease['generation'], 'artifact': lease['artifact'],
                'function': function, 'argument': captured['argument'], 'termination_confirmed': True})})
        external = {'buffers': buffers} if signature.get('abi') else {}
        external['bounded_host_invocation'] = {
            'timeout_ms': timeout_ms, 'original_context_wall_ms': context['budget']['max_native_wall_ms'],
            'prototype_host_adapter': True}
        if service._checked_execution():
            external.update({service._execution_field(): service._execution_profile()})
            external.update(execution_receipt=service.store.json({
                'schema': 'hepta.hia.agent.lease-execution.v1', 'lease': lease,
                'function': function, 'arguments': arguments, 'outcome': result,
                'budget_scope': 'one narrower future invocation including existing proof/load/ABI/call stages'},
                'lease-execution-receipt'))
        if result['status'] == 'returned':
            observation = result['report']['observations'][0]
            returned = {'status': observation['status'], 'generation': lease['generation'],
                        'artifact': lease['artifact'], 'termination_confirmed': True, **external}
            if observation['status'] == 'returned':
                returned['values'] = observation['values']
        else:
            returned = {'status': result['status'], 'generation': lease['generation'],
                        'artifact': lease['artifact'], 'termination_confirmed': result['termination_confirmed'], **external}
        entry['result'] = returned
        self.log.append(entry)
        return returned

    @admission_errors
    def scalar_batch(self, lease, arguments):
        from hepta.hia_agent_buffers import validate_arguments
        from hepta.hia_agent_runner import run_native_batch
        from hepta.hia_agent_store import reject, uint64
        from f32_page import PAGE_WORDS, SCALAR
        service = self.service
        service._reject_hosted_execution()
        if service._scalar_delivery() and not service._selfhost_execution():
            reject('E_HIA_EXECUTION_PROFILE', 'selected delivery does not enable lease execution', 'execution')
        lease = service._lease(lease)
        data, metadata, _ = service._native(lease['artifact'])
        if metadata['output_kind'] != 'shared':
            reject('E_HIA_ABI', 'retained generation is not an executable shared image')
        signature = metadata['signatures'].get(SCALAR)
        if signature is None or signature.get('params') != ['u32', 'u32', 'u32'] or signature.get('returns') != ['u64']:
            reject('E_HIA_ABI', 'scalar batch requires the exact retained three-word ABI')
        arguments = json.loads(wire(arguments))
        if type(arguments) is not list or not 1 <= len(arguments) <= PAGE_WORDS:
            reject('E_HIA_ARGUMENTS', 'scalar batch requires 1..1024 frozen calls')
        for args in arguments:
            validate_arguments(signature, args)
        context = service._context(metadata['context'])
        timeout_ms = self.timeout(context)
        runner = service._run_selfhost_execution if service._checked_execution() else run_native_batch
        selected = ({'execution_inputs': service._execution_inputs(lease['artifact'], metadata['context'])}
                    if service._checked_execution() else {})
        if self.page_hook:
            self.page_hook(len(self.log), lease, SCALAR, arguments)
        started = time.monotonic_ns()
        cpu_before = resource.getrusage(resource.RUSAGE_CHILDREN)
        result = runner(data, metadata['signatures'],
            [{'function': SCALAR, 'arguments': x} for x in arguments],
            timeout_ms=timeout_ms, memory_bytes=uint64(context['budget']['max_memory_bytes'], 'max_memory_bytes'), **selected)
        cpu_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt = service.store.json({'schema': 'hepta.wsp.scalar-page-receipt.v2',
            'lease': lease, 'arguments': arguments, 'result': result, 'prototype_host_extension': True,
            'bounded_timeout_ms': timeout_ms, 'original_context_wall_ms': context['budget']['max_native_wall_ms']},
            'wsp-scalar-page-receipt')
        report = result.get('report') or {}
        self.log.append({'mode': 'scalar', 'native_calls': report.get('measured_calls'),
            'planned_native_calls': len(arguments), 'wall_ns': time.monotonic_ns()-started,
            'child_cpu_ns': int(1e9*((cpu_after.ru_utime+cpu_after.ru_stime)-(cpu_before.ru_utime+cpu_before.ru_stime))),
            'timeout_ms': timeout_ms, 'native_cpu_cap_ns': math.ceil(timeout_ms/1000)*1000000000,
            'original_context_wall_ms': context['budget']['max_native_wall_ms'],
            'receipt': receipt, 'status': result.get('status'), 'termination_confirmed': result.get('termination_confirmed')})
        if result.get('termination_confirmed') is not True or result.get('status') != 'returned':
            raise RuntimeError('scalar page has no confirmed complete native return')
        observations = report.get('observations')
        if (report.get('complete') is not True or report.get('completed_cases') != len(arguments)
                or type(observations) is not list or len(observations) != len(arguments)
                or any(x.get('status') != 'returned' or len(x.get('values', [])) != 1 for x in observations)):
            raise RuntimeError('scalar page lacks complete observations')
        return {'values': [x['values'][0] for x in observations], 'artifact': lease['artifact'],
                'generation': lease['generation'], 'termination_confirmed': True, 'receipt': receipt}
