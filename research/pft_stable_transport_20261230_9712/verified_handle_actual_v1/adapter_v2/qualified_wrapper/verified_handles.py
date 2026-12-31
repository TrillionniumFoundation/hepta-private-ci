"""Verified-record wrapper: trusted serial calls, immutable ledger semantics."""
from dataclasses import asdict
import hashlib
import json
import time
from legacy_bindings import affine_exact as ex, ledger_model as model
from legacy_bindings import envelope_ledger as ledger, ledger_codec as codec
from legacy_bindings import binding_for_context_digest
from handle_records import (ArenaLimits, StateHandle, AdditionHandle, RemovalHandle,
    _mint, _AdditionRecord, _RemovalRecord, _StateRecord, _Registry, _Outcome,
    _Meter, _lookup)

_CLOSED = object()


def _perform(limits, trace, name, calculate, arena=None):
    if trace is not None and (type(trace) is not dict or trace):
        raise ex.Rejected("trace must be None or an empty ordinary dict")
    target = {} if trace is None else trace
    target.update(api=name, status="running", completed=False,
                  registry_committed=False, error_type=None, error=None,
                  precommit_wall_seconds=None, precommit_cpu_seconds=None)
    t0, c0 = time.monotonic(), time.process_time()
    meter = _Meter(target, limits.max_wrapper_units)
    entered = False
    try:
        try:
            if arena is not None:
                if arena._root is _CLOSED:
                    raise ex.Rejected("Arena is closed")
                if arena._busy:
                    raise ex.Rejected("serial non-reentrant calls required")
                arena._busy = True
                entered = True
            outcome = calculate(meter)
            if type(outcome) is not _Outcome:
                raise RuntimeError("internal outcome type")
            if outcome.root is not None:
                if arena is None or (type(outcome.root) is not _Registry and
                                     outcome.root is not _CLOSED):
                    raise RuntimeError("internal registry type")
            meter.begin("return_preparation")
            meter.end("return_preparation")
            target["precommit_wall_seconds"] = time.monotonic() - t0
            target["precommit_cpu_seconds"] = time.process_time() - c0
        except BaseException as error:
            target.update(status="rejected", error_type=type(error).__name__,
                          error=str(error),
                          precommit_wall_seconds=time.monotonic() - t0,
                          precommit_cpu_seconds=time.process_time() - c0)
            raise
        # All controlled rejection/capacity/allocation work precedes publication.
        if outcome.root is not None:
            arena._root = outcome.root
            target["registry_committed"] = True
        target["status"] = "completed"
        target["completed"] = True
        return outcome.value
    finally:
        if entered:
            arena._busy = False


def _legacy(meter, name, calculate, budget, *, existing_trace=False):
    trace = {"api": name, "status": "not_started", "completed": False,
             "call_entered": False}
    meter.trace["legacy_calls"].append(trace)
    try:
        meter.begin("legacy_call")
        trace["status"], trace["call_entered"] = "running", True
        if existing_trace:
            detail = {}
            trace["detail"] = detail
            answer = calculate(detail)
        else:
            detail = trace
            work = ex.Work(budget, detail)
            answer = calculate(work)
        trace.update(status="completed", completed=True)
        meter.end("legacy_call")
        return answer, detail
    except BaseException as error:
        trace.update(status="rejected", error_type=type(error).__name__, error=str(error))
        raise


def _parse(raw, limits, meter, context_budget=None):
    meter.begin("json_parse")
    if type(raw) is not bytes:
        raise ex.Rejected("external input must be exact bytes")
    meter.observe("input_bytes_observed", len(raw))
    cap = limits.max_input_bytes
    if context_budget is not None:
        cap = min(cap, context_budget.max_raw_bytes)
    if len(raw) > cap:
        raise ex.BudgetRejected("raw input byte cap exceeded")
    answer = json.loads(raw.decode("utf-8"))
    meter.end("json_parse")
    return answer


def _state_size(detail, budget):
    work = detail.get("work", {})
    size = work.get("encoded_state_bytes")
    if (work.get("state_encoding_completed") != 1 or type(size) is not int
            or not 1 <= size <= budget.max_state_bytes):
        raise RuntimeError("legacy State encoding trace is not one bounded encoding")
    return size


class Arena:
    __slots__ = ("_owner", "_root", "_context", "_limits", "_busy", "_binding")

    def __new__(cls, *args, **kwargs):
        raise TypeError("use Arena.open")

    @classmethod
    def open(cls, context_bytes, *, binding, limits=None, trace=None):
        if cls is not Arena:
            raise ex.Rejected("exact Arena type required")
        limits = ArenaLimits() if limits is None else limits
        if type(limits) is not ArenaLimits:
            raise ex.Rejected("exact ArenaLimits required")
        def calculate(m):
            data = _parse(context_bytes, limits, m)
            codec.shape(data, ("identities", "rows", "domain", "budget"), "context")
            m.begin("context_budget_decode")
            budget = codec.budget_object(data["budget"])
            m.end("context_budget_decode")
            if len(context_bytes) > budget.max_raw_bytes:
                raise ex.BudgetRejected("Context raw input byte cap exceeded")
            context, unused = _legacy(m, "read_context",
                lambda w: codec.read_context(data, w), budget)
            m.begin("context_binding")
            wire = model.canonical_json(model.context_wire(context))
            m.observe("context_canonical_bytes_encoded", len(wire))
            expected = binding_for_context_digest(hashlib.sha256(wire).hexdigest(), asdict(limits))
            if type(binding) is not dict or set(binding) != set(expected):
                raise ex.Rejected("wrapper binding fields")
            if any(type(k) is not str or type(v) is not str for k, v in binding.items()):
                raise ex.Rejected("wrapper binding exact strings required")
            if binding != expected:
                raise ex.Rejected("wrapper or canonical Context binding mismatch")
            m.end("context_binding")
            obj = object.__new__(Arena)
            obj._owner, obj._root = object(), _Registry()
            obj._context, obj._limits, obj._busy = context, limits, False
            obj._binding = tuple(sorted(expected.items()))
            return _Outcome(obj)
        return _perform(limits, trace, "Arena.open", calculate)

    def _run(self, name, trace, calculate):
        if type(self) is not Arena:
            raise ex.Rejected("exact Arena required")
        return _perform(self._limits, trace, name, calculate, self)

    def _record(self, handle, kind, meter):
        meter.begin("handle_validation")
        if type(handle) is not kind or getattr(handle, "_owner", None) is not self._owner:
            raise ex.Rejected("foreign or wrong-kind handle")
        slot = getattr(handle, "_slot", None)
        if type(slot) is not int:
            raise ex.Rejected("handle slot must be exact int")
        records = {StateHandle: self._root.states,
                   AdditionHandle: self._root.additions,
                   RemovalHandle: self._root.removals}[kind]
        if not 0 <= slot < len(records) or records[slot].handle is not handle:
            raise ex.Rejected("unregistered, copied, or stale handle")
        meter.end("handle_validation")
        return records[slot]

    def _stage_addition(self, records, used_bytes, addition, meter):
        meter.begin("payload_identity_encoding")
        identity = model.canonical_json(model.addition_payload(addition))
        meter.observe("payload_identity_bytes_encoded", len(identity))
        meter.end("payload_identity_encoding")
        for slot, record in enumerate(records):
            meter.begin("payload_equality")
            meter.observe("payload_equality_operand_bytes", len(identity) + len(record.identity))
            same = identity == record.identity
            meter.end("payload_equality")
            if same:
                return slot, used_bytes
        meter.begin("addition_capacity")
        if len(records) >= self._limits.max_additions:
            raise ex.BudgetRejected("Arena Addition slot cap exceeded")
        size = used_bytes + len(identity)
        if size > self._limits.max_payload_cache_bytes:
            raise ex.BudgetRejected("Arena payload cache byte cap exceeded")
        meter.end("addition_capacity")
        value = model.Addition(self._context, addition.tag, addition.origin,
                               addition.raw_sha256, addition.columns)
        slot = len(records)
        records.append(_AdditionRecord(_mint(AdditionHandle, self._owner, slot),
                                       value, identity))
        meter.begin("addition_record_created")
        meter.end("addition_record_created")
        return slot, size

    def _state_outcome(self, state, encoded_bytes, additions, payload_bytes,
                       index, meter, *, empty=False):
        old = self._root
        meter.begin("state_capacity")
        if len(old.states) >= self._limits.max_states:
            raise ex.BudgetRejected("Arena State slot cap exceeded")
        charged = old.state_charge_bytes + encoded_bytes
        if charged > self._limits.max_state_charge_bytes:
            raise ex.BudgetRejected("Arena cumulative State byte charge cap exceeded")
        meter.end("state_capacity")
        slot = len(old.states)
        handle = _mint(StateHandle, self._owner, slot)
        record = _StateRecord(handle, state, index, encoded_bytes)
        meter.begin("registry_state_reference_copy", len(old.states) + 1)
        states = old.states + (record,)
        meter.end("registry_state_reference_copy", len(states))
        root = _Registry(additions, old.removals, states, payload_bytes, charged,
                         slot if empty else old.empty_slot)
        meter.observe("state_byte_charge_proposed", encoded_bytes)
        return _Outcome(handle, root)

    def empty_state(self, *, trace=None):
        def calculate(m):
            if self._root.empty_slot is not None:
                m.begin("empty_record_lookup")
                handle = self._root.states[self._root.empty_slot].handle
                m.end("empty_record_lookup")
                return _Outcome(handle)
            value, detail = _legacy(m, "empty",
                lambda t: ledger.empty(self._context, trace=t),
                self._context.budget, existing_trace=True)
            return self._state_outcome(value, _state_size(detail, self._context.budget),
                self._root.additions, self._root.payload_bytes, (), m, empty=True)
        return self._run("Arena.empty_state", trace, calculate)

    def admit_message_json(self, raw, *, trace=None):
        def calculate(m):
            data = _parse(raw, self._limits, m, self._context.budget)
            value, unused = _legacy(m, "restore_message",
                lambda t: codec.restore_message(data, self._context, trace=t),
                self._context.budget, existing_trace=True)
            old = self._root
            if type(value) is model.Addition:
                m.begin("addition_reference_copy", len(old.additions))
                records = list(old.additions)
                m.end("addition_reference_copy", len(records))
                slot, size = self._stage_addition(records, old.payload_bytes, value, m)
                if len(records) == len(old.additions):
                    return _Outcome(old.additions[slot].handle)
                m.begin("addition_reference_copy", len(records))
                additions = tuple(records)
                m.end("addition_reference_copy", len(additions))
                root = _Registry(additions, old.removals, old.states, size,
                                 old.state_charge_bytes, old.empty_slot)
                return _Outcome(additions[slot].handle, root)
            if type(value) is not model.Removal:
                raise RuntimeError("legacy returned unknown message")
            for record in old.removals:
                m.begin("removal_equality")
                same = record.tag == value.tag
                m.end("removal_equality")
                if same:
                    return _Outcome(record.handle)
            m.begin("removal_capacity")
            if len(old.removals) >= self._limits.max_removals:
                raise ex.BudgetRejected("Arena Removal slot cap exceeded")
            m.end("removal_capacity")
            handle = _mint(RemovalHandle, self._owner, len(old.removals))
            m.begin("removal_reference_copy", len(old.removals) + 1)
            removals = old.removals + (_RemovalRecord(handle, value.tag),)
            m.end("removal_reference_copy", len(removals))
            return _Outcome(handle, _Registry(old.additions, removals, old.states,
                old.payload_bytes, old.state_charge_bytes, old.empty_slot))
        return self._run("Arena.admit_message_json", trace, calculate)

    def admit_state_json(self, raw, *, trace=None):
        def calculate(m):
            data = _parse(raw, self._limits, m, self._context.budget)
            value, detail = _legacy(m, "restore_state",
                lambda t: codec.restore_state(data, expected_context=self._context, trace=t),
                self._context.budget, existing_trace=True)
            m.begin("addition_reference_copy", len(self._root.additions))
            staged = list(self._root.additions)
            m.end("addition_reference_copy", len(staged))
            used = self._root.payload_bytes
            pairs, values = [], []
            for addition in value.additions:
                slot, used = self._stage_addition(staged, used, addition, m)
                pairs.append((addition.tag, slot))
                values.append(staged[slot].value)
                m.begin("state_index_record")
                m.end("state_index_record")
            m.begin("addition_reference_copy", len(staged))
            additions = tuple(staged)
            m.end("addition_reference_copy", len(additions))
            normalized = model.State(self._context, tuple(values),
                                     value.tombstones, value.visible)
            return self._state_outcome(normalized,
                _state_size(detail, self._context.budget), additions, used, tuple(pairs), m)
        return self._run("Arena.admit_state_json", trace, calculate)

    def apply(self, state_handle, message_handle, *, trace=None):
        def calculate(m):
            state = self._record(state_handle, StateHandle, m)
            kind = type(message_handle)
            if kind not in (AdditionHandle, RemovalHandle):
                raise ex.Rejected("Addition or Removal handle required")
            message = self._record(message_handle, kind, m)
            if kind is AdditionHandle:
                tag = message.value.tag
                prior = _lookup(state.index, tag, m)
                if prior is not None:
                    if prior != message_handle._slot:
                        raise ledger.ConflictRejected("same tag has a different immutable payload")
                    return _Outcome(state_handle)
            else:
                tag = message.tag
                lo, hi = 0, len(state.value.tombstones)
                while lo < hi:
                    mid = (lo + hi) // 2
                    current = state.value.tombstones[mid]
                    m.begin("tag_comparison")
                    same = current == tag
                    m.end("tag_comparison")
                    if same:
                        return _Outcome(state_handle)
                    m.begin("tag_comparison")
                    less = current < tag
                    m.end("tag_comparison")
                    if less: lo = mid + 1
                    else: hi = mid
            m.begin("state_history_copy", len(state.index) + len(state.value.tombstones))
            slots = dict(state.index)
            tombstones = set(state.value.tombstones)
            m.end("state_history_copy", len(state.index) + len(tombstones))
            if kind is AdditionHandle:
                slots[tag] = message_handle._slot
            else:
                tombstones.add(tag)
            m.begin("addition_mapping_copy", len(slots))
            additions = {name: self._root.additions[slot].value for name, slot in slots.items()}
            m.end("addition_mapping_copy", len(additions))
            value, detail = _legacy(m, "assemble",
                lambda w: ledger.assemble(self._context, additions, tombstones, w),
                self._context.budget)
            m.begin("state_index_record", len(value.additions))
            index = tuple((a.tag, slots[a.tag]) for a in value.additions)
            m.end("state_index_record", len(index))
            return self._state_outcome(value, _state_size(detail, self._context.budget),
                self._root.additions, self._root.payload_bytes, index, m)
        return self._run("Arena.apply", trace, calculate)

    def export_state_json(self, handle, *, trace=None):
        def calculate(m):
            record = self._record(handle, StateHandle, m)
            raw, unused = _legacy(m, "checked_state_bytes",
                lambda w: model.checked_state_bytes(record.value, w), self._context.budget)
            if len(raw) != record.encoded_bytes:
                raise RuntimeError("recorded canonical State length changed")
            m.observe("output_bytes_encoded", len(raw))
            return _Outcome(raw)
        return self._run("Arena.export_state_json", trace, calculate)

    def usage(self, *, trace=None):
        def calculate(m):
            root = self._root
            return _Outcome(dict(states=len(root.states), additions=len(root.additions),
                removals=len(root.removals), payload_cache_bytes=root.payload_bytes,
                state_byte_charge=root.state_charge_bytes, empty_registered=root.empty_slot is not None))
        return self._run("Arena.usage", trace, calculate)

    def close(self, *, trace=None):
        return self._run("Arena.close", trace, lambda m: _Outcome(None, _CLOSED))
