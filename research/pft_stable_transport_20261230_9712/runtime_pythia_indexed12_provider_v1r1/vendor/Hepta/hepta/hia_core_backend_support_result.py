"""Explicit owned-arena backend-support scan and bounded result transport.

The HIA image performs the retained Emitter support prefix on its declared raw
JSON profile. This module allocates private buffers, checks source/image custody
and binary frames, and renders four retained exception projections. It does not
parse submitted JSON or rejudge schema/opcode/type support in Python. A result
is not whole-Core verification, a transferable proof, or an execution permit.
"""
from __future__ import annotations
from dataclasses import dataclass
from hashlib import sha256
import re
import struct

PROTOCOL = 'hepta.hia.core-backend-support-result.v1'
IMAGE_SCHEMA = 'hepta.hia.core-backend-support-result-native.v1'

MAGIC = int.from_bytes(b'HIABSS01', 'little')
VERSION = 1
SCOPE = 1
WORDS = 16
RESULT_BYTES = WORDS * 8
NONE = (1 << 64) - 1
ABI = 0xfffffffd
JSON_SYNTAX = 0xffffffff
JSON_LIMIT = 0xfffffffe
JSON_DUPLICATE = 0xfffffffc
MAX_BYTES = 8 << 20
MAX_NODES = 262144
MAX_DEPTH = 64
MESSAGES = {
    1: 'Core schema lacks a reviewed direct lowering',
    2: 'terminator lacks a reviewed direct lowering',
    3: 'opcode lacks a reviewed direct lowering',
    4: 'type lacks a reviewed direct lowering',
}
INPUT_MESSAGES = {
    5: 'input is outside the owned backend-support shape profile',
    JSON_SYNTAX: 'owned backend-support JSON syntax or Unicode refusal',
    JSON_LIMIT: 'owned backend-support JSON byte/node/depth limit',
    JSON_DUPLICATE: 'owned backend-support duplicate decoded JSON key',
}


def scratch_sizes(size):
    if type(size) is not int or not 0 <= size <= MAX_BYTES:
        raise ValueError('exact bounded input size required')
    from hepta.hia_json_decode_native import arena_sizes
    arena, state = arena_sizes(size, MAX_NODES, MAX_DEPTH)
    return state + RESULT_BYTES, arena


@dataclass(frozen=True)
class Binding:
    input_bytes: int
    input_sha256: str
    challenge: bytes
    source_sha256: str
    image_sha256: str | None
    observation: str
    arena_bytes: int

    @classmethod
    def create(cls, raw, source, challenge, *, image_sha256=None, observation='core-vm'):
        if type(raw) is not bytes or type(source) is not bytes:
            raise TypeError('exact immutable input and source bytes required')
        arena = scratch_sizes(len(raw))[1] if len(raw) <= MAX_BYTES else 128
        return cls(len(raw), sha256(raw).hexdigest(), challenge,
                   sha256(source).hexdigest(), image_sha256, observation, arena)


class ResultProtocolError(ValueError):
    """An invalid binary frame or local invocation binding; never host fallback."""


class BackendSupportInputRejected(ValueError):
    """Independent byte/shape profile refusal, not a generic Emitter exception."""


@dataclass(frozen=True)
class Result:
    status: int
    function_index: int | None
    block_index: int | None
    instruction_index: int | None
    where: int
    ordinal: int | None
    arena_node: int | None
    arena_used: int
    arena_nodes: int
    binding: Binding

    def exception(self):
        if self.status == 0:
            return None
        if self.status in MESSAGES:
            from hepta.hia_program_native import HIAProgramNativeRejected
            return HIAProgramNativeRejected('E_HIA_PROGRAM_PROFILE: ' + MESSAGES[self.status])
        return BackendSupportInputRejected(INPUT_MESSAGES[self.status])


def decode_result(packet, returned, binding):
    def refuse():
        raise ResultProtocolError('invalid owned backend-support result or invocation binding')
    if (type(packet) is not bytes or len(packet) != RESULT_BYTES
            or type(returned) is not int or type(binding) is not Binding
            or type(binding.input_bytes) is not int or binding.input_bytes < 0
            or type(binding.arena_bytes) is not int or binding.arena_bytes < 128
            or type(binding.challenge) is not bytes or len(binding.challenge) != 16
            or binding.observation not in ('core-vm', 'native-image')):
        refuse()
    for value in (binding.input_sha256, binding.source_sha256):
        if type(value) is not str or re.fullmatch('[0-9a-f]{64}', value) is None:
            refuse()
    if binding.observation == 'native-image':
        if (type(binding.image_sha256) is not str
                or re.fullmatch('[0-9a-f]{64}', binding.image_sha256) is None):
            refuse()
    elif binding.image_sha256 is not None:
        refuse()
    words = struct.unpack('<16Q', packet)
    status = words[2]
    if (words[0] != MAGIC or words[1] != VERSION or status != returned
            or status not in {0, *MESSAGES, *INPUT_MESSAGES}
            or words[3] != binding.input_bytes or words[12] != SCOPE
            or packet[104:120] != binding.challenge or words[15] != 0):
        refuse()
    fn, block, instruction, where, ordinal, node, used, count = words[4:12]
    if status in (JSON_SYNTAX, JSON_LIMIT, JSON_DUPLICATE):
        if (fn, block, instruction, where, ordinal, node, used, count) != (
                NONE, NONE, NONE, 0, NONE, NONE, 0, 0):
            refuse()
        if binding.input_bytes > MAX_BYTES and status != JSON_LIMIT:
            refuse()
    else:
        if (binding.input_bytes > MAX_BYTES or not 1 <= count <= MAX_NODES
                or count > (binding.input_bytes + 1) // 2 + 1
                or not 64 + count * 56 <= used <= binding.arena_bytes):
            refuse()
        if any(value != NONE and value >= count
               for value in (fn, block, instruction, ordinal, node)):
            refuse()
        if status == 0 and (fn, block, instruction, where, ordinal, node) != (
                NONE, NONE, NONE, 0, NONE, NONE):
            refuse()
        if status == 1 and (fn != NONE or block != NONE or instruction != NONE
                            or where != 5 or ordinal != NONE or node == NONE):
            refuse()
        if status == 2 and (fn == NONE or block == NONE or instruction != NONE
                            or where != 6 or ordinal != NONE or node == NONE):
            refuse()
        if status == 3 and (fn == NONE or block == NONE or instruction == NONE
                            or where != 7 or ordinal != NONE or node == NONE):
            refuse()
        if status == 4:
            if fn == NONE or where not in (1, 2, 3, 4) or ordinal == NONE or node == NONE:
                refuse()
            if where in (1, 2) and (block != NONE or instruction != NONE):
                refuse()
            if where == 3 and (block == NONE or instruction != NONE):
                refuse()
            if where == 4 and (block == NONE or instruction == NONE):
                refuse()
        if status == 5:
            # Necessary index shape, not a host re-execution of the producer's
            # JSON traversal. The actual field/kind remains the image's claim.
            if where not in range(1, 10):
                refuse()
            if where in (1, 2) and (fn == NONE or block != NONE or instruction != NONE):
                refuse()
            if where == 2 and ordinal != NONE and node == NONE:
                refuse()
            if where == 3 and (fn == NONE or block == NONE or instruction != NONE):
                refuse()
            if where == 4 and (fn == NONE or block == NONE or instruction == NONE):
                refuse()
            if where == 5 and (fn != NONE or block != NONE or instruction != NONE or ordinal != NONE):
                refuse()
            if where == 6 and (fn == NONE or block == NONE or instruction != NONE or ordinal != NONE):
                refuse()
            if where == 7 and (fn == NONE or block == NONE or instruction == NONE or ordinal != NONE):
                refuse()
            if where == 8:
                if block != NONE or instruction != NONE or ordinal != NONE:
                    refuse()
                if fn != NONE and node == NONE:
                    refuse()
            if where == 9 and (fn == NONE or instruction != NONE or ordinal != NONE):
                refuse()
    optional = lambda value: None if value == NONE else value
    return Result(status, optional(fn), optional(block), optional(instruction),
                  where, optional(ordinal), optional(node), used, count, binding)


def source_path():
    """The owning module's checkout or installed resource; never cwd/HOME."""
    from .hia_native_admission_io import source_resource_path
    return source_resource_path(__file__, 'examples/hia_bootstrap/core_backend_support_result.hepta')


def _loaded_image_observation(image):
    """Observe the admitted mapping, not a pathname substituted for past code."""
    import ctypes
    from pathlib import Path
    if type(image) is not NativeBackendSupportResult or image._mapping.closed:
        raise ValueError('backend-support result mapping owner is unavailable')
    identity = image._observation_identity()
    address, size = image._image_address, image._image_size
    if type(address) is not int or type(size) is not int or address <= 0 or size <= 0:
        raise ValueError('backend-support result mapping extent differs')
    entry_type = ctypes.CFUNCTYPE(ctypes.c_uint64, *([ctypes.c_void_p, ctypes.c_uint64] * 3))
    if (type(image._entry) is not entry_type or image._entry.restype is not ctypes.c_uint64
            or image._entry.argtypes != tuple([ctypes.c_void_p, ctypes.c_uint64] * 3)):
        raise ValueError('backend-support result entry ABI differs')
    try:
        entry_address = ctypes.cast(image._entry, ctypes.c_void_p).value
    except (TypeError, ValueError, ctypes.ArgumentError) as error:
        raise ValueError('backend-support result entry is not an FFI pointer') from error
    if entry_address != address:
        raise ValueError('backend-support result entry does not name its admitted mapping')
    matches = []
    for line in Path('/proc/self/maps').read_text().splitlines():
        fields = line.split()
        lower, upper = (int(word, 16) for word in fields[0].split('-'))
        if lower <= address and address + size <= upper:
            matches.append(fields[1])
    if len(matches) != 1 or not matches[0].startswith('r-x') or 'w' in matches[0]:
        raise ValueError('backend-support result mapping is not one readable executable nonwritable range')
    raw = ctypes.string_at(address, size)
    loaded_sha256 = sha256(raw).hexdigest()
    if loaded_sha256 != identity['image_sha256']:
        raise ValueError('backend-support result loaded bytes differ')
    return {'loaded_bytes': size, 'loaded_sha256': loaded_sha256,
            'mapping_permissions': matches[0], 'identity': identity}


def _invoke_native_entry(entry, source, source_size, state, state_size, arena, arena_size):
    """One FFI entry; the qualifier can observe it without replacing the pointer."""
    return entry(source, source_size, state, state_size, arena, arena_size)


def native_image_type():
    """Define an explicit loader class without mapping an image during import."""
    from .hia_json_preflight_native import NativeHiaJsonImage

    class NativeBackendSupportResult(NativeHiaJsonImage):
        def diagnose(self, wire):
            if type(wire) is not bytes:
                raise TypeError('exact backend-support JSON bytes required')
            if len(wire) > MAX_BYTES:
                raise ValueError('outside explicit backend-support result byte profile')
            import ctypes
            import secrets
            mapping, address, size, entry = (self._mapping, self._image_address,
                                            self._image_size, self._entry)
            before = _loaded_image_observation(self)
            identity = before['identity']
            state_size, arena_size = scratch_sizes(len(wire))
            binding = Binding(len(wire), sha256(wire).hexdigest(), secrets.token_bytes(16),
                              identity['source_sha256'], identity['image_sha256'],
                              'native-image', arena_size)
            source = ctypes.create_string_buffer(wire, max(1, len(wire)))
            state = ctypes.create_string_buffer(state_size)
            arena = ctypes.create_string_buffer(arena_size)
            ctypes.memset(state, 0xa5, state_size)
            ctypes.memset(arena, 0xa5, arena_size)
            state[state_size - 24:state_size - 8] = binding.challenge
            try:
                returned = _invoke_native_entry(entry, source, len(wire), state, state_size, arena, arena_size)
                if ctypes.string_at(source, len(wire)) != wire:
                    raise ResultProtocolError('native backend-support image changed immutable input')
                return decode_result(state.raw[-RESULT_BYTES:], returned, binding)
            finally:
                if (self._mapping is not mapping or self._mapping.closed
                        or self._image_address != address or self._image_size != size
                        or self._entry is not entry or _loaded_image_observation(self) != before):
                    raise ValueError('backend-support result mapping owner changed during the call')

    return NativeBackendSupportResult


NativeBackendSupportResult = native_image_type()


class BackendSupportResultSelection:
    """Explicit same-call custody. There is no default selector or adoption API.

    The mapped code and operator-selected source remain trusted. File/mapping
    checks and finite qualification do not prove correctness for every input,
    protect against arbitrary same-process mutation, or authorize Core execution.
    """
    def __init__(self, path, expected_sha256):
        from .hia_native_helpers import _path, _decode, _digest
        from .hia_native_helpers import MAX_MANIFEST_BYTES, MAX_SOURCE_BYTES, MAX_IMAGE_BYTES
        from .hia_program_selfhost import _read
        from .hia_json_preflight_native import _installed_json_image
        if not _digest(expected_sha256):
            raise ValueError('exact backend-support result manifest SHA256 required')
        manifest = _read(_path(path), MAX_MANIFEST_BYTES)
        if sha256(manifest.raw).hexdigest() != expected_sha256:
            raise ValueError('backend-support result manifest identity mismatch')
        value = _decode(manifest.raw)
        if (type(value) is not dict or set(value) != {
                'schema', 'source_sha256', 'image_path', 'image_sha256', 'compiler_sha256'}
                or value['schema'] != IMAGE_SCHEMA
                or any(not _digest(value[key]) for key in
                       ('source_sha256', 'image_sha256', 'compiler_sha256'))):
            raise ValueError('invalid backend-support result manifest')
        selected_source = source_path()
        source = _read(selected_source, MAX_SOURCE_BYTES)
        image = _read(_path(value['image_path'], manifest.path.parent), MAX_IMAGE_BYTES)
        if (sha256(source.raw).hexdigest() != value['source_sha256']
                or sha256(image.raw).hexdigest() != value['image_sha256']):
            raise ValueError('backend-support result source/image mismatch')
        self._snapshots = ((manifest, MAX_MANIFEST_BYTES), (source, MAX_SOURCE_BYTES),
                           (image, MAX_IMAGE_BYTES))
        self._identity = tuple(sorted(value.items())) + (('manifest_sha256', expected_sha256),)
        loaded = _installed_json_image(str(manifest.path), selected_source, IMAGE_SCHEMA,
                                       NativeBackendSupportResult)
        expected = {'manifest_sha256': expected_sha256, 'source_sha256': value['source_sha256'],
                    'image_sha256': value['image_sha256']}
        if (type(loaded) is not NativeBackendSupportResult
                or loaded._observation_identity() != expected):
            raise ValueError('backend-support result loaded identity mismatch')
        self._image = loaded
        self._bound_image = loaded
        self._bound_mapping = loaded._mapping
        self._bound_address = loaded._image_address
        self._bound_size = loaded._image_size
        self._bound_entry = loaded._entry
        self._bound_identity = expected
        self._loaded_before = _loaded_image_observation(loaded)
        if self._loaded_before['loaded_bytes'] != len(image.raw):
            raise ValueError('backend-support result loaded extent differs')
        self.check()

    @property
    def image(self):
        return self._image

    @property
    def identity(self):
        return self._identity

    def check(self):
        from .hia_program_selfhost import _read
        for before, limit in self._snapshots:
            if _read(before.path, limit) != before:
                raise ValueError('backend-support result selected file changed')
        if (self._image is not self._bound_image or type(self._image) is not NativeBackendSupportResult
                or self._image._mapping is not self._bound_mapping
                or self._image._mapping.closed
                or self._image._image_address != self._bound_address
                or self._image._image_size != self._bound_size
                or self._image._entry is not self._bound_entry
                or self._image._observation_identity() != self._bound_identity):
            raise ValueError('backend-support result loaded owner changed')
        if _loaded_image_observation(self._image) != self._loaded_before:
            raise ValueError('backend-support result loaded bytes or mapping changed')

    def diagnose(self, wire):
        self.check()
        try:
            diagnostic = self._image.diagnose(wire)
        finally:
            self.check()
        if (type(diagnostic) is not Result or type(diagnostic.binding) is not Binding
                or diagnostic.binding.observation != 'native-image'
                or diagnostic.binding.source_sha256 != self._bound_identity['source_sha256']
                or diagnostic.binding.image_sha256 != self._bound_identity['image_sha256']
                or type(wire) is not bytes or diagnostic.binding.input_bytes != len(wire)
                or diagnostic.binding.input_sha256 != sha256(wire).hexdigest()):
            raise ResultProtocolError('backend-support result belongs to a different selected invocation')
        return diagnostic
