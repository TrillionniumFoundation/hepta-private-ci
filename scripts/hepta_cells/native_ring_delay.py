"""Frozen PUSH→READ or RESET macros settled by the original research owner.

Both calls are pure proposals. An exception after PUSH cannot publish half a
macro, and this component supplies no synthetic durable readback.
"""

from dataclasses import dataclass
import hashlib
import struct
import time

from .component_types import (Budget, CellError, ComponentIdentity, StepResult,
                              _bounded_json, _hex, _token, digest)
from .native_ring_runtime import (ABI, HEADER, LIMIT, MAGIC, MAX, OPCODES,
                                  NativeRingDelayRuntime, decode_checkpoint,
                                  initial_checkpoint)

IMPLEMENTATION = "hepta.native-ring-delay-owner.v1"
KERNEL = "hia_ring_delay_q24"
STATE_SCHEMA = "hepta.cell.ring-delay-state.v1"
COMMAND_SCHEMA = "hepta.cell.ring-delay-command.v1"


def state_digest(state):
    return digest(["hepta.cell.ring-delay-completed-macro.v1", state])


def initial_ring_state(identity, cell_id, episode_id, capacity, generation):
    _hex(identity)
    _token(cell_id)
    _token(episode_id)
    return dict(schema=STATE_SCHEMA, identity=identity,
                execution_binding=dict(schema="hepta.cell.ring-delay-execution.v1",
                                       cell_id=cell_id, episode_id=episode_id),
                macro_revision=0, macro_sequence=0,
                checkpoint_hex=initial_checkpoint(capacity, generation).hex())


def validate_ring_state(state, initial):
    if (type(state) is not dict or set(state) != set(initial)
            or any(state[key] != initial[key] for key in ("schema", "identity", "execution_binding"))
            or any(type(state[key]) is not int or not 0 <= state[key] <= MAX
                   for key in ("macro_revision", "macro_sequence"))
            or state["macro_sequence"] < state["macro_revision"]
            or (state["macro_revision"] == 0 and state != initial)
            or type(state["checkpoint_hex"]) is not str
            or len(state["checkpoint_hex"]) != len(initial["checkpoint_hex"])):
        raise CellError("ring state differs from its completed macro layout or binding")
    try:
        raw = bytes.fromhex(state["checkpoint_hex"])
    except ValueError as error:
        raise CellError("ring checkpoint is not hexadecimal") from error
    decoded = decode_checkpoint(raw)
    original = decode_checkpoint(bytes.fromhex(initial["checkpoint_hex"]))
    macro, revision = state["macro_revision"], decoded["revision"]
    if (raw.hex() != state["checkpoint_hex"]
            or (decoded["capacity"], decoded["generation"]) != (original["capacity"], original["generation"])
            or decoded["request_sequence"] != revision or not macro <= revision <= 2 * macro
            or decoded["memory_epoch"] != 2 * macro - revision + 1):
        raise CellError("ring checkpoint is not a completed PUSH-READ/RESET boundary")
    pushes, resets, capacity = revision - macro, 2 * macro - revision, decoded["capacity"]
    count, head = decoded["count"], decoded["head"]
    if ((resets == 0 and (count, head) != (min(pushes, capacity), pushes % capacity))
            or (resets > 0 and (count if count < capacity else capacity + head) > pushes)):
        raise CellError("ring history exceeds its completed macro PUSH count")
    return raw, decoded


class RingRejection(CellError):
    """A known refusal established before the first native call."""


@dataclass(frozen=True)
class RingStep:
    operation: str
    workspace: bytes


@dataclass(frozen=True)
class RingPlan:
    steps: tuple[RingStep, ...]
    source_state_digest: str
    macro_revision: int
    macro_sequence: int
    owner_epoch: int
    capacity: int
    lag: int
    input_json_bytes: int
    state_json_bytes: int

    @property
    def work_units(self):
        # Logical capacity-aware accounting, not hardware cycles or FLOPs.
        return 1 + (self.capacity + 1) * len(self.steps)


def ring_output(plan, next_digest, readout, operations, native_ns, wall_ns):
    return dict(accepted=True, reason="accepted", owner_epoch=plan.owner_epoch,
                source_state_digest=plan.source_state_digest, state_digest=next_digest,
                macro_revision=plan.macro_revision, macro_sequence=plan.macro_sequence,
                readout=readout, operations=operations,
                costs=dict(native_calls=len(plan.steps), native_ns=native_ns,
                           component_wall_ns=wall_ns, work_units=plan.work_units,
                           raw_checkpoint_bytes=64 + 4 * plan.capacity,
                           planned_command_bytes=72 * len(plan.steps),
                           max_active_native_abi_bytes=220 + 8 * plan.capacity,
                           max_active_ctypes_buffer_bytes=319 + 8 * plan.capacity,
                           input_json_bytes=plan.input_json_bytes,
                           state_json_bytes=plan.state_json_bytes))


def plan_ring_event(state, decoded, payload, owner_epoch, budget, lag):
    """Validate and reserve the entire macro before constructing any proposal."""
    fields = {"schema", "operation", "owner_epoch", "source_state_digest", "macro_sequence", "value_q24"}
    if (type(budget) is not Budget or type(owner_epoch) is not int or not 0 <= owner_epoch <= MAX
            or type(lag) is not int or not 0 <= lag < decoded["capacity"]
            or type(payload) is not dict or set(payload) != fields or payload["schema"] != COMMAND_SCHEMA
            or type(payload["operation"]) is not str or payload["operation"] not in ("push_read", "reset")
            or type(payload["owner_epoch"]) is not int or not 0 <= payload["owner_epoch"] <= MAX
            or type(payload["macro_sequence"]) is not int or not 1 <= payload["macro_sequence"] <= MAX
            or type(payload["value_q24"]) is not int or abs(payload["value_q24"]) > LIMIT
            or (payload["operation"] == "reset" and payload["value_q24"] != 0)):
        raise RingRejection("invalid_macro_frame")
    try:
        _hex(payload["source_state_digest"])
        input_bytes = len(_bounded_json(payload, budget.max_input_bytes).encode())
    except CellError as error:
        raise RingRejection("invalid_macro_encoding_or_input_budget") from error
    for reason, matches in (("stale_owner_epoch", payload["owner_epoch"] == owner_epoch),
                            ("stale_state", payload["source_state_digest"] == state_digest(state)),
                            ("stale_macro_sequence", payload["macro_sequence"] > state["macro_sequence"])):
        if not matches:
            raise RingRejection(reason)
    if state["macro_revision"] == MAX:
        raise RingRejection("macro_counter_exhausted")
    operations = ("push", "read") if payload["operation"] == "push_read" else ("reset",)
    if (decoded["revision"] > MAX - len(operations)
            or decoded["request_sequence"] > MAX - len(operations)
            or (operations == ("reset",) and decoded["memory_epoch"] == MAX)):
        raise RingRejection("kernel_counter_exhausted")
    epoch, revision = decoded["memory_epoch"], decoded["revision"]
    steps = []
    for operation in operations:
        target = epoch + (operation == "reset")
        command = HEADER.pack(MAGIC, OPCODES[operation], decoded["generation"], epoch,
                              revision, revision + 1, target, lag if operation == "read" else 0)
        command += struct.pack("<iI", payload["value_q24"] if operation == "push" else 0, 0)
        steps.append(RingStep(operation, command))
        epoch, revision = target, revision + 1
    size_probe = dict(state, macro_revision=state["macro_revision"] + 1,
                      macro_sequence=payload["macro_sequence"])
    try:
        state_bytes = len(_bounded_json(size_probe, budget.max_state_bytes).encode())
        plan = RingPlan(tuple(steps), state_digest(state), size_probe["macro_revision"],
                        payload["macro_sequence"], owner_epoch, decoded["capacity"], lag,
                        input_bytes, state_bytes)
        if plan.work_units > budget.max_work_units:
            raise CellError("work budget")
        readout = (dict(valid=False, memory_epoch=MAX, lag=lag, value_q24=-LIMIT)
                   if payload["operation"] == "push_read" else None)
        records = [dict(operation=item.operation, source_checkpoint_sha256="f" * 64,
                        checkpoint_sha256="f" * 64, native_status=84 + 4 * plan.capacity) for item in steps]
        _bounded_json(ring_output(plan, "f" * 64, readout, records, MAX, MAX), budget.max_output_bytes)
    except CellError as error:
        raise RingRejection("work_or_serialization_budget") from error
    return plan


@dataclass(frozen=True)
class NativeRingDelayComponent:
    runtime: NativeRingDelayRuntime
    cell_id: str
    episode_id: str
    capacity: int = 5
    lag: int = 4
    kernel_generation: int = 1

    def __post_init__(self):
        if type(self.runtime) is not NativeRingDelayRuntime:
            raise CellError("ring delay requires the exact native runtime")
        initial_ring_state(digest(["ring-layout-validation"]), self.cell_id, self.episode_id,
                           self.capacity, self.kernel_generation)
        if type(self.lag) is not int or not 0 <= self.lag < self.capacity:
            raise CellError("ring delay lag is outside its frozen capacity")

    @property
    def identity(self):
        return ComponentIdentity(IMPLEMENTATION,
            digest(dict(abi=ABI, capacity=self.capacity, lag=self.lag,
                        generation=self.kernel_generation, macro_profile="push-read-or-reset.v1")),
            configuration_digest=digest(dict(library_sha256=self.runtime.library_sha256,
                                             state_schema=STATE_SCHEMA, value_encoding="signed-i32-q24-exact")))

    @property
    def execution_binding(self):
        return dict(schema="hepta.cell.ring-delay-execution.v1", cell_id=self.cell_id, episode_id=self.episode_id)

    def initial_state(self):
        return initial_ring_state(self.identity.digest, self.cell_id, self.episode_id,
                                  self.capacity, self.kernel_generation)

    def _native_proposal(self, step, source):
        return self.runtime.transition(source, step.workspace)

    def step(self, payload, state, context):
        started = time.perf_counter_ns()
        if (context.identity != self.identity or context.partition.cell_id != self.cell_id
                or context.partition.run_id != self.episode_id):
            raise CellError("ring delay context differs from its frozen cell/run")
        raw, decoded = validate_ring_state(state, self.initial_state())
        try:
            plan = plan_ring_event(state, decoded, payload, context.epoch, context.budget, self.lag)
        except RingRejection as error:
            output = dict(accepted=False, reason=str(error), owner_epoch=context.epoch,
                          source_state_digest=state_digest(state), native_calls=0)
            _bounded_json(output, context.budget.max_output_bytes)
            return StepResult(output, state, 1)
        native_started, calls_started = self.runtime.native_ns, self.runtime.calls
        operations, readout = [], None
        for item in plan.steps:
            source = raw
            status, output = self._native_proposal(item, source)
            if status != 84 + 4 * self.capacity:
                raise CellError("preflighted ring proposal did not complete")
            raw = output[16:80 + 4 * self.capacity]
            operations.append(dict(operation=item.operation, source_checkpoint_sha256=hashlib.sha256(source).hexdigest(),
                                   checkpoint_sha256=hashlib.sha256(raw).hexdigest(), native_status=status))
            if item.operation == "read":
                valid, epoch = struct.unpack_from("<QQ", output)
                value = struct.unpack_from("<i", output, 80 + 4 * self.capacity)[0]
                readout = dict(valid=bool(valid), memory_epoch=epoch, lag=self.lag, value_q24=value)
        next_state = dict(state, macro_revision=plan.macro_revision, macro_sequence=plan.macro_sequence,
                          checkpoint_hex=raw.hex())
        validate_ring_state(next_state, self.initial_state())
        native_ns, wall_ns = self.runtime.native_ns - native_started, time.perf_counter_ns() - started
        if (self.runtime.calls - calls_started != len(plan.steps)
                or not 0 <= native_ns <= MAX or not 0 <= wall_ns <= MAX):
            raise CellError("ring accounting changed during its serialized macro")
        output = ring_output(plan, state_digest(next_state), readout, operations, native_ns, wall_ns)
        _bounded_json(next_state, context.budget.max_state_bytes)
        _bounded_json(output, context.budget.max_output_bytes)
        return StepResult(output, next_state, plan.work_units)
