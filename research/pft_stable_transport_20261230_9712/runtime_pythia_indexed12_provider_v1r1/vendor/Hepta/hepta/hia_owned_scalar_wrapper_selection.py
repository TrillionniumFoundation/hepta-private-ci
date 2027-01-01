"""Explicit canonical scalar-wrapper selection for the retained real emitter.

Only this one per-instance wrapper hook consumes an owned byte batch. Function
lowering, generic Emitter methods, ELF construction and all default selectors
remain their original implementations. This is not whole-Core host retirement.
"""
from __future__ import annotations
from contextlib import contextmanager
from contextvars import ContextVar
import json
from types import MethodType

from .hia_owned_scalar_wrappers import (OwnedScalarWrapperSelection, WrapperBatch,
                                       WrapperProtocolError, SKIP, ADMITTED, REFUSED)

_ACTIVE = ContextVar('hia_explicit_owned_scalar_wrappers_v1', default=None)


class WrapperProfileRejected(ValueError):
    """An explicit request is outside this canonical wrapper selection."""


def _require(condition, message):
    if not condition:
        raise WrapperProfileRejected(message)


@contextmanager
def owned_scalar_wrapper_scope(selection):
    _require(type(selection) is OwnedScalarWrapperSelection,
             'an exact explicitly installed owned scalar-wrapper selection is required')
    _require(_ACTIVE.get() is None, 'owned scalar-wrapper scopes must not overlap')
    selection.check()
    token = _ACTIVE.set(selection)
    try:
        yield selection
    finally:
        _ACTIVE.reset(token)
        selection.check()


def implementation_identity():
    selected = _ACTIVE.get()
    if selected is None:
        return None
    selected.check()
    return json.dumps(selected.identity, ensure_ascii=True,
                      separators=(',', ':')).encode('ascii')


def require_selected_profile(*, machine_plan, foreign_buffer_exports,
                             scan_simd, binary64_sse2):
    if _ACTIVE.get() is None:
        return
    _require(machine_plan is None and type(foreign_buffer_exports) is tuple
             and len(foreign_buffer_exports) == 0 and scan_simd is None
             and binary64_sse2 is None,
             'owned scalar wrappers require canonical scalar options and no foreign exports')


class _BoundBatch:
    """Apply native-owned rows at the exact original wrapper call positions."""
    def __init__(self, selected, emitter, checked):
        self.selected = selected
        self.emitter = emitter
        self.wire = checked.canonical_bytes
        self.functions = tuple(emitter.document['functions'])
        # Capture only the fields read by the retained wrapper, not its body IR.
        self.signatures = tuple(self._signature(fn) for fn in self.functions)
        self.allowed_exports = emitter.allowed_exports
        self.indices = emitter.indices
        self.document = emitter.document
        self.function_list = emitter.document['functions']
        self.code = emitter.c
        self.data = emitter.c.data
        self.relocations = emitter.c.relocations
        self.symbols = emitter.symbols
        self.exports = emitter.exports
        self.batch = None
        self.next_index = 0
        self.base = None

    @staticmethod
    def _signature(fn):
        return (fn['name'], tuple(param['type'] for param in fn['params']),
                tuple(fn['returns']))

    def _check_private_owner(self):
        emitter = self.emitter
        _require(emitter.document is self.document
                 and emitter.document['functions'] is self.function_list
                 and len(emitter.document['functions']) == len(self.functions)
                 and emitter.allowed_exports is self.allowed_exports
                 and emitter.indices is self.indices
                 and emitter.c is self.code and self.code.data is self.data
                 and self.code.relocations is self.relocations
                 and emitter.symbols is self.symbols and emitter.exports is self.exports,
                 'the private canonical emitter or function bytes changed')

    def invoke(self, emitter, fn):
        self._check_private_owner()
        _require(emitter is self.emitter and self.next_index < len(self.functions)
                 and fn is self.functions[self.next_index]
                 and self._signature(fn) == self.signatures[self.next_index]
                 and self.indices[fn['name']] == self.next_index,
                 'the retained wrapper invocation order changed')
        if self.batch is None:
            self.base = len(self.data)
            result = self.selected.batch(self.wire, base_offset=self.base)
            _require(type(result) is WrapperBatch and result.function_count == len(self.functions),
                     'the native batch does not cover this function inventory')
            self.batch = result
        _require(self.next_index < len(self.batch.rows),
                 'the native batch stopped before the retained wrapper call')
        row = self.batch.rows[self.next_index]
        _require(row.function_index == self.next_index and row.export_name == fn['name']
                 and len(self.data) == self.base + row.begin,
                 'the native wrapper row does not meet its original emission boundary')
        chunk = self.batch.text[row.begin:row.end]
        if row.relocation_offset is None:
            self.data.extend(chunk)
        else:
            split = row.relocation_offset - self.base - row.begin
            # Preserve emit(e8), relocation append, then placeholder/tail append.
            # In a Code-budget refusal the second byte prefix may be empty.
            self.data.extend(chunk[:split])
            self.relocations.append({'offset': row.relocation_offset,
                                     'symbol': row.internal_symbol,
                                     'type': 4, 'addend': -4})
            self.data.extend(chunk[split:])
        self.next_index += 1
        if row.state == ADMITTED:
            self.symbols.append({'name': row.export_name, 'offset': self.base + row.begin,
                                 'size': row.end - row.begin, 'global': True})
            self.exports.append(row.export_name)
        elif row.state == REFUSED:
            raise row.exception()
        elif row.state != SKIP:
            raise WrapperProtocolError('the native row has no retained wrapper effect')
        self._check_private_owner()


@contextmanager
def bind_selected_wrappers(emitter, checked, *, machine_plan,
                           foreign_buffer_exports, source_capture):
    selected = _ACTIVE.get()
    if selected is None:
        yield None
        return
    from . import hia_program_native as backend
    from .hia_program import VerifiedProgram
    from .hia_machine_x64 import Code
    from .hia_core_lowering_selection import active_core_lowering
    _require(type(checked) is VerifiedProgram and type(emitter) is backend._Emitter
             and type(emitter.c) is Code and active_core_lowering() is None,
             'owned scalar wrappers require the ordinary private canonical emitter and Code')
    _require(machine_plan is None and not foreign_buffer_exports and source_capture is None
             and emitter.machine_plan is None and emitter.function_alignment == 1
             and not emitter.foreign_buffer_exports and not emitter.block_order,
             'this explicit wrapper profile does not include plans, foreign exports or source maps')
    _require(type(emitter.c.data) is bytearray and type(emitter.c.relocations) is list
             and type(emitter.symbols) is list and type(emitter.exports) is list
             and emitter.c.scratch_registers == {'r10': 'r10', 'r11': 'r11'}
             and emitter.c.move_immediate == 'movabs' and emitter.c.alu_immediate == 'imm32'
             and 'wrapper' not in vars(emitter),
             'the private Code state or wrapper hook is not canonical')
    selected.check()
    binding = _BoundBatch(selected, emitter, checked)
    method = MethodType(lambda self, fn: binding.invoke(self, fn), emitter)
    emitter.wrapper = method
    try:
        yield binding
        _require(binding.next_index == len(binding.functions),
                 'the emitter did not consume every original wrapper position')
    finally:
        changed = vars(emitter).get('wrapper') is not method
        # Restore only the exact private hook that this context installed.
        if not changed:
            del emitter.wrapper
        selected.check()
        _require(not changed, 'the private wrapper hook changed during emission')
