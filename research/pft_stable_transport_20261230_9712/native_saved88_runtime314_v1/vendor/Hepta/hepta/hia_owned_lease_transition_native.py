"""Selected HIA decisions on the ordinary managed-lease transaction.

The original connection owns durability. The bridge captures bounded rows and
binds textual references; HIA decides whether the proposed change can commit.
A native refusal never selects a reference decision path.
"""
from __future__ import annotations

import ctypes
from dataclasses import dataclass
import json
import os
import struct

from .hia_agent_store import decode_data, reject
from .hia_json_preflight_native import NativeHiaJsonImage, _installed_json_image, _source_resource_path

SOURCE = _source_resource_path('examples/hia_bootstrap/owned_lease_transition.hepta')
SCHEMA = 'hepta.hia.owned-lease-transition-native.v1'
SELECTOR = 'HEPTA_HIA_OWNED_LEASE_TRANSITION_MANIFEST'
MAGIC = b'HIAOWN01'
MAX_ROWS, MAX_BYTES = 256, 1 << 20
TABLES = ('hia_owned_lease_owners_v1', 'hia_owned_leases_v1', 'hia_owned_lease_calls_v1')
FIELDS = (
    ('owner', 'binding', 'state'),
    ('owner', 'request_id', 'request', 'lease_id', 'lease', 'state', 'release_result', 'acquired_ns', 'released_ns'),
    ('owner', 'request_id', 'acquire_request_id', 'request', 'state', 'result', 'started_ns', 'completed_ns'),
)
OPERATIONS = ('initialize', 'open', 'unmanaged', 'acquire', 'invoke', 'complete', 'release', 'closing', 'closed')


def _refuse(message):
    reject('E_HIA_OWNED_LEASE_TRANSITION', message, retry_action='inspect_owner_request')


def _words(*values):
    return struct.pack('<' + 'Q' * len(values), *values)


def _text(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                     allow_nan=False).encode('ascii')
    if len(raw) > MAX_BYTES:
        _refuse('managed lease projection exceeds its native byte bound')
    return raw


@dataclass(frozen=True)
class LeaseSnapshot:
    packet: bytes
    official: tuple
    managed: frozenset


def snapshot(connection):
    """Read the rows inside the original, already acquired transaction."""
    if not connection.in_transaction:
        _refuse('native transition observation requires the original transaction')
    present = {row[0] for row in connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name IN (?,?,?)", TABLES)}
    if present and present != set(TABLES):
        _refuse('managed lease projection has a partial schema')
    official = [dict(row) for row in connection.execute(
        'SELECT id,slot,generation,artifact,active FROM leases ORDER BY rowid LIMIT 257')]
    groups = [[], [], [], []]
    if len(official) > MAX_ROWS:
        _refuse('native managed lease profile permits at most 256 official leases')
    ids = {}
    for ordinal, row in enumerate(official, 1):
        if (any(type(row[key]) is not str for key in ('id', 'slot', 'generation', 'artifact'))
                or type(row['active']) is not int or row['active'] not in (0, 1)
                or row['id'] in ids):
            _refuse('invalid ordinary lease identity in native projection')
        ids[row['id']] = (ordinal, row)
        groups[0].append((1, 0, 0, _text([row[k] for k in ('id', 'slot', 'generation', 'artifact')]), b''))
    rows = []
    for table, fields in zip(TABLES, FIELDS):
        selected = ([dict(row) for row in connection.execute(
            'SELECT ' + ','.join(fields) + ' FROM ' + table + ' ORDER BY rowid LIMIT 257')]
            if present else [])
        if len(selected) > MAX_ROWS:
            _refuse('native managed lease profile permits at most 256 rows per group')
        nullable = {'result', 'completed_ns', 'release_result', 'released_ns'}
        for row in selected:
            if any(type(value) is not str and not (key in nullable and value is None)
                   for key, value in row.items()):
                _refuse('managed lease row has an invalid field type')
        rows.append(selected)

    def fields(row, names):
        return _text([row[name] for name in names.split()])

    owners, leases = {}, {}
    for ordinal, row in enumerate(rows[0], 1):
        if row['owner'] in owners or row['state'] not in ('open', 'closing', 'closed'):
            _refuse('invalid managed owner identity')
        owners[row['owner']] = ordinal
        groups[1].append((('open', 'closing', 'closed').index(row['state']) + 1, 0, 0,
                          fields(row, 'owner binding'), b''))
    managed = set()
    for ordinal, row in enumerate(rows[1], 1):
        key = (row['owner'], row['request_id'])
        if (key in leases or row['lease_id'] in managed or row['owner'] not in owners
                or row['lease_id'] not in ids or row['state'] not in ('active', 'released')):
            _refuse('managed lease reference is missing or duplicated')
        active = row['state'] == 'active'
        if (row['release_result'] is None) != active or (row['released_ns'] is None) != active:
            _refuse('managed release lacks its complete terminal receipt')
        link, actual = ids[row['lease_id']]
        lease = decode_data(row['lease'])
        expected = {'id': actual['id'], 'slot': actual['slot'], 'generation': actual['generation'],
                    'artifact': decode_data(actual['artifact'])}
        if lease != expected or actual['active'] != int(active):
            _refuse('managed lease differs from the original ordinary lease row')
        if not active:
            receipt = decode_data(row['release_result'])
            if (type(receipt) is not dict or receipt.get('released') is not True
                    or receipt.get('generation') != actual['generation']):
                _refuse('managed release receipt differs from its generation')
        leases[key] = (ordinal, lease)
        managed.add(row['lease_id'])
        groups[2].append((1 if active else 2, owners[row['owner']], link,
            fields(row, 'owner request_id request lease_id lease acquired_ns'),
            b'' if active else fields(row, 'release_result released_ns')))
    call_ids = set()
    for row in rows[2]:
        key, call = (row['owner'], row['acquire_request_id']), (row['owner'], row['request_id'])
        if key not in leases or call in call_ids or row['state'] not in ('pending', 'complete'):
            _refuse('managed invocation reference is missing or duplicated')
        pending = row['state'] == 'pending'
        if (row['result'] is None) != pending or (row['completed_ns'] is None) != pending:
            _refuse('managed invocation lacks its complete terminal receipt')
        parent, lease = leases[key]
        if not pending:
            result = decode_data(row['result'])
            if (type(result) is not dict or result.get('termination_confirmed') is not True
                    or result.get('generation') != lease['generation'] or result.get('artifact') != lease['artifact']):
                _refuse('managed invocation receipt differs from its retained lease')
        call_ids.add(call)
        groups[3].append((1 if pending else 2, parent, 0,
            fields(row, 'owner request_id acquire_request_id request started_ns'),
            b'' if pending else fields(row, 'result completed_ns')))
    header = bytearray(_words(int(bool(present)), *(len(group) for group in groups)))
    payload = bytearray()
    for group in groups:
        for state, parent, link, immutable, receipt in group:
            if len(header) + len(payload) + 40 + len(immutable) + len(receipt) > MAX_BYTES:
                _refuse('managed lease projection exceeds its native byte bound')
            header.extend(_words(state, parent, link, len(immutable), len(receipt)))
            payload.extend(immutable)
            payload.extend(receipt)
    return LeaseSnapshot(bytes(header + payload),
                         tuple((row['id'], row['active']) for row in official), frozenset(managed))


class NativeOwnedLeaseTransition(NativeHiaJsonImage):
    def __init__(self, image, expected_sha256):
        if type(image) is bytes and image.startswith(b'\x7fELF'):
            raise ValueError('native lease transition requires flat code, not an ELF container')
        super().__init__(image, expected_sha256)

    def decide(self, packet):
        if type(packet) is not bytes or len(packet) > MAX_BYTES:
            _refuse('native lease transition requires immutable input within 1 MiB')
        canary = bytes(range(64))
        source = ctypes.create_string_buffer(packet + canary)
        output = ctypes.create_string_buffer(8 + len(canary))
        scratch = ctypes.create_string_buffer(len(canary))
        ctypes.memmove(ctypes.addressof(output) + 8, canary, len(canary))
        ctypes.memmove(scratch, canary, len(canary))
        returned = self._checked_default_entry(source, len(packet), output, 8, scratch, 0)
        if (ctypes.string_at(source, len(packet) + len(canary)) != packet + canary
                or ctypes.string_at(ctypes.addressof(output) + 8, len(canary)) != canary
                or scratch.raw != canary):
            _refuse('native lease transition changed an input or crossed a buffer extent')
        if type(returned) is not int or returned != 8:
            _refuse('HIA refused the proposed managed lease transition')
        opcode, = struct.unpack('<Q', output.raw[:8])
        if not 1 <= opcode <= len(OPERATIONS):
            _refuse('native lease transition returned an unknown operation')
        return opcode

    def verify(self, before, after, allowed):
        for (old_id, old_active), (new_id, new_active) in zip(before.official, after.official):
            if (old_id == new_id and old_active != new_active
                    and (old_id not in before.managed or old_id not in after.managed)):
                _refuse('managed transaction changed an unrelated ordinary lease')
        if before == after:
            return None
        packet = MAGIC + _words(16 + len(before.packet)) + before.packet + after.packet
        opcode = self.decide(packet)
        if opcode not in allowed:
            _refuse('native lease transition differs from the requested operation')
        return OPERATIONS[opcode - 1]


def selected_owned_lease_transition():
    selected = os.environ.get(SELECTOR)
    if selected is None:
        return None
    if not selected:
        raise ValueError('native owned lease transition selector must not be empty')
    return _installed_json_image(selected, SOURCE, SCHEMA, NativeOwnedLeaseTransition)


from .hia_loaded_source import register_loaded_module as _register_loaded_source
_register_loaded_source(__name__)
