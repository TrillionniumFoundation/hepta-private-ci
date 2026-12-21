"""Two independent HIA registers proposed and committed by one original owner.

Every macro is fully preflighted before its first native call. Only CellOwner
settles the complete pair; a partial native execution has no durable readback.
"""

from dataclasses import dataclass
import hashlib
import struct
import time

from .component_types import (Budget, CellError, ComponentIdentity, StepResult,
                              _bounded_json, _hex, _token, digest)
from .native_persistent_runtime import (ABI, HEADER, LIMIT, MAX, OPCODES,
                                        NativePersistentRuntime, decode_checkpoint,
                                        initial_checkpoint)

IMPLEMENTATION = "hepta.native-persistent-pair.v1"
KERNEL = "hia_first_latest_pair_q24"
STATE_SCHEMA = "hepta.cell.persistent-pair-state.v1"
COMMAND_SCHEMA = "hepta.cell.persistent-pair-command.v1"
SLOTS = ("first", "latest")


def pair_digest(state):
    return digest(["hepta.cell.ordered-persistent-pair.v1", state])


def initial_pair_state(identity, cell_id, episode_id, generations):
    _hex(identity)
    _token(cell_id)
    _token(episode_id)
    if type(generations) is not tuple or len(generations) != 2:
        raise CellError("pair generations require two ordered immutable values")
    return dict(schema=STATE_SCHEMA, identity=identity,
                execution_binding=dict(schema="hepta.cell.persistent-pair-execution.v1",
                                       cell_id=cell_id, episode_id=episode_id),
                macro_revision=0, macro_sequence=0,
                **{f"{slot}_checkpoint_hex": initial_checkpoint(1, generation).hex()
                   for slot, generation in zip(SLOTS, generations, strict=True)})


def validate_pair_state(state, initial):
    if (type(state) is not dict or set(state) != set(initial)
            or any(state[key] != initial[key] for key in ("schema", "identity", "execution_binding"))
            or any(type(state[key]) is not int or not 0 <= state[key] <= MAX
                   for key in ("macro_revision", "macro_sequence"))
            or state["macro_sequence"] < state["macro_revision"]
            or (state["macro_revision"] == 0 and state != initial)):
        raise CellError("pair state differs from its retained layout or binding")
    raw, decoded = {}, {}
    for slot, maximum_steps in zip(SLOTS, (3, 4), strict=True):
        encoded = state[f"{slot}_checkpoint_hex"]
        if type(encoded) is not str or len(encoded) != 136:
            raise CellError("pair checkpoint must be one canonical width-one frame")
        try:
            raw[slot] = bytes.fromhex(encoded)
        except ValueError as error:
            raise CellError("pair checkpoint is not hexadecimal") from error
        value = decoded[slot] = decode_checkpoint(raw[slot])
        original = decode_checkpoint(bytes.fromhex(initial[f"{slot}_checkpoint_hex"]))
        if (raw[slot].hex() != encoded or value["width"] != 1
                or value["generation"] != original["generation"]
                or value["request_sequence"] != value["revision"]
                or value["revision"] > maximum_steps * state["macro_revision"]):
            raise CellError("pair checkpoint differs from its admitted kernel history")
    if (decoded["first"]["present"] != decoded["latest"]["present"]
            or decoded["first"]["memory_epoch"] > decoded["latest"]["memory_epoch"]):
        raise CellError("pair is not a completed first/latest macro boundary")
    return raw, decoded


class PairRejection(CellError):
    """Known preflight refusal, before any native proposal is attempted."""


@dataclass(frozen=True)
class PairStep:
    slot: str
    operation: str
    stage: str
    workspace: bytes


@dataclass(frozen=True)
class PairPlan:
    steps: tuple[PairStep, ...]
    source_pair_digest: str
    macro_revision: int
    macro_sequence: int
    owner_epoch: int
    read_first: bool
    read_latest: bool
    input_json_bytes: int
    state_json_bytes: int

    @property
    def work_units(self):
        return 1 + 2 * len(self.steps)


def pair_output(plan, next_digest, readouts, operations, native_ns, wall_ns):
    return dict(accepted=True, reason="accepted", owner_epoch=plan.owner_epoch,
                source_pair_digest=plan.source_pair_digest, pair_digest=next_digest,
                macro_revision=plan.macro_revision, macro_sequence=plan.macro_sequence,
                readouts=readouts, operations=operations,
                costs=dict(native_calls=len(plan.steps), native_ns=native_ns,
                           component_wall_ns=wall_ns, work_units=plan.work_units,
                           raw_pair_checkpoint_bytes=136,
                           planned_command_bytes=68 * len(plan.steps),
                           max_active_native_abi_bytes=224 if plan.steps else 0,
                           max_active_ctypes_buffer_bytes=323 if plan.steps else 0,
                           input_json_bytes=plan.input_json_bytes,
                           state_json_bytes=plan.state_json_bytes))


def plan_pair_event(state, decoded, payload, owner_epoch, budget):
    """Pure preflight: validates the entire macro and constructs every command."""
    fields = {"schema", "owner_epoch", "source_pair_digest", "macro_sequence",
              "global_reset", "write", "value_q24", "read_first", "read_latest"}
    if (type(budget) is not Budget or type(owner_epoch) is not int or not 0 <= owner_epoch <= MAX
            or type(payload) is not dict or set(payload) != fields or payload["schema"] != COMMAND_SCHEMA
            or any(type(payload[key]) is not bool for key in ("global_reset", "write", "read_first", "read_latest"))
            or type(payload["owner_epoch"]) is not int or not 0 <= payload["owner_epoch"] <= MAX
            or type(payload["macro_sequence"]) is not int or not 1 <= payload["macro_sequence"] <= MAX
            or type(payload["value_q24"]) is not int or abs(payload["value_q24"]) > LIMIT):
        raise PairRejection("invalid_macro_frame")
    try:
        _hex(payload["source_pair_digest"])
        input_bytes = len(_bounded_json(payload, budget.max_input_bytes).encode())
    except CellError as error:
        raise PairRejection("invalid_macro_encoding_or_input_budget") from error
    for reason, accepted in (("stale_owner_epoch", payload["owner_epoch"] == owner_epoch),
                             ("stale_pair", payload["source_pair_digest"] == pair_digest(state)),
                             ("stale_macro_sequence", payload["macro_sequence"] > state["macro_sequence"])):
        if not accepted:
            raise PairRejection(reason)
    if state["macro_revision"] == MAX:
        raise PairRejection("macro_counter_exhausted")
    schedule = []
    if payload["global_reset"]:
        schedule.extend((slot, "reset", "global-reset") for slot in SLOTS)
    if payload["write"]:
        if payload["global_reset"] or not decoded["first"]["present"]:
            schedule.append(("first", "write", "first-write"))
        schedule.extend((("latest", "reset", "latest-reset"), ("latest", "write", "latest-write")))
    schedule.extend((slot, "read", "read") for slot in SLOTS if payload[f"read_{slot}"])
    metadata = {slot: dict(decoded[slot]) for slot in SLOTS}
    steps = []
    for slot, operation, stage in schedule:
        value = metadata[slot]
        if value["revision"] == MAX or (operation == "reset" and value["memory_epoch"] == MAX):
            raise PairRejection("kernel_counter_exhausted")
        target = value["memory_epoch"] + (operation == "reset")
        workspace = HEADER.pack(1, OPCODES[operation], value["generation"], value["memory_epoch"],
                                value["revision"], value["revision"] + 1, target, 0)
        workspace += struct.pack("<i", payload["value_q24"] if operation == "write" else 0)
        steps.append(PairStep(slot, operation, stage, workspace))
        value.update(memory_epoch=target, revision=value["revision"] + 1)
    size_probe = dict(state, macro_revision=state["macro_revision"] + 1,
                      macro_sequence=payload["macro_sequence"])
    try:
        state_bytes = len(_bounded_json(size_probe, budget.max_state_bytes).encode())
        plan = PairPlan(tuple(steps), pair_digest(state), size_probe["macro_revision"],
                        payload["macro_sequence"], owner_epoch, payload["read_first"],
                        payload["read_latest"], input_bytes, state_bytes)
        if plan.work_units > budget.max_work_units:
            raise CellError("work budget")
        readouts = {slot: dict(valid=False, memory_epoch=MAX, value_q24=-LIMIT)
                    if payload[f"read_{slot}"] else None for slot in SLOTS}
        operations = [dict(slot=item.slot, operation=item.operation, stage=item.stage,
                           source_checkpoint_sha256="f" * 64, checkpoint_sha256="f" * 64,
                           native_status=88) for item in steps]
        _bounded_json(pair_output(plan, "f" * 64, readouts, operations, MAX, MAX), budget.max_output_bytes)
    except CellError as error:
        raise PairRejection("work_or_serialization_budget") from error
    return plan


@dataclass(frozen=True)
class NativePersistentPairComponent:
    runtime: NativePersistentRuntime
    cell_id: str
    episode_id: str
    generations: tuple[int, int] = (1, 1)

    def __post_init__(self):
        if type(self.runtime) is not NativePersistentRuntime:
            raise CellError("persistent pair requires the exact native runtime")
        initial_pair_state(digest(["pair-layout-validation"]), self.cell_id, self.episode_id, self.generations)

    @property
    def identity(self):
        return ComponentIdentity(IMPLEMENTATION,
            digest(dict(abi=ABI, widths=[1, 1], generations=list(self.generations), slots=list(SLOTS),
                        schedule="global-reset-both; first-write-once; latest-reset-write; optional-reads.v1")),
            configuration_digest=digest(dict(library_sha256=self.runtime.library_sha256,
                                             state_schema=STATE_SCHEMA, value_encoding="signed-i32-q24-exact")))

    @property
    def execution_binding(self):
        return dict(schema="hepta.cell.persistent-pair-execution.v1",
                    cell_id=self.cell_id, episode_id=self.episode_id)

    def initial_state(self):
        return initial_pair_state(self.identity.digest, self.cell_id, self.episode_id, self.generations)

    def _native_proposal(self, step, source):
        return self.runtime.transition(source, step.workspace)

    def step(self, payload, state, context):
        started = time.perf_counter_ns()
        if (context.identity != self.identity or context.partition.cell_id != self.cell_id
                or context.partition.run_id != self.episode_id):
            raise CellError("persistent pair context differs from its frozen cell/run")
        raw, decoded = validate_pair_state(state, self.initial_state())
        try:
            plan = plan_pair_event(state, decoded, payload, context.epoch, context.budget)
        except PairRejection as error:
            output = dict(accepted=False, reason=str(error), owner_epoch=context.epoch,
                          source_pair_digest=pair_digest(state), native_calls=0)
            _bounded_json(output, context.budget.max_output_bytes)
            return StepResult(output, state, 1)
        native_started = self.runtime.native_ns
        calls_started = self.runtime.calls
        operations, readouts = [], {slot: None for slot in SLOTS}
        for item in plan.steps:
            source = raw[item.slot]
            status, output = self._native_proposal(item, source)
            if status != 88:
                raise CellError("preflighted pair native proposal did not complete")
            raw[item.slot] = output[16:84]
            operations.append(dict(slot=item.slot, operation=item.operation, stage=item.stage,
                                   source_checkpoint_sha256=hashlib.sha256(source).hexdigest(),
                                   checkpoint_sha256=hashlib.sha256(raw[item.slot]).hexdigest(), native_status=status))
            if item.operation == "read":
                valid, epoch = struct.unpack_from("<QQ", output)
                retained = decode_checkpoint(raw[item.slot])
                value = struct.unpack_from("<i", output, 84)[0]
                if (valid != retained["present"] or epoch != retained["memory_epoch"]
                        or value != retained["values_q24"][0]):
                    raise CellError("pair native read differs from its proposed checkpoint")
                readouts[item.slot] = dict(valid=bool(valid), memory_epoch=epoch, value_q24=value)
        next_state = dict(state, macro_revision=plan.macro_revision, macro_sequence=plan.macro_sequence,
                          **{f"{slot}_checkpoint_hex": raw[slot].hex() for slot in SLOTS})
        validate_pair_state(next_state, self.initial_state())
        native_ns, wall_ns = self.runtime.native_ns - native_started, time.perf_counter_ns() - started
        if (self.runtime.calls - calls_started != len(plan.steps)
                or not 0 <= native_ns <= MAX or not 0 <= wall_ns <= MAX):
            raise CellError("pair native accounting changed during its serialized macro")
        output = pair_output(plan, pair_digest(next_state), readouts, operations, native_ns, wall_ns)
        _bounded_json(next_state, context.budget.max_state_bytes)
        _bounded_json(output, context.budget.max_output_bytes)
        return StepResult(output, next_state, plan.work_units)
