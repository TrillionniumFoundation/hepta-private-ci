"""Frozen exact first-cue memory in the original research SQLite CellOwner.

The runtime produces a proposal. Only CellOwner commits its state and receipt.
Kernel generation, memory reset epoch and owner lifecycle epoch are distinct.
"""

from dataclasses import dataclass
import hashlib
import struct

from .component_types import CellError, ComponentIdentity, StepResult, _hex, _token, digest
from .native_persistent_runtime import (ABI, HEADER, LIMIT, MAX, OPCODES, REJECTIONS,
                                        NativePersistentRuntime, decode_checkpoint,
                                        initial_checkpoint)

IMPLEMENTATION = "hepta.native-persistent-memory.v1"
STATE_SCHEMA = "hepta.cell.persistent-memory-state.v1"
COMMAND_SCHEMA = "hepta.cell.persistent-memory-command.v1"
KERNEL = "hia_first_cue_q24"


@dataclass(frozen=True)
class NativePersistentMemoryComponent:
    runtime: NativePersistentRuntime
    cell_id: str
    episode_id: str
    width: int
    kernel_generation: int = 1

    def __post_init__(self):
        _token(self.cell_id)
        _token(self.episode_id)
        if type(self.runtime) is not NativePersistentRuntime:
            raise CellError("persistent memory requires the exact native runtime")
        initial_checkpoint(self.width, self.kernel_generation)

    @property
    def identity(self):
        return ComponentIdentity(
            IMPLEMENTATION,
            digest(dict(abi=ABI, width=self.width, kernel_generation=self.kernel_generation,
                        write_policy="first-write-per-explicit-memory-epoch")),
            configuration_digest=digest(dict(library_sha256=self.runtime.library_sha256,
                                             state_schema=STATE_SCHEMA, value_encoding="signed-i32-q24-exact")),
        )

    @property
    def execution_binding(self):
        return dict(schema="hepta.cell.persistent-memory-execution.v1",
                    cell_id=self.cell_id, episode_id=self.episode_id)

    def initial_state(self):
        return dict(schema=STATE_SCHEMA, identity=self.identity.digest,
                    execution_binding=self.execution_binding,
                    checkpoint_hex=initial_checkpoint(self.width, self.kernel_generation).hex())

    def _state(self, state, context):
        if (type(state) is not dict or set(state) != set(self.initial_state())
                or state["schema"] != STATE_SCHEMA or state["identity"] != self.identity.digest
                or state["execution_binding"] != self.execution_binding
                or context.identity != self.identity or context.partition.cell_id != self.cell_id
                or context.partition.run_id != self.episode_id
                or type(context.epoch) is not int or not 0 <= context.epoch <= MAX
                or type(state["checkpoint_hex"]) is not str
                or len(state["checkpoint_hex"]) != 2 * (64 + 4 * self.width)):
            raise CellError("persistent state differs from its retained identity or run")
        try:
            raw = bytes.fromhex(state["checkpoint_hex"])
        except ValueError as error:
            raise CellError("persistent checkpoint encoding is invalid") from error
        decoded = decode_checkpoint(raw)
        if (raw.hex() != state["checkpoint_hex"]
                or (decoded["width"], decoded["generation"]) != (self.width, self.kernel_generation)):
            raise CellError("persistent checkpoint differs from the frozen layout")
        return raw

    def step(self, payload, state, context):
        source = self._state(state, context)
        fields = {"schema", "operation", "owner_epoch", "source_checkpoint_sha256", "kernel_generation",
                  "memory_epoch", "revision", "request_sequence", "target_epoch", "values_q24"}
        if (type(payload) is not dict or set(payload) != fields or payload["schema"] != COMMAND_SCHEMA
                or type(payload["operation"]) is not str or payload["operation"] not in OPCODES
                or type(payload["values_q24"]) is not list or len(payload["values_q24"]) != self.width
                or any(type(value) is not int or abs(value) > LIMIT for value in payload["values_q24"])
                or any(type(payload[key]) is not int or not lower <= payload[key] <= MAX
                       for key, lower in (("owner_epoch", 0), ("kernel_generation", 1), ("memory_epoch", 1),
                                          ("revision", 0), ("request_sequence", 1), ("target_epoch", 1)))):
            raise CellError("persistent memory requires a bounded canonical command")
        _hex(payload["source_checkpoint_sha256"])
        if self.width + 1 > context.budget.max_work_units:
            raise CellError("persistent memory command exceeds the frozen work budget")
        base = dict(source_checkpoint_sha256=hashlib.sha256(source).hexdigest(), owner_epoch=context.epoch,
                    execution_binding_digest=digest(self.execution_binding))
        for reason, matches in (("stale_owner_epoch", payload["owner_epoch"] == context.epoch),
                                ("stale_checkpoint", payload["source_checkpoint_sha256"] == base["source_checkpoint_sha256"])):
            if not matches:
                return StepResult(dict(base, accepted=False, reason=reason, native_calls=0), state, 1)
        workspace = HEADER.pack(1, OPCODES[payload["operation"]], payload["kernel_generation"],
                                payload["memory_epoch"], payload["revision"], payload["request_sequence"],
                                payload["target_epoch"], 0) + struct.pack("<" + "i" * self.width, *payload["values_q24"])
        started = self.runtime.native_ns
        status, output = self.runtime.transition(source, workspace)
        base.update(native_calls=1, native_ns=self.runtime.native_ns - started, native_status=status)
        if status in REJECTIONS:
            return StepResult(dict(base, accepted=False, reason=REJECTIONS[status]), state, self.width + 1)
        retained = output[16:80 + 4 * self.width]
        valid, epoch = struct.unpack_from("<QQ", output)
        read = list(struct.unpack_from("<" + "i" * self.width, output, 80 + 4 * self.width))
        next_state = dict(state, checkpoint_hex=retained.hex())
        return StepResult(dict(base, accepted=True, reason="accepted", read_valid=valid,
                               read_epoch=epoch, values_q24=read,
                               checkpoint_sha256=hashlib.sha256(retained).hexdigest()), next_state, self.width + 1)
