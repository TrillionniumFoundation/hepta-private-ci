"""HIA slot-result validation and JSON over one original native snapshot.

This bridge only transports bytes and checks their original owner. The selected
HIA program owns snapshot checks, receipt correspondence, hashing and output.
SQLite, the request journal and loading remain their existing hosted owners.
"""
from __future__ import annotations

import ctypes
import json
import os

from .hia_agent_store import AgentRejected, wire
from .hia_agent_journal_native import buffer_sizes
from .hia_json_preflight_native import NativeHiaJsonImage, _installed_json_image, _source_resource_path
from .hia_slot_ledger_native import NativeSlotSnapshot

SOURCE = _source_resource_path('examples/hia_bootstrap/slot_status_result.hepta')
SCHEMA = 'hepta.hia.slot-result-native.v1'
SELECTOR = 'HEPTA_HIA_SLOT_RESULT_MANIFEST'
LEDGER_SELECTOR = 'HEPTA_HIA_SLOT_LEDGER_MANIFEST'
MAX_BYTES = 8 << 20
ERRORS = {
    4294967240: ('E_HIA_FIELDS', 'slot observation has missing or unknown fields'),
    4294967241: ('E_HIA_SLOT_STATUS', 'slot observation binding or authority marker differs'),
    4294967242: ('E_HIA_SLOT_STATUS', 'an existing slot lacks its active version or context'),
    4294967243: ('E_HIA_FIELDS', 'observed slot version has missing or unknown fields'),
    4294967244: ('E_HIA_RANGE', 'observed generation must be a canonical u64 decimal string'),
    4294967245: ('E_HIA_RANGE', 'observed epoch must be a canonical u64 decimal string'),
    4294967246: ('E_HIA_RANGE', 'observed lease count must be a u64 integer'),
    4294967247: ('E_HIA_RANGE', 'observed lease count must be a canonical u64 decimal string'),
    4294967248: ('E_HIA_SLOT_NATIVE_CUSTODY', 'slot result does not match its actual native receipt'),
    4294967249: ('E_HIA_SLOT_RESULT_INPUT', 'slot result input or native identity is invalid'),
}


def _custody(message):
    raise AgentRejected('E_HIA_SLOT_NATIVE_CUSTODY', message, retry_action='stop')


def selected_slot_result():
    selected = os.environ.get(SELECTOR)
    if selected is None:
        return None
    if not selected:
        raise ValueError('native slot result selector must not be empty')
    if not os.environ.get(LEDGER_SELECTOR):
        raise ValueError('native slot result requires its native ledger helper')
    return _installed_json_image(selected, SOURCE, SCHEMA, NativeSlotResult)


class NativeSlotResult(NativeHiaJsonImage):
    def _run(self, raw):
        if type(raw) is not bytes or len(raw) > MAX_BYTES:
            raise ValueError('native slot result requires immutable input within 8 MiB')
        output_size, scratch_size = buffer_sizes(len(raw))
        canary = bytes(range(64))
        source = ctypes.create_string_buffer(raw + canary)
        output = ctypes.create_string_buffer(output_size + len(canary))
        scratch = ctypes.create_string_buffer(scratch_size + len(canary))
        ctypes.memmove(ctypes.addressof(output) + output_size, canary, len(canary))
        ctypes.memmove(ctypes.addressof(scratch) + scratch_size, canary, len(canary))
        returned = self._checked_default_entry(source, len(raw), output, output_size, scratch, scratch_size)
        if (ctypes.string_at(source, len(raw) + len(canary)) != raw + canary
                or ctypes.string_at(ctypes.addressof(output) + output_size, len(canary)) != canary
                or ctypes.string_at(ctypes.addressof(scratch) + scratch_size, len(canary)) != canary):
            _custody('native slot result changed an input or crossed its buffer extent')
        # The ABI returns a full uint64; high bits must never be truncated.
        if type(returned) is not int or not 0 <= returned <= 0xffffffff:
            _custody('native slot result returned an invalid full-width value')
        if returned in ERRORS:
            code, message = ERRORS[returned]
            raise AgentRejected(code, message)
        if not 0 < returned <= output_size:
            _custody('native slot result refused its declared byte protocol')
        result = bytes(output.raw[:returned])
        try:
            value = json.loads(result)
            canonical = json.dumps(value, sort_keys=True, separators=(',', ':'),
                                   ensure_ascii=False, allow_nan=False).encode('utf-8')
        except (ValueError, TypeError, UnicodeError) as error:
            raise RuntimeError('native slot result returned invalid JSON transport') from error
        if type(value) is not dict or canonical != result:
            _custody('native slot result returned noncanonical JSON transport')
        return value

    def render(self, service, arguments, observed):
        self._observation_identity()
        original = type(observed) is NativeSlotSnapshot
        ledger = getattr(service, '_slot_ledger', None)
        if original:
            if (ledger is not observed.owner or ledger is None
                    or ledger.store is not service.store
                    or service.store.db is not observed.connection
                    or type(observed.receipt) is not bytes):
                _custody('slot result requires its original ledger and SQLite connection')
            ledger_image = ledger.image
            identity = ledger_image._observation_identity()
            snapshot, present, provenance = observed
            provenance = dict(provenance)
            receipt = observed.receipt
        else:
            # Preserve original malformed-observation diagnostics. This foreign
            # fixture can only reject; it has no original native receipt.
            if type(observed) is not tuple or len(observed) != 3:
                _custody('slot result has no original native observation')
            snapshot, present, provenance = observed
            identity = {key: '0' * 64 for key in (
                'manifest_sha256', 'source_sha256', 'image_sha256')}
            receipt = b''
        raw = wire({'arguments': arguments, 'snapshot': snapshot, 'present': present,
                    'ledger_receipt': receipt.hex(), 'ledger_identity': identity,
                    'catalog_sha256': service.catalog_sha256})
        result = self._run(raw)
        if (not original or service._slot_ledger is not ledger
                or ledger.store is not service.store
                or service.store.db is not observed.connection
                or ledger.image is not ledger_image
                or ledger_image._observation_identity() != identity):
            _custody('slot result lost its original native observation owner')
        observation = result.get('native_observation')
        if (type(observation) is not dict
                or observation.get('slot_ledger') != provenance):
            _custody('slot result differs from its captured native receipt identity')
        return result
