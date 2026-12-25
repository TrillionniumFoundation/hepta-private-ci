# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Retained HIA lease adapters; no installed-service mutation or profile bypass."""
from hashlib import sha256
import json
import time

from owner_metadata_v2 import OwnerRejected, wire
from f32_page import PAGE_WORDS, SCALAR


def admission_errors(function):
    def wrapped(*args, **kwargs):
        from hepta.hia_agent_store import AgentRejected
        try:
            return function(*args, **kwargs)
        except AgentRejected as exc:
            raise OwnerRejected(exc.code, str(exc)) from exc
    return wrapped


class LeasedBackend:
    def __init__(self, service):
        self.service = service
        self.log = []
        self.page_hook = None
        self.reads = 0

    @admission_errors
    def read(self, artifact):
        self.reads += 1
        return self.service.store.get(artifact)[0]

    @admission_errors
    def put(self, data, kind, metadata):
        return self.service.store.put(data, kind, metadata)

    @admission_errors
    def invoke(self, lease, function, arguments):
        if self.page_hook:
            self.page_hook(len(self.log), lease, function, arguments)
        started = time.monotonic_ns()
        result = self.service.invoke_lease(lease, function, arguments)
        self.log.append({'mode': 'buffer', 'native_calls': 1,
                         'wall_ns': time.monotonic_ns()-started,
                         'result': result})
        return result

    @admission_errors
    def scalar_batch(self, lease, arguments):
        """Bounded prototype extension preserving invoke_lease's actual gates.

        This is not an advertised MCP endpoint. It executes all <=1024 scalar
        calls in one disposable native child and retains the complete report.
        Installed profiles, public ABI and context budgets cannot be enlarged.
        """
        from hepta.hia_agent_buffers import validate_arguments
        from hepta.hia_agent_runner import run_native_batch
        from hepta.hia_agent_store import reject, uint64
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
        runner = service._run_selfhost_execution if service._checked_execution() else run_native_batch
        selected = ({'execution_inputs': service._execution_inputs(lease['artifact'], metadata['context'])}
                    if service._checked_execution() else {})
        if self.page_hook:
            self.page_hook(len(self.log), lease, SCALAR, arguments)
        started = time.monotonic_ns()
        result = runner(data, metadata['signatures'],
                        [{'function': SCALAR, 'arguments': x} for x in arguments],
                        timeout_ms=context['budget']['max_native_wall_ms'],
                        memory_bytes=uint64(context['budget']['max_memory_bytes'], 'max_memory_bytes'),
                        **selected)
        elapsed = time.monotonic_ns()-started
        receipt = service.store.json({'schema': 'hepta.wsp.scalar-page-receipt.v1',
            'lease': lease, 'arguments': arguments, 'result': result,
            'prototype_host_extension': True,
            'budget_scope': 'one bounded disposable process; all calls share existing context cap'},
            'wsp-scalar-page-receipt')
        report = result.get('report') or {}
        self.log.append({'mode': 'scalar', 'native_calls': report.get('measured_calls'),
                         'planned_calls': len(arguments), 'wall_ns': elapsed,
                         'receipt': receipt, 'status': result.get('status')})
        if result.get('termination_confirmed') is not True or result.get('status') != 'returned':
            raise RuntimeError('scalar batch has no confirmed complete native return')
        observations = report.get('observations')
        if (report.get('complete') is not True or report.get('completed_cases') != len(arguments)
                or type(observations) is not list or len(observations) != len(arguments)):
            raise RuntimeError('scalar batch omitted a retained case')
        values = []
        for row in observations:
            if row.get('status') != 'returned' or type(row.get('values')) is not list or len(row['values']) != 1:
                raise RuntimeError('scalar batch has a missing or trapped word result')
            value = row['values'][0]
            if type(value) is not int or not 0 <= value < 1 << 64:
                raise RuntimeError('scalar batch returned noncanonical word')
            values.append(value)
        return {'values': values, 'artifact': lease['artifact'], 'generation': lease['generation'],
                'termination_confirmed': True, 'receipt': receipt,
                'native_calls': report.get('measured_calls'), 'wall_ns': elapsed}
