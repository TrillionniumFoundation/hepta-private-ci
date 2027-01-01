"""Explicit experimental whole primitive Core admission image.

The HIA image checks declarations, instruction contracts, calls and complete
resource-flow bodies. The explicit selector leaves the default unchanged and
never falls back on refusal. Host decoding/custody/normalization are not replaced.
"""
import ctypes
import os
from pathlib import Path

from .hia_json_preflight_native import NativeHiaJsonImage, _installed_json_image
from .hia_function_shape_native import MAX_BYTES, MAX_NODES, scratch_sizes as declaration_sizes
from .hia_program_shape_native import ERROR_CODES as DECLARATION_ERRORS, ERROR_MESSAGES

from .hia_json_preflight_native import _source_resource_path

SOURCE = _source_resource_path('examples/hia_bootstrap/core_admission.hepta')
SCHEMA = 'hepta.hia.core-admission-native.v1'
SELECTOR = 'HEPTA_HIA_CORE_ADMISSION_MANIFEST'
ERROR_CODES = {**DECLARATION_ERRORS, 0xfffffff0: 'E_HIA_OPCODE',
               0xffffffef: 'E_HIA_RESOURCE', 0xffffffee: 'E_HIA_LOAN'}
CORE_ERROR_MESSAGES = {**ERROR_MESSAGES,
                       0xffffffee: 'returned loan must be its declared parameter or a direct child'}


def scratch_sizes(size):
    state, arena = declaration_sizes(size)
    nodes = min(MAX_NODES, (size + 1) // 2 + 1)
    return state + nodes * 120, arena


class NativeCoreAdmission(NativeHiaJsonImage):
    def status(self, wire):
        if type(wire) is not bytes:
            raise TypeError('exact JSON bytes required')
        if len(wire) > MAX_BYTES:
            return 0xfffffffe
        state_size, arena_size = scratch_sizes(len(wire))
        source = ctypes.create_string_buffer(wire, max(1, len(wire)))
        state = ctypes.create_string_buffer(state_size)
        arena = ctypes.create_string_buffer(arena_size)
        result = self._entry(source, len(wire), state, state_size, arena, arena_size)
        if result not in {0, 0xfffffffd, *ERROR_CODES}:
            raise RuntimeError('invalid native whole Core admission result')
        return result

    def admit(self, wire):
        from .hia_program import HIAProgramRejected
        result = self.status(wire)
        if result == 0xfffffffd:
            raise RuntimeError('native whole Core scratch/ABI refusal')
        if result:
            raise HIAProgramRejected(CORE_ERROR_MESSAGES.get(result, 'native primitive Core admission rejected'),
                                     ERROR_CODES[result])


def installed_core_admission(path):
    return _installed_json_image(path, SOURCE, SCHEMA, NativeCoreAdmission)


class CoreAdmissionSelection:
    """Pin the existing Core image for an explicit composition.

    Mapping is not an admission observation. Only NativeCoreAdmission.admit
    actually enters the selected HIA program.
    """

    def __init__(self, manifest_path, expected_sha256):
        from hashlib import sha256
        from .hia_native_helpers import (
            _decode, _digest, _path, _read, MAX_MANIFEST_BYTES,
            MAX_SOURCE_BYTES, MAX_IMAGE_BYTES,
        )
        if not _digest(expected_sha256):
            raise ValueError("an exact Core admission manifest SHA256 is required")
        manifest = _read(_path(manifest_path), MAX_MANIFEST_BYTES)
        if sha256(manifest.raw).hexdigest() != expected_sha256:
            raise ValueError("native Core admission manifest identity mismatch")
        value = _decode(manifest.raw)
        if (type(value) is not dict or set(value) != {
                "schema", "source_sha256", "image_path", "image_sha256", "compiler_sha256"}
                or value["schema"] != SCHEMA
                or any(not _digest(value[name])
                       for name in ("source_sha256", "image_sha256", "compiler_sha256"))):
            raise ValueError("invalid native Core admission manifest")
        source = _read(SOURCE, MAX_SOURCE_BYTES)
        image = _read(_path(value["image_path"], manifest.path.parent), MAX_IMAGE_BYTES)
        if sha256(source.raw).hexdigest() != value["source_sha256"]:
            raise ValueError("native Core admission source identity mismatch")
        if sha256(image.raw).hexdigest() != value["image_sha256"]:
            raise ValueError("native Core admission image identity mismatch")
        self._snapshots = ((manifest, MAX_MANIFEST_BYTES),
                           (source, MAX_SOURCE_BYTES), (image, MAX_IMAGE_BYTES))
        self.identity = tuple(sorted({
            "schema": SCHEMA, "host": "linux-x86_64-lp64",
            "manifest_path": str(manifest.path), "manifest_sha256": expected_sha256,
            "source_sha256": value["source_sha256"],
            "image_path": str(image.path), "image_sha256": value["image_sha256"],
            "compiler_sha256": value["compiler_sha256"],
        }.items()))
        self.admission = installed_core_admission(str(manifest.path))
        if (type(self.admission) is not NativeCoreAdmission
                or self.admission.image_sha256 != value["image_sha256"]
                or self.admission.admitted_source_sha256 != value["source_sha256"]):
            raise ValueError("native Core admission loaded identity mismatch")
        self.check()

    def check(self):
        from .hia_native_helpers import _read
        for before, limit in self._snapshots:
            if _read(before.path, limit) != before:
                raise ValueError("native Core admission selected file changed")


def selected_core_structure(data, raw):
    """Admit the complete detached primitive document or remain unselected.

    Call only after the existing strict bounded decode and composite/legacy
    namespace handling. JSON decoding, object custody and normalization remain
    explicit host dependencies. A selected error never falls back to old policy.
    """
    from .hia_native_helpers import selected_core_arm64_admission
    from .hia_producer_scope_state import MODULE_CORE_JSON_INTAKE
    if MODULE_CORE_JSON_INTAKE.get() is not None:
        from .hia_module_core_json_intake import current_intake
        composed = current_intake().binding.admit_core(raw)
    else:
        composed = selected_core_arm64_admission(raw)
    if composed is None:
        if SELECTOR not in os.environ:
            return None
        path = os.environ[SELECTOR]
        if not path:
            raise ValueError('Core admission selector must not be empty')
        installed_core_admission(path).admit(raw)
    # Materialization follows admission, not a second declaration/body check.
    functions = {fn['name']: fn for fn in data['functions']}
    blocks = {name: {block['id']: block for block in fn['blocks']}
              for name, fn in functions.items()}
    return functions, blocks
