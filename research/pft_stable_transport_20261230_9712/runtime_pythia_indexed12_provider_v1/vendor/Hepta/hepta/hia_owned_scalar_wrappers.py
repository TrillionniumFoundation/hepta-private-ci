"""Explicit owned-byte canonical scalar wrapper development component.

This module is not selected by an environment variable or by default. Its
immutable wire input is already verified primitive Core, with no machine plan
and no foreign borrowed-buffer exports. Generic Python objects remain outside
this profile; their original Emitter behavior is retained.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import struct

IMAGE_SCHEMA = 'hepta.hia.owned-scalar-wrappers-native.v1'
MAGIC = int.from_bytes(b'HIASWB01', 'little')
VERSION = 1
MAX_BYTES = 8 * 1024 * 1024
MAX_NODES = 262144
MAX_DEPTH = 64
MAX_FUNCTIONS = 1024
MAX_FRAME_BYTES = 64 * 1024
MAX_CODE_BYTES = 64 * 1024 * 1024
ROW_BYTES = 128
RESULT_BYTES = 256
TEXT_START = MAX_FUNCTIONS * ROW_BYTES
NONE = (1 << 64) - 1
ABI = 0xfffffffd
JSON_LIMIT = 0xfffffffe
JSON_SYNTAX = 0xffffffff
JSON_DUPLICATE = 0xfffffffc
SHAPE = 5
CAPACITY = 6
COMPLETE = 0
REFUSAL = 1
SKIP = 0
ADMITTED = 1
REFUSED = 2
ERROR_RESERVED = 1
ERROR_FRAME = 2
ERROR_CODE = 3
HEADER = struct.Struct('<32Q')
ROW = struct.Struct('<16Q')


def scratch_sizes(size):
    if type(size) is not int or not 0 <= size <= MAX_BYTES:
        raise ValueError('immutable Core byte extent is outside this profile')
    nodes = min(((size + 1) >> 1) + 1, MAX_NODES)
    arena = max(64 + nodes * 56 + size, 128 + (MAX_DEPTH + 1) * 32)
    keys = min((size >> 2) + 1, MAX_NODES)
    slots = 2
    while slots < keys * 2:
        slots <<= 1
    decoder = max(slots * 8, 128 + (MAX_DEPTH + 1) * 48)
    payload = TEXT_START + text_capacity(size) + names_capacity(size)
    return max(decoder, payload) + RESULT_BYTES, arena


def text_capacity(size):
    return 3 * size + 4096


def names_start(size):
    return TEXT_START + text_capacity(size)


def names_capacity(size):
    return size + MAX_FUNCTIONS * 32


def source_path():
    from .hia_native_admission_io import source_resource_path
    return source_resource_path(__file__, 'examples/hia_bootstrap/owned_scalar_wrappers.hepta')


class WrapperProtocolError(ValueError):
    """A returned frame is not bound to this one owned invocation."""


class WrapperInputRejected(ValueError):
    """The raw input or owned workspace is outside this explicit profile."""


def _need(condition, message):
    if not condition:
        raise WrapperProtocolError(message)


def _digest(value):
    return (type(value) is str and len(value) == 64
            and all(char in '0123456789abcdef' for char in value))


@dataclass(frozen=True, slots=True)
class Binding:
    input_size: int
    input_sha256: str
    source_sha256: str
    challenge: bytes
    base_offset: int
    state_bytes: int
    arena_bytes: int
    image_sha256: str | None = None
    observation: str = 'core-vm'

    @classmethod
    def create(cls, raw, source, challenge, *, base_offset=0,
               image=None, observation='core-vm'):
        _need(type(raw) is bytes and type(source) is bytes,
              'immutable input and source bytes are required')
        _need(type(challenge) is bytes and len(challenge) == 16,
              'the same-invocation challenge must contain sixteen bytes')
        _need(type(base_offset) is int and 0 <= base_offset <= MAX_CODE_BYTES,
              'the initial Code byte extent is outside the canonical profile')
        _need((observation == 'core-vm' and image is None)
              or (observation == 'native-image' and type(image) is bytes),
              'the observation kind and actual image bytes disagree')
        state, arena = scratch_sizes(len(raw))
        return cls(len(raw), sha256(raw).hexdigest(), sha256(source).hexdigest(),
                   challenge, base_offset, state, arena,
                   None if image is None else sha256(image).hexdigest(), observation)

    def check_bytes(self, raw, source, image=None):
        _need(type(raw) is bytes and len(raw) == self.input_size
              and sha256(raw).hexdigest() == self.input_sha256,
              'the invocation input bytes changed')
        _need(type(source) is bytes and sha256(source).hexdigest() == self.source_sha256,
              'the bound HIA source bytes changed')
        _need((self.observation == 'core-vm' and image is None
               and self.image_sha256 is None)
              or (self.observation == 'native-image' and type(image) is bytes
                  and sha256(image).hexdigest() == self.image_sha256),
              'the actual image bytes changed')


@dataclass(frozen=True, slots=True)
class WrapperRow:
    function_index: int
    state: int
    error: int
    begin: int
    end: int
    relocation_offset: int | None
    export_name: str
    internal_symbol: str | None
    frame_bytes: int
    instruction_attempts: int

    def exception(self):
        _need(self.state == REFUSED, 'only a refused row projects an original exception')
        if self.error == ERROR_CODE:
            from .hia_machine_x64 import MachineEncodingError
            return MachineEncodingError('x86-64 image exceeds code byte limit')
        from .hia_program_native import HIAProgramNativeRejected
        if self.error == ERROR_RESERVED:
            return HIAProgramNativeRejected(
                'E_HIA_PROGRAM_ABI: export conflicts with the closed runtime or loader ABI')
        if self.error == ERROR_FRAME:
            return HIAProgramNativeRejected(
                'E_HIA_PROGRAM_LIMIT: entry wrapper exceeds the stack budget')
        raise WrapperProtocolError('a refusal code has no original exception projection')


@dataclass(frozen=True, slots=True)
class WrapperBatch:
    status: int
    function_count: int
    refused_function: int | None
    text: bytes
    rows: tuple[WrapperRow, ...]
    binding: Binding


def prepare_state(binding):
    _need(type(binding) is Binding, 'an exact immutable binding is required')
    state = bytearray(binding.state_bytes)
    offset = len(state) - RESULT_BYTES
    struct.pack_into('<Q', state, offset + 4 * 8, binding.base_offset)
    struct.pack_into('<Q', state, offset + 5 * 8, MAX_CODE_BYTES - binding.base_offset)
    state[offset + 13 * 8:offset + 15 * 8] = binding.challenge
    return state


def decode_batch(state, returned, binding):
    """Validate owned records, never parse input JSON or reselect its wrappers.

    The challenge is only a same-call tag. The caller retains input/source/image
    custody; this frame is not a transferable proof of correct compilation.
    """
    _need(type(binding) is Binding, 'an exact immutable binding is required')
    _need(type(binding.input_size) is int and 0 <= binding.input_size <= MAX_BYTES,
          'the binding input extent is invalid')
    _need(type(binding.base_offset) is int
          and 0 <= binding.base_offset <= MAX_CODE_BYTES, 'the binding offset is invalid')
    _need(type(binding.challenge) is bytes and len(binding.challenge) == 16
          and _digest(binding.input_sha256) and _digest(binding.source_sha256),
          'the binding identities are invalid')
    _need((binding.observation == 'core-vm' and binding.image_sha256 is None)
          or (binding.observation == 'native-image' and _digest(binding.image_sha256)),
          'the binding observation is invalid')
    _need((binding.state_bytes, binding.arena_bytes) == scratch_sizes(binding.input_size),
          'the binding workspace extents are invalid')
    _need(type(state) is bytes and len(state) == binding.state_bytes,
          'the returned workspace extent differs')
    _need(type(returned) is int and 0 <= returned <= 0xffffffff,
          'the returned status is not a u32')
    _need(returned != ABI, 'the native component refused its buffer ABI')
    words = HEADER.unpack_from(state, len(state) - RESULT_BYTES)
    _need(words[0] == MAGIC and words[1] == VERSION and words[2] == returned
          and words[3] == binding.input_size and words[4] == binding.base_offset
          and words[5] == MAX_CODE_BYTES - binding.base_offset and words[12] == 1,
          'the returned frame identity differs')
    _need(state[-RESULT_BYTES + 13 * 8:-RESULT_BYTES + 15 * 8] == binding.challenge,
          'the returned same-call challenge differs')
    _need(not any(words[19:]), 'the reserved header words are nonzero')
    if returned in (JSON_LIMIT, JSON_SYNTAX, JSON_DUPLICATE, SHAPE, CAPACITY):
        raise WrapperInputRejected('owned scalar wrapper input/workspace refusal ' + str(returned))
    _need(returned in (COMPLETE, REFUSAL), 'the returned status is unknown')
    extent, row_count, function_count = words[7:10]
    names_at, names_end = words[10:12]
    _need(words[6] == TEXT_START and names_at == names_start(binding.input_size),
          'the fixed owned sections differ')
    _need(extent <= text_capacity(binding.input_size)
          and extent <= MAX_CODE_BYTES - binding.base_offset
          and 0 <= row_count <= function_count <= MAX_FUNCTIONS,
          'the returned text or row extent is invalid')
    _need(names_at <= names_end <= names_at + names_capacity(binding.input_size)
          and names_end <= len(state) - RESULT_BYTES,
          'the returned name extent is invalid')
    _need(64 <= words[16] <= binding.arena_bytes and 1 <= words[17] <= MAX_NODES,
          'the decoder observation is invalid')
    _need(words[18] < max(1, function_count), 'the scan position is invalid')
    if returned == COMPLETE:
        _need(row_count == function_count and words[15] == NONE,
              'a complete frame is missing function rows')
    else:
        _need(row_count > 0 and words[15] == row_count - 1,
              'a refused frame does not end at its first refusal')
    text = state[TEXT_START:TEXT_START + extent]
    rows, text_cursor, name_cursor = [], 0, names_at
    for index in range(row_count):
        row = ROW.unpack_from(state, index * ROW_BYTES)
        fi, status, error, begin, end, relocation, name_at, name_size = row[:8]
        symbol_at, symbol_size, frame, size, attempts = row[8:13]
        _need(fi == index and status in (SKIP, ADMITTED, REFUSED)
              and not any(row[13:]), 'a wrapper row identity differs')
        _need(begin == text_cursor and begin <= end <= extent and size == end - begin,
              'wrapper text rows do not form one published prefix')
        _need(name_at == name_cursor and name_at + name_size <= names_end,
              'the export name is outside the owned name prefix')
        try:
            name = state[name_at:name_at + name_size].decode('utf-8')
        except UnicodeDecodeError as exc:
            raise WrapperProtocolError('the export name is not UTF-8') from exc
        name_cursor += name_size
        symbol = None
        if symbol_at != NONE:
            _need(symbol_at == name_cursor and 1 <= symbol_size <= 32
                  and symbol_at + symbol_size <= names_end,
                  'the call symbol is outside the owned name prefix')
            try:
                symbol = state[symbol_at:symbol_at + symbol_size].decode('utf-8')
            except UnicodeDecodeError as exc:
                raise WrapperProtocolError('the call symbol is not UTF-8') from exc
            name_cursor += symbol_size
        else:
            _need(symbol_size == 0, 'an absent call symbol has a length')
        if status == SKIP:
            _need(error == 0 and begin == end and relocation == NONE
                  and symbol is None and frame == 0 and attempts == 0,
                  'a skipped wrapper has effects')
        elif status == ADMITTED:
            _need(error == 0 and end > begin and relocation != NONE
                  and symbol is not None and 16 <= frame <= MAX_FRAME_BYTES
                  and frame % 16 == 0 and attempts > 0,
                  'an admitted wrapper is missing its effects')
        else:
            _need(returned == REFUSAL and index == row_count - 1
                  and error in (ERROR_RESERVED, ERROR_FRAME, ERROR_CODE),
                  'a refusal is not the final published row')
            if error == ERROR_CODE:
                _need(symbol is not None and 16 <= frame <= MAX_FRAME_BYTES
                      and frame % 16 == 0 and attempts > 0,
                      'a code-budget refusal has invalid wrapper state')
            else:
                _need(begin == end and relocation == NONE and symbol is None
                      and attempts == 0, 'an early refusal already wrote code')
                _need((error == ERROR_RESERVED and frame == 0)
                      or (error == ERROR_FRAME and frame > MAX_FRAME_BYTES
                          and frame % 16 == 0), 'the early refusal state is invalid')
        if relocation != NONE:
            relative = relocation - binding.base_offset
            _need(symbol is not None and begin < relative <= end
                  and text[relative - 1] == 0xe8,
                  'the relocation does not follow its emitted call byte')
            if relative == end:
                _need(status == REFUSED and error == ERROR_CODE,
                      'only a failed placeholder append may stop at its relocation')
            else:
                _need(relative + 4 <= end and text[relative:relative + 4] == bytes(4),
                      'the relocation placeholder differs')
        rows.append(WrapperRow(index, status, error, begin, end,
                               None if relocation == NONE else relocation,
                               name, symbol, frame, attempts))
        text_cursor = end
    _need(text_cursor == extent and name_cursor == names_end,
          'the published prefix has unowned trailing bytes')
    return WrapperBatch(returned, function_count,
                        None if words[15] == NONE else words[15], text, tuple(rows), binding)


def _loaded_image_observation(image):
    """Bind the real FFI entry and loaded RX bytes, not only an image pathname."""
    import ctypes
    from pathlib import Path
    _need(type(image) is NativeOwnedScalarWrappers and not image._mapping.closed,
          'the owned wrapper image mapping is unavailable')
    identity = image._observation_identity()
    address, size = image._image_address, image._image_size
    _need(type(address) is int and type(size) is int and address > 0 and size > 0,
          'the owned wrapper mapping extent differs')
    entry_type = ctypes.CFUNCTYPE(ctypes.c_uint64,
                                 *([ctypes.c_void_p, ctypes.c_uint64] * 3))
    _need(type(image._entry) is entry_type and image._entry.restype is ctypes.c_uint64
          and image._entry.argtypes == tuple([ctypes.c_void_p, ctypes.c_uint64] * 3),
          'the owned wrapper entry ABI differs')
    _need(ctypes.cast(image._entry, ctypes.c_void_p).value == address,
          'the owned wrapper entry does not name its loaded mapping')
    permissions = []
    for line in Path('/proc/self/maps').read_text().splitlines():
        fields = line.split()
        lower, upper = (int(word, 16) for word in fields[0].split('-'))
        if lower <= address and address + size <= upper:
            permissions.append(fields[1])
    _need(len(permissions) == 1 and permissions[0].startswith('r-x')
          and 'w' not in permissions[0],
          'the owned wrapper image is not one readable executable nonwritable range')
    raw = ctypes.string_at(address, size)
    _need(sha256(raw).hexdigest() == identity['image_sha256'],
          'the actual loaded wrapper image bytes differ')
    return {'loaded_bytes': size, 'loaded_sha256': sha256(raw).hexdigest(),
            'mapping_permissions': permissions[0], 'identity': identity}


def _invoke_native_entry(entry, source, source_size, state, state_size, arena, arena_size):
    """A qualifier may count this thin boundary without replacing the real FFI pointer."""
    return entry(source, source_size, state, state_size, arena, arena_size)


def native_image_type():
    from .hia_json_preflight_native import NativeHiaJsonImage

    class NativeOwnedScalarWrappers(NativeHiaJsonImage):
        def batch(self, wire, *, base_offset, source_bytes):
            _need(type(wire) is bytes and len(wire) <= MAX_BYTES,
                  'exact bounded canonical Core bytes are required')
            _need(type(base_offset) is int and 0 <= base_offset <= MAX_CODE_BYTES,
                  'the initial Code byte extent is outside the canonical profile')
            _need(type(source_bytes) is bytes, 'actual immutable HIA source bytes are required')
            import ctypes
            import secrets
            mapping, address, size, entry = (self._mapping, self._image_address,
                                            self._image_size, self._entry)
            before = _loaded_image_observation(self)
            identity = before['identity']
            _need(sha256(source_bytes).hexdigest() == identity['source_sha256'],
                  'the actual HIA source differs from the admitted image')
            state_size, arena_size = scratch_sizes(len(wire))
            binding = Binding(len(wire), sha256(wire).hexdigest(), identity['source_sha256'],
                              secrets.token_bytes(16), base_offset, state_size, arena_size,
                              identity['image_sha256'], 'native-image')
            source = ctypes.create_string_buffer(wire, max(1, len(wire)))
            state = ctypes.create_string_buffer(bytes(prepare_state(binding)), state_size)
            arena = ctypes.create_string_buffer(arena_size)
            try:
                returned = _invoke_native_entry(entry, source, len(wire),
                                                state, state_size, arena, arena_size)
                _need(ctypes.string_at(source, len(wire)) == wire,
                      'the native wrapper image changed its immutable input')
                return decode_batch(state.raw, returned, binding)
            finally:
                _need(self._mapping is mapping and not self._mapping.closed
                      and self._image_address == address and self._image_size == size
                      and self._entry is entry and _loaded_image_observation(self) == before,
                      'the owned wrapper mapping changed during the invocation')

    return NativeOwnedScalarWrappers


NativeOwnedScalarWrappers = native_image_type()


class OwnedScalarWrapperSelection:
    """Explicit operator-selected code with three-file and mapped-byte custody.

    This does not prove the compiler for every input or protect against arbitrary
    same-process modification. No default selector, environment selection, or
    permission to execute compiled Core is introduced.
    """
    def __init__(self, path, expected_sha256):
        from .hia_native_helpers import _path, _decode, _digest
        from .hia_native_helpers import MAX_MANIFEST_BYTES, MAX_SOURCE_BYTES, MAX_IMAGE_BYTES
        from .hia_program_selfhost import _read
        from .hia_json_preflight_native import _installed_json_image
        _need(_digest(expected_sha256), 'an exact owned wrapper manifest SHA256 is required')
        manifest = _read(_path(path), MAX_MANIFEST_BYTES)
        _need(sha256(manifest.raw).hexdigest() == expected_sha256,
              'the owned wrapper manifest identity differs')
        value = _decode(manifest.raw)
        _need(type(value) is dict and set(value) == {
            'schema', 'source_sha256', 'image_path', 'image_sha256', 'compiler_sha256'}
            and value['schema'] == IMAGE_SCHEMA
            and all(_digest(value[key]) for key in
                    ('source_sha256', 'image_sha256', 'compiler_sha256')),
            'the owned wrapper manifest shape differs')
        selected_source = source_path()
        source = _read(selected_source, MAX_SOURCE_BYTES)
        image = _read(_path(value['image_path'], manifest.path.parent), MAX_IMAGE_BYTES)
        _need(sha256(source.raw).hexdigest() == value['source_sha256']
              and sha256(image.raw).hexdigest() == value['image_sha256'],
              'the selected owned wrapper source/image bytes differ')
        self._snapshots = ((manifest, MAX_MANIFEST_BYTES), (source, MAX_SOURCE_BYTES),
                           (image, MAX_IMAGE_BYTES))
        self._source_bytes = source.raw
        self._identity = tuple(sorted(value.items())) + (('manifest_sha256', expected_sha256),)
        for original, limit in self._snapshots:
            _need(_read(original.path, limit) == original,
                  'a selected wrapper file changed before mapping')
        loaded = _installed_json_image(str(manifest.path), selected_source,
                                       IMAGE_SCHEMA, NativeOwnedScalarWrappers)
        expected = {'manifest_sha256': expected_sha256,
                    'source_sha256': value['source_sha256'],
                    'image_sha256': value['image_sha256']}
        _need(type(loaded) is NativeOwnedScalarWrappers
              and loaded._observation_identity() == expected,
              'the loaded owned wrapper identity differs')
        self._image = self._bound_image = loaded
        self._bound_mapping = loaded._mapping
        self._bound_address = loaded._image_address
        self._bound_size = loaded._image_size
        self._bound_entry = loaded._entry
        self._bound_identity = expected
        self._loaded_before = _loaded_image_observation(loaded)
        _need(self._loaded_before['loaded_bytes'] == len(image.raw),
              'the loaded owned wrapper extent differs')
        self.check()

    @property
    def image(self):
        return self._image

    @property
    def identity(self):
        return self._identity

    def check(self):
        from .hia_program_selfhost import _read
        for original, limit in self._snapshots:
            _need(_read(original.path, limit) == original,
                  'a selected owned wrapper file changed')
        _need(self._image is self._bound_image
              and type(self._image) is NativeOwnedScalarWrappers
              and self._image._mapping is self._bound_mapping
              and not self._image._mapping.closed
              and self._image._image_address == self._bound_address
              and self._image._image_size == self._bound_size
              and self._image._entry is self._bound_entry
              and self._image._observation_identity() == self._bound_identity,
              'the selected owned wrapper image owner changed')
        _need(_loaded_image_observation(self._image) == self._loaded_before,
              'the selected owned wrapper loaded mapping changed')
        _need(sha256(self._source_bytes).hexdigest() == self._bound_identity['source_sha256'],
              'the captured owned wrapper source bytes changed')

    def batch(self, wire, *, base_offset):
        self.check()
        try:
            result = self._image.batch(wire, base_offset=base_offset,
                                       source_bytes=self._source_bytes)
        finally:
            self.check()
        _need(type(result) is WrapperBatch and type(result.binding) is Binding
              and result.binding.observation == 'native-image'
              and result.binding.source_sha256 == self._bound_identity['source_sha256']
              and result.binding.image_sha256 == self._bound_identity['image_sha256']
              and type(wire) is bytes and result.binding.input_size == len(wire)
              and result.binding.input_sha256 == sha256(wire).hexdigest()
              and result.binding.base_offset == base_offset,
              'the owned wrapper batch belongs to a different invocation')
        return result
