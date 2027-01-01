"""Explicit primitive-program structure diagnostics; no body/execution authority.

The HIA producer selects every refusal and location.  The envelope embeds an
unmodified function-result record. Its schema-derived flags are native context,
not caller feature selection or a standalone function-input receipt. The outer
invocation binds the whole-program bytes, source, image and same-call tag. This
consumer never parses submitted JSON or calls host diagnostic policy.
"""
from __future__ import annotations
from dataclasses import dataclass
from hashlib import sha256
import struct
from . import hia_core_admission_result as function_result

PROTOCOL = function_result.PROTOCOL
IMAGE_SCHEMA = 'hepta.hia.core-admission-result-program-structure-native.v1'
SCOPE = 'program-structure'
MAGIC = function_result.MAGIC
VERSION = 1
SCOPE_ID = 2
OUTER_WORDS = 24
OUTER_BYTES = OUTER_WORDS * 8
TRAILER_BYTES = OUTER_BYTES + function_result.TRAILER_BYTES
MAX_BYTES = function_result.MAX_BYTES
MAX_NODES = function_result.MAX_NODES
MAX_DEPTH = function_result.MAX_DEPTH
MAX_BLOCKS = function_result.MAX_BLOCKS
MAX_FUNCTIONS = 1024
ABI = function_result.ABI
InvocationBinding = function_result.InvocationBinding
ResultProtocolError = function_result.ResultProtocolError
_protocol = function_result._protocol
REASONS = {
    'FUNCTION_SHAPE': 1, 'JSON_SCAN': 2,
    'PROGRAM_FIELDS': 10, 'PROGRAM_SCHEMA': 11, 'MODULE_IDENTIFIER': 12,
    'FUNCTION_INVENTORY': 13, 'FUNCTION_DUPLICATE': 14,
    'EXPORTS_LIST': 15, 'EXPORT_IDENTIFIER': 16, 'EXPORT_DUPLICATE': 17,
    'EXPORT_MISSING': 18, 'EXPORT_RESOURCE_TYPE': 19,
}
REASON_NAMES = {v: k for k, v in REASONS.items()}
REASON_STATUS = {
    10: 0xfffffffb, 11: 0xfffffff4, 12: 0xfffffffa, 13: 0xfffffffb,
    14: 0xfffffffa, 15: 0xfffffffb, 16: 0xfffffffa, 17: 0xfffffffa,
    18: 0xfffffff3, 19: 0xfffffff2,
}
STATUS_CODE = {
    **function_result.STATUS_CODE, 0xfffffff4: 'E_HIA_SCHEMA',
    0xfffffff3: 'E_HIA_CALL', 0xfffffff2: 'E_HIA_TYPE',
}
MESSAGES = {
    11: 'unsupported program schema',
    12: 'module: invalid/reserved ASCII identifier',
    13: 'invalid function inventory', 14: 'duplicate function',
    15: 'explicit scalar exports: expected value list',
    16: 'explicit scalar exports: invalid/reserved ASCII identifier',
    17: 'duplicate explicit scalar export',
    18: 'explicit export names a missing function',
    19: 'public exports cannot carry resource descriptors',
}

@dataclass(frozen=True, slots=True)
class ProgramStructureDiagnostic:
    """One raw-input structural result, never a body/adoption permission."""
    binding: InvocationBinding
    status: int
    reason: str | None
    code: str | None
    message: str | None
    location: tuple[tuple[str, str | int], ...] | None
    related_values: tuple[str, ...]
    message_parameters: tuple[tuple[str, str | int], ...]
    nested_reason: str | None = None
    json_reason: int | None = None

    @property
    def structure_accepted(self):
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

def _raw_function_name(arena, start, size, binding):
    """Decode the HIA-selected original string, including empty/nonidentifiers."""
    _protocol(len(arena) >= 64, 'missing program diagnostic value arena')
    magic, nodes, base, used, end, source_bytes, version, reserved = struct.unpack_from('<8Q', arena)
    _protocol(magic == function_result.ARENA_MAGIC and 1 <= nodes <= MAX_NODES
              and base == 64 + nodes * 56 and used == end
              and base <= used <= len(arena) and source_bytes == binding.input_bytes
              and version == 1 and reserved == 0,
              'invalid program diagnostic value-arena header')
    _protocol(0 <= size <= min(MAX_BYTES, binding.input_bytes)
              and base <= start <= used and size <= used - start,
              'program diagnostic string span is out of bounds')
    try:
        return arena[start:start + size].decode('utf-8')
    except UnicodeError as error:
        raise ResultProtocolError('program diagnostic string span is not UTF-8') from error

def decode_result(packet: bytes, arena: bytes, returned: int, binding: InvocationBinding):
    """Validate this envelope, then render only native-selected fields.

    The embedded codec binding records producer-reported schema features and
    retains outer input/source/image/tag identity. It stays private to this
    projection, never a standalone function-shape witness.
    """
    _protocol(type(packet) is bytes and len(packet) == TRAILER_BYTES
              and type(arena) is bytes and type(returned) is int,
              'invalid program result buffers')
    _protocol(type(binding) is InvocationBinding and binding.flags == 0,
              'exact program invocation binding without caller feature flags required')
    values = struct.unpack_from('<' + 'Q' * OUTER_WORDS, packet)
    nonce = struct.unpack('<QQ', binding.challenge)
    _protocol(values[:2] == nonce and values[9:11] == nonce,
              'program result invocation tag mismatch')
    _protocol(values[2:5] == (MAGIC, VERSION, SCOPE_ID),
              'unsupported program result version/scope')
    _protocol(values[5] == returned and values[7:9] == (binding.input_bytes, 0),
              'program result status/input mismatch')
    _protocol(not any(values[19:]), 'nonzero program result reserved fields')
    _protocol(returned != ABI, 'HIA program result scratch/ABI refusal')
    reason, kind = values[6], values[11]
    function_index, previous_index = values[12:14]
    start, size, auxiliary, schema_version, feature_flags = values[14:19]
    _protocol(0 <= schema_version <= 9
              and feature_flags == ((1 if schema_version >= 7 else 0)
                                    | (2 if schema_version >= 8 else 0)),
              'inconsistent native program schema context')
    embedded_binding = InvocationBinding(
        binding.input_bytes, binding.input_sha256, feature_flags,
        binding.challenge, binding.source_sha256, binding.image_sha256, binding.execution)
    nested_returned = struct.unpack_from('<Q', packet, OUTER_BYTES + 40)[0]
    # Validate the outer frame/status before the embedded text renderer runs.
    # Both frames have fixed disjoint spans, with no producer-supplied offsets.
    if returned == 0:
        _protocol(reason == 0 and schema_version != 0 and not any(values[11:17])
                  and nested_returned == 0, 'invalid successful program envelope')
    else:
        _protocol(reason in REASON_NAMES, 'unknown program diagnostic reason')
        if reason in (REASONS['JSON_SCAN'], REASONS['FUNCTION_SHAPE']):
            _protocol(nested_returned == returned and auxiliary == 0,
                      'program and embedded status differ')
            if reason == REASONS['JSON_SCAN']:
                _protocol(schema_version == 0 and not any(values[11:17]),
                          'invalid JSON-refusal outer frame')
            else:
                _protocol(schema_version != 0 and function_index < MAX_FUNCTIONS
                          and previous_index == 0 and kind in (0, 1, 2)
                          and (kind == 1 or (start, size) == (0, 0)),
                          'invalid function-refusal outer frame')
        else:
            _protocol(reason in REASON_STATUS and REASON_STATUS[reason] == returned
                      and nested_returned == 0,
                      'inconsistent program semantic status')
            _protocol((schema_version == 0) == (reason in (10, 11)),
                      'program semantic refusal schema stage mismatch')
            if reason == REASONS['FUNCTION_DUPLICATE']:
                _protocol(kind == 3 and 0 <= previous_index < function_index < MAX_FUNCTIONS
                          and auxiliary == 0, 'invalid duplicate-function outer frame')
            else:
                _protocol(not any(values[11:16]), 'unexpected program semantic location')
                _protocol(auxiliary in (0, 1) if reason == REASONS['PROGRAM_FIELDS']
                          else auxiliary == 0, 'invalid program message parameter')
    nested = function_result.decode_result(
        packet[OUTER_BYTES:], arena, nested_returned, embedded_binding)

    if returned == 0:
        _protocol(reason == 0 and schema_version != 0 and not any(values[11:17])
                  and nested.declaration_accepted, 'nonempty successful program result')
        return ProgramStructureDiagnostic(binding, 0, None, None, None, None, (), ())
    _protocol(reason in REASON_NAMES, 'unknown program diagnostic reason')
    if reason in (REASONS['JSON_SCAN'], REASONS['FUNCTION_SHAPE']):
        _protocol(returned == nested.status and returned != 0 and auxiliary == 0,
                  'program and embedded refusal differ')
        if reason == REASONS['JSON_SCAN']:
            _protocol(nested.reason in {'BYTE_LIMIT', 'STRUCTURAL_LIMIT', 'JSON_SYNTAX', 'JSON_DUPLICATE'}
                      and schema_version == 0 and not any(values[11:17])
                      and nested.location is None and not nested.related_values,
                      'invalid program JSON-refusal envelope')
            location = None
        else:
            _protocol(nested.reason not in {'BYTE_LIMIT', 'STRUCTURAL_LIMIT', 'JSON_SYNTAX', 'JSON_DUPLICATE'}
                      and schema_version != 0 and function_index < MAX_FUNCTIONS
                      and previous_index == 0 and kind in (0, 1, 2),
                      'invalid program function-refusal envelope')
            if kind == 0:
                _protocol(nested.location is None and (start, size) == (0, 0),
                          'unexpected location on anonymous function refusal')
                location = None
            elif kind == 1:
                _protocol(nested.location is None, 'native function location was overwritten')
                location = {'function': _raw_function_name(arena, start, size, binding),
                            'kind': 'function', 'function_index': function_index}
            else:
                _protocol(nested.location is not None and (start, size) == (0, 0),
                          'missing original function location')
                location = dict(nested.location)
                _protocol('function_index' not in location, 'embedded function index is not local')
                location['function_index'] = function_index
        return ProgramStructureDiagnostic(
            binding, returned, REASON_NAMES[reason], nested.code, nested.message,
            None if location is None else tuple(location.items()), nested.related_values,
            nested.message_parameters, nested.reason, nested.json_reason)

    _protocol(reason in REASON_STATUS and REASON_STATUS[reason] == returned
              and nested.declaration_accepted,
              'inconsistent program semantic refusal')
    _protocol((schema_version == 0) == (reason in (10, 11)),
              'program semantic refusal schema stage mismatch')
    if reason == REASONS['FUNCTION_DUPLICATE']:
        _protocol(kind == 3 and 0 <= previous_index < function_index < MAX_FUNCTIONS
                  and auxiliary == 0, 'invalid duplicate-function positions')
        name = _raw_function_name(arena, start, size, binding)
        # This is a native-admitted name, unlike fallback raw names.
        _protocol(1 <= size <= 128 and name.isascii(),
                  'invalid admitted duplicate-function name span')
        location = {'function': name, 'kind': 'duplicate_function',
                    'function_index': function_index,
                    'previous_function_index': previous_index}
    else:
        _protocol(not any(values[11:16]), 'unexpected program semantic location')
        location = None
    parameters = ()
    if reason == REASONS['PROGRAM_FIELDS']:
        _protocol(auxiliary in (0, 1), 'invalid program field-set parameter')
        fields = 'exports, functions, module, schema' if auxiliary else 'functions, module, schema'
        message = 'program: expected exactly ' + fields
        parameters = (('fields', fields),)
    else:
        _protocol(auxiliary == 0, 'unexpected program message parameter')
        message = MESSAGES[reason]
    return ProgramStructureDiagnostic(
        binding, returned, REASON_NAMES[reason], STATUS_CODE[returned], message,
        None if location is None else tuple(location.items()), (), parameters)

def scratch_sizes(size):
    from .hia_function_shape_native import scratch_sizes as original_sizes
    state, arena = original_sizes(size)
    return state + TRAILER_BYTES, arena

def source_path():
    from .hia_json_preflight_native import _source_resource_path
    return _source_resource_path('examples/hia_bootstrap/program_admission_result.hepta')

def native_image_type():
    from .hia_json_preflight_native import NativeHiaJsonImage

    class NativeProgramStructureResult(NativeHiaJsonImage):
        def diagnose(self, wire):
            if type(wire) is not bytes:
                raise TypeError('exact program JSON bytes required')
            if len(wire) > MAX_BYTES:
                raise ValueError('outside explicit program-structure result byte profile')
            identity = self._observation_identity()
            import ctypes
            import secrets
            binding = InvocationBinding(len(wire), sha256(wire).hexdigest(), 0,
                                        secrets.token_bytes(16), identity['source_sha256'],
                                        identity['image_sha256'], 'native')
            state_size, arena_size = scratch_sizes(len(wire))
            source = ctypes.create_string_buffer(wire, max(1, len(wire)))
            state = ctypes.create_string_buffer(state_size)
            arena = ctypes.create_string_buffer(arena_size)
            state[state_size - TRAILER_BYTES:state_size - TRAILER_BYTES + 16] = binding.challenge
            returned = self._entry(source, len(wire), state, state_size, arena, arena_size)
            return decode_result(state.raw[-TRAILER_BYTES:], arena.raw, returned, binding)
    return NativeProgramStructureResult

NativeProgramStructureResult = native_image_type()

class ProgramStructureResultSelection:
    """Explicit pinned native diagnostics; no default or adopt path."""
    def __init__(self, path, expected_sha256):
        from .hia_native_helpers import _read, _path, _decode, _digest
        from .hia_native_helpers import MAX_MANIFEST_BYTES, MAX_SOURCE_BYTES, MAX_IMAGE_BYTES
        from .hia_json_preflight_native import _installed_json_image
        if not _digest(expected_sha256):
            raise ValueError('exact program-structure result manifest SHA256 required')
        manifest = _read(_path(path), MAX_MANIFEST_BYTES)
        if sha256(manifest.raw).hexdigest() != expected_sha256:
            raise ValueError('program-structure result manifest identity mismatch')
        value = _decode(manifest.raw)
        if (type(value) is not dict or set(value) != {
                'schema', 'source_sha256', 'image_path', 'image_sha256', 'compiler_sha256'}
                or value['schema'] != IMAGE_SCHEMA
                or any(not _digest(value[k]) for k in
                       ('source_sha256', 'image_sha256', 'compiler_sha256'))):
            raise ValueError('invalid program-structure result manifest')
        source = _read(source_path(), MAX_SOURCE_BYTES)
        image = _read(_path(value['image_path'], manifest.path.parent), MAX_IMAGE_BYTES)
        if (sha256(source.raw).hexdigest() != value['source_sha256']
                or sha256(image.raw).hexdigest() != value['image_sha256']):
            raise ValueError('program-structure result source/image mismatch')
        self._snapshots = ((manifest, MAX_MANIFEST_BYTES), (source, MAX_SOURCE_BYTES),
                           (image, MAX_IMAGE_BYTES))
        self.identity = tuple(sorted(value.items())) + (('manifest_sha256', expected_sha256),)
        self.image = _installed_json_image(str(manifest.path), source_path(), IMAGE_SCHEMA,
                                           NativeProgramStructureResult)
        if (type(self.image) is not NativeProgramStructureResult
                or self.image.image_sha256 != value['image_sha256']
                or self.image.admitted_source_sha256 != value['source_sha256']
                or self.image.admitted_manifest_sha256 != expected_sha256):
            raise ValueError('program-structure result loaded identity mismatch')
        self.check()

    def check(self):
        from .hia_native_helpers import _read
        for before, limit in self._snapshots:
            if _read(before.path, limit) != before:
                raise ValueError('program-structure result selected file changed')

    def diagnose(self, wire):
        self.check()
        try:
            result = self.image.diagnose(wire)
        finally:
            self.check()
        return result

