"""Explicit function-shape result prototype; never whole-Core authority.

The HIA producer chooses a reason and the original exception fields at its
actual refusal point.  This module validates one private invocation's binary
record and decodes its selected UTF-8 spans.  It does not parse submitted JSON,
resolve a name, traverse a CFG, or call the reference verifier for diagnostics.
The unchanged default selectors and old status-only images do not import this
prototype.  Native qualification is separate from source/VM qualification.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import struct

PROTOCOL = 'hepta.hia.core-admission-result.v1'
IMAGE_SCHEMA = 'hepta.hia.core-admission-result-function-shape-native.v1'
SCOPE = 'function-shape'
MAGIC = 0x3152534143494148
VERSION = 1
SCOPE_ID = 1
WORDS = 40
TRAILER_BYTES = WORDS * 8
MAX_BYTES = 8 << 20
MAX_NODES = 262144
MAX_DEPTH = 64
MAX_BLOCKS = 4096
ARENA_MAGIC = 5208772604367785521
NONE = (1 << 64) - 1
ABI = 0xfffffffd

# IDs are a closed versioned vocabulary, not a host classifier.  The HIA
# producer emits these IDs at the original branches.  Names are complete
# admitted identifiers (at most 128 ASCII bytes); no diagnostic is truncated.
REASONS = {
    'BYTE_LIMIT': 2, 'STRUCTURAL_LIMIT': 3, 'JSON_SYNTAX': 4,
    'JSON_DUPLICATE': 5,
    'FUNCTION_FIELDS': 10, 'FUNCTION_IDENTIFIER': 11, 'FUNCTION_RUNTIME': 12,
    'PARAMETER_LIST': 20, 'PARAMETER_FIELDS': 21, 'PARAMETER_IDENTIFIER': 22,
    'PARAMETER_TYPE': 23, 'PARAMETER_DUPLICATE': 24,
    'RETURNS_LIST': 30, 'RETURN_TYPE': 31, 'RETURN_LOAN_VERSION': 32,
    'LOAN_ARITY': 33, 'NONLOAN_ORIGIN': 34, 'LOAN_ORIGIN_PERMISSION': 35,
    'EFFECTS': 40, 'ENTRY_IDENTIFIER': 41, 'BLOCK_INVENTORY': 42,
    'BLOCK_FIELDS': 50, 'BLOCK_IDENTIFIER': 51, 'BLOCK_DUPLICATE': 52,
    'OPS_LIST': 53, 'INSTRUCTION_FIELDS': 54, 'OPCODE_TEXT': 55,
    'VALUE_LIST': 56, 'VALUE_IDENTIFIER': 57, 'INSTRUCTION_ATTRS': 58,
    'SSA_DUPLICATE': 59, 'TERM_MISSING': 60, 'TERM_UNKNOWN': 61,
    'TERM_FIELDS': 62, 'JUMP_IDENTIFIER': 63, 'BRANCH_IDENTIFIER': 64,
    'EDGE_FIELDS': 65, 'EDGE_IDENTIFIER': 66, 'TRAP_CODE': 68,
    'ENTRY_SIGNATURE': 70, 'CFG_TARGET_MISSING': 71, 'CFG_ENTRY_EDGE': 72,
    'CFG_ARITY': 73, 'UNREACHABLE': 74, 'CHAIN_VERSION': 75,
}
REASON_NAMES = {value: key for key, value in REASONS.items()}
FORMAT, NAME, TYPE, LOAN, EFFECT, CFG, SSA = range(0xfffffffb, 0xfffffff4, -1)
STATUS_CODE = {FORMAT: 'E_HIA_FORMAT', NAME: 'E_HIA_NAME', TYPE: 'E_HIA_TYPE',
               LOAN: 'E_HIA_LOAN', EFFECT: 'E_HIA_EFFECT', CFG: 'E_HIA_CFG',
               SSA: 'E_HIA_SSA', 0xffffffff: 'E_HIA_FORMAT',
               0xfffffffe: 'E_HIA_LIMIT', 0xfffffffc: 'E_HIA_FORMAT'}
REASON_STATUS = {
    2: 0xfffffffe, 3: 0xfffffffe, 4: 0xffffffff, 5: 0xfffffffc,
    10: FORMAT, 11: NAME, 12: NAME, 20: FORMAT, 21: FORMAT, 22: NAME,
    23: TYPE, 24: SSA, 30: TYPE, 31: TYPE, 32: LOAN, 33: LOAN,
    34: LOAN, 35: LOAN, 40: EFFECT, 41: NAME, 42: CFG,
    50: FORMAT, 51: NAME, 52: CFG, 53: FORMAT, 54: FORMAT, 55: FORMAT,
    56: FORMAT, 57: NAME, 58: FORMAT, 59: SSA, 60: CFG, 61: CFG,
    62: FORMAT, 63: NAME, 64: NAME, 65: FORMAT, 66: NAME, 68: CFG,
    70: CFG, 71: CFG, 72: CFG, 73: CFG, 74: CFG, 75: TYPE,
}
WHERE = {1: 'function parameters', 2: 'block parameters',
         3: 'instruction outputs', 4: 'instruction arguments',
         5: 'edge arguments', 6: 'return values'}
TERM_FIELDS = {1: ('ret', 'op, values'), 2: ('jump', 'args, op, target'),
               3: ('branch', 'cond, else, op, then'), 4: ('trap', 'code, op')}
LITERAL_MESSAGES = {
    2: 'program exceeds byte budget',
    3: 'program exceeds structural budget before JSON allocation',
    4: 'invalid/deep UTF-8 JSON', 5: 'invalid/deep UTF-8 JSON',
    11: 'function: invalid/reserved ASCII identifier',
    12: 'function collides with native runtime symbol',
    23: 'type is outside the closed primitive profile',
    30: 'returns must be a list', 31: 'type is outside the closed primitive profile',
    32: 'call loans require the v8 parameter-return contract',
    33: 'return_loans must match the return arity',
    34: 'nonloan result requires a null return_loans entry',
    35: 'borrowed result must name an input loan with sufficient permission',
    40: 'unknown/duplicate function effect',
    41: 'entry: invalid/reserved ASCII identifier', 42: 'invalid block inventory',
    50: 'block: expected exactly id, ops, params, term',
    51: 'block id: invalid/reserved ASCII identifier', 52: 'duplicate block',
    53: 'block operations must be a list',
    54: 'instruction: expected exactly args, attrs, op, out',
    55: 'opcode must be text', 58: 'instruction attributes must be an object',
    60: 'missing terminator', 61: 'unknown terminator',
    63: 'edge target: invalid/reserved ASCII identifier',
    64: 'branch condition: invalid/reserved ASCII identifier',
    65: 'CFG edge: expected exactly args, target',
    66: 'edge target: invalid/reserved ASCII identifier', 68: 'unknown trap code',
    70: 'entry parameters must equal the function signature',
    71: 'jump to missing block',
    72: 'entry cannot have incoming CFG edges; use a loop header',
    73: 'edge arity differs from block parameters',
    74: 'unreachable blocks are not admitted',
    75: 'recursive chain types require HIA program v7',
}


class ResultProtocolError(RuntimeError):
    """Malformed or unbound result: never converted into a language refusal."""


@dataclass(frozen=True, slots=True)
class InvocationBinding:
    input_bytes: int
    input_sha256: str
    flags: int
    challenge: bytes
    source_sha256: str
    image_sha256: str | None
    execution: str

    def __post_init__(self):
        hashes = (self.input_sha256, self.source_sha256)
        if self.execution == 'native':
            hashes += (self.image_sha256,)
        elif self.execution != 'core-vm' or self.image_sha256 is not None:
            raise ResultProtocolError('invalid result execution binding')
        if (type(self.input_bytes) is not int or self.input_bytes < 0
                or type(self.flags) is not int or not 0 <= self.flags <= 3
                or type(self.challenge) is not bytes or len(self.challenge) != 16
                or any(type(v) is not str or len(v) != 64
                       or any(c not in '0123456789abcdef' for c in v) for v in hashes)):
            raise ResultProtocolError('invalid result invocation binding')


@dataclass(frozen=True, slots=True)
class FunctionShapeDiagnostic:
    """Facts for one declaration check.  This is not an execution permission."""
    binding: InvocationBinding
    status: int
    reason: str | None
    code: str | None
    message: str | None
    location: tuple[tuple[str, str | int], ...] | None
    related_values: tuple[str, ...]
    message_parameters: tuple[tuple[str, str | int], ...]
    json_reason: int | None = None

    @property
    def declaration_accepted(self):
        return self.status == 0

    def exception(self):
        if self.status == 0:
            return None
        from .hia_program import HIAProgramRejected
        return HIAProgramRejected(self.message, self.code,
                                  location=None if self.location is None else dict(self.location),
                                  related_values=self.related_values)

    def raise_if_rejected(self):
        error = self.exception()
        if error is not None:
            raise error


def _protocol(condition, message):
    if not condition:
        raise ResultProtocolError(message)


def decode_result(packet: bytes, arena: bytes, returned: int, binding: InvocationBinding):
    """Validate a private result, then project only the HIA-selected fields.

    packet/arena belong to the same completed call.  The caller owns the exact
    input bytes and captures source/image identity before entry.  The challenge
    is an invocation tag, not a proof that arbitrary executable code is honest.
    No returned record is accepted as a later verification or adoption token.
    """
    _protocol(type(packet) is bytes and len(packet) == TRAILER_BYTES
              and type(arena) is bytes and type(returned) is int,
              'invalid result buffers')
    _protocol(type(binding) is InvocationBinding, 'exact invocation binding required')
    values = struct.unpack('<' + 'Q' * WORDS, packet)
    nonce = struct.unpack('<QQ', binding.challenge)
    _protocol(values[:2] == nonce and values[9:11] == nonce, 'result invocation tag mismatch')
    _protocol(values[2:5] == (MAGIC, VERSION, SCOPE_ID), 'unsupported result version/scope')
    _protocol(values[5] == returned and values[7:9] == (binding.input_bytes, binding.flags),
              'result status/input/features mismatch')
    _protocol(not any(values[33:]), 'nonzero result reserved fields')
    _protocol(returned != ABI, 'HIA result scratch/ABI refusal')
    reason, location_kind, where, aux = values[6], values[11], values[18], values[24]
    if returned == 0:
        _protocol(reason == 0 and not any(values[11:25]), 'nonempty successful result')
        return FunctionShapeDiagnostic(binding, 0, None, None, None, None, (), ())
    _protocol(reason in REASON_STATUS and REASON_STATUS[reason] == returned,
              'unknown or inconsistent native diagnostic reason')
    expected_location = {24: 2, 52: 1, 59: 3, 71: 4, 72: 4, 73: 4}.get(reason, 0)
    _protocol(location_kind == expected_location, 'native diagnostic location shape mismatch')
    parameter_reasons = {20, 21, 22, 23, 24}
    if reason in parameter_reasons:
        _protocol(where in (1, 2, 3), 'invalid native parameter context')
    elif reason in (56, 57):
        _protocol(where in (4, 5, 6), 'invalid native value-list context')
    else:
        _protocol(where == 0, 'unexpected native message context')
    if reason == 10:
        _protocol(aux in (0, 1), 'invalid function field-set parameter')
    elif reason == 62:
        _protocol(aux in TERM_FIELDS, 'invalid terminator field-set parameter')
    elif reason == 4:
        from .hia_json_preflight_native import SYNTAX_REASONS
        _protocol(aux in SYNTAX_REASONS, 'invalid native JSON syntax reason')
    else:
        _protocol(aux == 0, 'unexpected native message parameter')

    def text(start, length, required):
        if not required:
            _protocol((start, length) == (0, 0), 'unexpected native text span')
            return None
        _protocol(len(arena) >= 64, 'missing diagnostic value arena')
        magic, nodes, base, used, end, source_bytes, version, reserved = struct.unpack_from('<8Q', arena)
        _protocol(magic == ARENA_MAGIC and 1 <= nodes <= MAX_NODES
                  and base == 64 + nodes * 56 and used == end
                  and base <= used <= len(arena) and source_bytes == binding.input_bytes
                  and version == 1 and reserved == 0,
                  'invalid diagnostic value-arena header')
        _protocol(1 <= length <= 128 and base <= start <= used
                  and length <= used - start, 'diagnostic text span is out of bounds')
        try:
            return arena[start:start + length].decode('ascii')
        except UnicodeError as error:
            raise ResultProtocolError('diagnostic identifier span is not ASCII') from error

    function = text(*values[12:14], location_kind != 0)
    block = text(*values[14:16], location_kind in (1, 3, 4) or location_kind == 2 and where != 1)
    value = text(*values[16:18], location_kind in (2, 3))
    block_index, operation, definition, previous_definition, previous_block = values[19:24]
    related = ()
    location = None
    if location_kind == 0:
        _protocol(not any(values[19:24]), 'unexpected native source position')
    elif location_kind == 1:
        _protocol(0 <= previous_block < block_index < MAX_BLOCKS
                  and operation == definition == previous_definition == 0,
                  'invalid duplicate-block positions')
        location = {'function': function, 'block': block, 'kind': 'duplicate_block',
                    'block_index': block_index, 'previous_block_index': previous_block}
    elif location_kind == 2:
        _protocol(0 <= previous_definition < definition < MAX_NODES and previous_block == 0,
                  'invalid duplicate-definition positions')
        if where == 1:
            _protocol(block_index == operation == 0, 'unexpected function-parameter position')
            path = '/params'
            location = {'function': function}
        else:
            _protocol(block_index < MAX_BLOCKS and operation < MAX_NODES,
                      'invalid block/output definition position')
            _protocol(where == 3 or operation == 0, 'unexpected block-parameter operation')
            path = '/blocks/' + str(block_index)
            path += '/params' if where == 2 else '/ops/' + str(operation) + '/out'
            location = {'function': function, 'block': block}
        location.update(definition_list=path, kind='duplicate_definition', value=value,
                        definition_index=definition, previous_definition_index=previous_definition)
        related = (value,)
    else:
        _protocol(not any(values[19:24]), 'unexpected SSA/terminator position')
        location = {'function': function, 'block': block}
        if location_kind == 3:
            location.update(value=value, kind='duplicate_definition')
            related = (value,)
        else:
            location['kind'] = 'terminator'

    parameters = ()
    if reason in LITERAL_MESSAGES:
        message = LITERAL_MESSAGES[reason]
    elif reason == 10:
        fields = 'blocks, effects, entry, name, params, '
        fields += 'return_loans, returns' if aux else 'returns'
        parameters = (('fields', fields),)
        message = 'function: expected exactly ' + fields
    elif reason in (20, 21, 22, 24, 56, 57):
        context = WHERE[where]
        parameters = (('where', context),)
        suffix = {20: 'expected parameter list', 21: 'expected exactly name, type',
                  22: 'invalid/reserved ASCII identifier', 56: 'expected value list',
                  57: 'invalid/reserved ASCII identifier'}.get(reason)
        if reason == 24:
            suffix = 'duplicate parameter ' + value
            parameters += (('name', value),)
        message = context + ': ' + suffix
    elif reason == 59:
        parameters = (('name', value),)
        message = 'SSA value ' + value + ' is defined more than once'
    elif reason == 62:
        op, fields = TERM_FIELDS[aux]
        parameters = (('terminator', op), ('fields', fields))
        message = op + ': expected exactly ' + fields
    else:
        raise ResultProtocolError('native diagnostic has no versioned renderer')
    return FunctionShapeDiagnostic(binding, returned, REASON_NAMES[reason], STATUS_CODE[returned],
                                   message, None if location is None else tuple(location.items()),
                                   related, parameters, aux if reason == 4 else None)


def scratch_sizes(size):
    from .hia_function_shape_native import scratch_sizes as original_sizes
    state, arena = original_sizes(size)
    return state + TRAILER_BYTES, arena


def source_path():
    from .hia_json_preflight_native import _source_resource_path
    return _source_resource_path('examples/hia_bootstrap/core_admission_result.hepta')


def native_image_type():
    """Create the explicit image class lazily; importing this file maps no code."""
    from .hia_json_preflight_native import NativeHiaJsonImage

    class NativeFunctionShapeResult(NativeHiaJsonImage):
        def diagnose(self, wire, *, recursive_chain=False, parameter_loan_returns=False):
            if (type(wire) is not bytes or type(recursive_chain) is not bool
                    or type(parameter_loan_returns) is not bool):
                raise TypeError('exact bytes and explicit boolean schema features required')
            if len(wire) > MAX_BYTES:
                raise ValueError('outside explicit function-shape result byte profile')
            identity = self._observation_identity()
            import ctypes
            import secrets
            flags = int(recursive_chain) + 2 * int(parameter_loan_returns)
            binding = InvocationBinding(len(wire), sha256(wire).hexdigest(), flags,
                                        secrets.token_bytes(16), identity['source_sha256'],
                                        identity['image_sha256'], 'native')
            state_size, arena_size = scratch_sizes(len(wire))
            source = ctypes.create_string_buffer(wire, max(1, len(wire)))
            state = ctypes.create_string_buffer(state_size)
            arena = ctypes.create_string_buffer(arena_size)
            state[state_size - TRAILER_BYTES:state_size - TRAILER_BYTES + 16] = binding.challenge
            struct.pack_into('<Q', arena, 40, flags)
            returned = self._entry(source, len(wire), state, state_size, arena, arena_size)
            return decode_result(state.raw[-TRAILER_BYTES:], arena.raw, returned, binding)

    return NativeFunctionShapeResult


NativeFunctionShapeResult = native_image_type()


class FunctionShapeResultSelection:
    """Explicit same-call manifest/source/image custody, never a default selector."""
    def __init__(self, path, expected_sha256):
        from .hia_native_helpers import _read, _path, _decode, _digest
        from .hia_native_helpers import MAX_MANIFEST_BYTES, MAX_SOURCE_BYTES, MAX_IMAGE_BYTES
        from .hia_json_preflight_native import _installed_json_image
        if not _digest(expected_sha256):
            raise ValueError('exact function-shape result manifest SHA256 required')
        manifest = _read(_path(path), MAX_MANIFEST_BYTES)
        if sha256(manifest.raw).hexdigest() != expected_sha256:
            raise ValueError('function-shape result manifest identity mismatch')
        value = _decode(manifest.raw)
        if (type(value) is not dict or set(value) != {
                'schema', 'source_sha256', 'image_path', 'image_sha256', 'compiler_sha256'}
                or value['schema'] != IMAGE_SCHEMA
                or any(not _digest(value[k]) for k in
                       ('source_sha256', 'image_sha256', 'compiler_sha256'))):
            raise ValueError('invalid function-shape result manifest')
        source = _read(source_path(), MAX_SOURCE_BYTES)
        image = _read(_path(value['image_path'], manifest.path.parent), MAX_IMAGE_BYTES)
        if (sha256(source.raw).hexdigest() != value['source_sha256']
                or sha256(image.raw).hexdigest() != value['image_sha256']):
            raise ValueError('function-shape result source/image mismatch')
        self._snapshots = ((manifest, MAX_MANIFEST_BYTES), (source, MAX_SOURCE_BYTES),
                           (image, MAX_IMAGE_BYTES))
        self.identity = tuple(sorted(value.items())) + (('manifest_sha256', expected_sha256),)
        self.image = _installed_json_image(str(manifest.path), source_path(), IMAGE_SCHEMA,
                                           NativeFunctionShapeResult)
        if (type(self.image) is not NativeFunctionShapeResult
                or self.image.image_sha256 != value['image_sha256']
                or self.image.admitted_source_sha256 != value['source_sha256']
                or self.image.admitted_manifest_sha256 != expected_sha256):
            raise ValueError('function-shape result loaded identity mismatch')
        self.check()

    def check(self):
        from .hia_native_helpers import _read
        for before, limit in self._snapshots:
            if _read(before.path, limit) != before:
                raise ValueError('function-shape result selected file changed')

    def diagnose(self, wire, **features):
        self.check()
        try:
            result = self.image.diagnose(wire, **features)
        finally:
            self.check()
        return result
