"""Consume the fixed H12 native slot through the public HIA service.

This is a numerical host adapter. It creates no Cell, scoring or effect authority.
The public runner owns the full u64 ABI check and the disposable native process.
The host deadline is a delivery-currentness gate, not a shorter runner budget.
"""

from dataclasses import dataclass, replace
from hashlib import sha256
import json
import os
import struct
import threading
import time

from scripts.hepta_cells.hia_moment_h0_consumer import ConsumerRejected, read_artifact

CORE = "e4b9fbbba58b89fceced37c6e5f7cf77b3e6699d8af2ce828399d0aeef66226d"
OBJECT = "0d875ee884dc93eb86294c812172cb7e42067b9df2785a10066da971da46721a"
LIBRARY = "4f87c0ba512389bb47a27e964fe6aa74e3e4227a854d6dfa78a81da2dcc4ff09"
IMPLEMENTATION = "b17763e9fa55ddf68986f8dd8e386eb27891a7845d7d2060001cd7f92142337f"
PROFILE = "hepta.hia.agent.borrowed-byte-snapshots.v1"


def require(condition, message):
    if not condition:
        raise ConsumerRejected(message)


class HorizonIndeterminate(ConsumerRejected):
    """Keep the original operation/lease; no automatic retry or recovery claim."""

    def __init__(self, message, state):
        super().__init__(message)
        self.state_json = json.dumps(state, sort_keys=True)


class HorizonExpired(ConsumerRejected):
    def __init__(self, phase, observation=None):
        super().__init__("host currentness expired: " + phase)
        self.phase = phase
        self.completed_observation = (
            replace(observation, action=None) if observation is not None else None
        )


@dataclass(frozen=True)
class HorizonSlotBinding:
    catalog_sha256: str
    backend_ref_json: str
    installation_json: str
    native_ref_json: str
    build_ref_json: str
    context_json: str
    slot: str
    generation: str


@dataclass(frozen=True)
class HorizonObservation:
    core_status: int
    action: int | None
    numerators: tuple[int, ...]
    denominator: int | None
    mass: int | None
    horizon: int | None
    buffers: tuple[bytes, ...]
    public_evidence_json: str


def check_backend(profile, installation):
    snapshots = profile.get("borrowed_byte_snapshots", {})
    require(
        profile.get("schema") == "hepta.hia.agent.backend-profile.v1"
        and profile.get("implementation") == installation
        and profile.get("self_hosted") is False
        and snapshots.get("workload_schema") == "hepta.hia.agent.workload.v2"
        and snapshots.get("profile") == PROFILE
        and type(snapshots.get("max_buffer_bytes")) is int
        and snapshots["max_buffer_bytes"] >= 512,
        "fixed direct borrowed backend required",
    )


def decode_observation(source, response, lease, buffers):
    """Check retained bytes/identities; this does not attest an executor."""
    require(
        type(source) is bytes and len(source) == 432, "432 owned input bytes required"
    )
    require(
        response.get("generation") == lease["generation"]
        and response.get("artifact") == lease["artifact"],
        "lease binding changed",
    )
    require(
        response.get("termination_confirmed") is True
        and response.get("status") == "returned",
        "no confirmed complete ABI return",
    )
    values = response.get("values")
    require(
        type(values) is list
        and len(values) == 1
        and type(values[0]) is int
        and values[0] in (96, 0xFFFFFFFF),
        "invalid Core status or unstripped ABI bits",
    )
    records = response.get("buffers")
    require(
        type(buffers) is tuple
        and len(buffers) == 3
        and type(records) is list
        and len(records) == 3,
        "three complete buffers required",
    )
    for index, (record, data, kind, size) in enumerate(
        zip(
            records, buffers, ("readbuf", "mutbuf", "mutbuf"), (432, 96, 0), strict=True
        )
    ):
        require(
            type(record) is dict and type(data) is bytes and len(data) == size,
            "buffer shape changed",
        )
        require(
            type(record.get("argument")) is int
            and record["argument"] == index
            and record.get("kind") == kind
            and type(record.get("byte_length")) is int
            and record["byte_length"] == size,
            "buffer descriptor changed",
        )
        digest = sha256(data).hexdigest()
        artifact = record.get("artifact")
        require(
            record.get("sha256") == digest
            and type(artifact) is dict
            and artifact.get("sha256") == digest,
            "buffer identity changed",
        )
    require(buffers[0] == source and buffers[2] == b"", "input or workspace changed")
    evidence = json.dumps({"lease": lease, "response": response}, sort_keys=True)
    if values[0] == 0xFFFFFFFF:
        require(buffers[1] == b"\xa5" * 96, "rejected Core wrote output")
        return HorizonObservation(
            values[0], None, (), None, None, None, buffers, evidence
        )
    output = struct.unpack("<12Q", buffers[1])
    words = struct.unpack("<54Q", source)
    _, scale, horizon, q, g, r, p, v = words[:8]
    mass = words[16] + words[23]
    require(
        words[0] == output[0] == 1
        and 1 <= scale <= 2048
        and horizon <= 2
        and q in (1, 2, 4)
        and r in (1, 2)
        and g <= r
        and 0 <= p <= v <= 2**22
        and v > 0
        and mass <= 16,
        "input/output domain binding changed",
    )
    require(
        output[6:8] == (mass, int(mass > 0)) and output[8:] == (horizon, q, r, g),
        "mass or h/Q/R/G binding changed",
    )
    denominator = 10 * scale**2 * v * (q * r) ** horizon
    require(
        output[5] == denominator and denominator < 2**54, "common denominator changed"
    )
    numerators = output[2:5]
    require(
        all(value < 2**60 for value in numerators), "numerator exceeds declared bound"
    )
    require(
        output[1] == min(range(3), key=lambda i: numerators[i]), "action/tie mismatch"
    )
    require(mass != 0 or numerators == (0, 0, 0), "zero mass has a nonzero value")
    return HorizonObservation(
        96,
        output[1] if mass else None,
        numerators,
        denominator,
        mass,
        horizon,
        buffers,
        evidence,
    )


class HiaMomentHorizonConsumer:
    """One-thread owner; state is in memory, durable request recording is caller-owned."""

    def __init__(self, service, binding, *, clock_ns=time.monotonic_ns):
        self.service, self.binding, self.clock_ns = service, binding, clock_ns
        self.pid, self.thread = os.getpid(), threading.get_ident()
        self._busy, self.last_call_json = threading.Lock(), None
        self.unresolved_state_json = None
        require(
            type(binding) is HorizonSlotBinding, "fixed immutable host binding required"
        )
        installation, native = (
            json.loads(binding.installation_json),
            json.loads(binding.native_ref_json),
        )
        profile = json.loads(
            read_artifact(
                service, binding.catalog_sha256, json.loads(binding.backend_ref_json)
            )
        )
        require(
            profile.get("catalog_sha256") == binding.catalog_sha256, "catalog changed"
        )
        check_backend(profile, installation)
        require(
            native.get("sha256") == LIBRARY, "slot image is not the qualified H12 ELF"
        )
        built = json.loads(
            read_artifact(
                service, binding.catalog_sha256, json.loads(binding.build_ref_json)
            )
        )
        require(
            built.get("schema") == "hepta.hia.agent.build.v1"
            and built.get("installation") == installation
            and built.get("context") == json.loads(binding.context_json)
            and built.get("native_artifact") == native
            and built.get("core_sha256") == CORE
            and built.get("object_sha256") == OBJECT
            and built.get("foreign_buffer_exports") == [["f0", 512]],
            "qualified build binding changed",
        )
        require(
            built.get("signatures", {}).get("f0")
            == {
                "params": ["readbuf", "mutbuf", "mutbuf"],
                "returns": ["u32"],
                "abi": PROFILE,
                "max_buffer_bytes": 512,
            },
            "fixed public f0 ABI changed",
        )
        require(
            built.get("native_build", {}).get("implementation_sha256")
            == IMPLEMENTATION,
            "qualified emitter implementation changed",
        )
        require(
            len(read_artifact(service, binding.catalog_sha256, native)) == 83672,
            "qualified ELF byte count changed",
        )
        object_ref = built.get("object_artifact")
        require(
            type(object_ref) is dict
            and object_ref.get("sha256") == OBJECT
            and len(read_artifact(service, binding.catalog_sha256, object_ref))
            == 76736,
            "qualified object changed",
        )

    def _current(self, deadline_ns, phase, observation=None):
        now = self.clock_ns()
        require(type(now) is int, "host monotonic clock must return an exact integer")
        if now >= deadline_ns:
            raise HorizonExpired(phase, observation)

    def invoke(self, source, *, deadline_ns):
        require(
            os.getpid() == self.pid and threading.get_ident() == self.thread,
            "consumer belongs to its creating process and thread",
        )
        if self.unresolved_state_json is not None:
            raise HorizonIndeterminate(
                "original operation unresolved; no new call allowed",
                json.loads(self.unresolved_state_json),
            )
        require(
            type(source) is bytes and len(source) == 432,
            "432 owned input bytes required",
        )
        require(type(deadline_ns) is int, "same-process monotonic deadline required")
        self._current(deadline_ns, "before_acquire")
        require(self._busy.acquire(blocking=False), "consumer call already in progress")
        arguments = [
            {"bytes_hex": source.hex()},
            {"byte_length": 96, "fill_byte": 0xA5},
            {"byte_length": 0, "fill_byte": 0},
        ]
        state = {
            "phase": "acquiring",
            "lease": None,
            "invoke_attempted": False,
            "termination_confirmed": False,
            "release_attempted": False,
            "release_confirmed": False,
            "deadline_ns": deadline_ns,
            "source_hex": source.hex(),
            "function": "f0",
            "arguments": arguments,
        }
        safe_to_release, observation = False, None
        try:
            lease = self.service.acquire_slot(self.binding.slot)
            state["lease"] = lease = json.loads(json.dumps(lease, sort_keys=True))
            safe_to_release = (
                True  # Acquired, but no native dispatch has been attempted.
            )
            state["phase"] = "before_dispatch"
            require(
                lease.get("slot") == self.binding.slot
                and lease.get("generation") == self.binding.generation
                and lease.get("artifact") == json.loads(self.binding.native_ref_json),
                "slot moved away from the configured generation",
            )
            self._current(deadline_ns, "before_dispatch")
            state.update(phase="invoking", invoke_attempted=True)
            safe_to_release = False
            response = self.service.invoke_lease(lease, "f0", arguments)
            state["response"] = response
            safe_to_release = (
                type(response) is dict and response.get("termination_confirmed") is True
            )
            state["termination_confirmed"] = safe_to_release
            if not safe_to_release:
                raise HorizonIndeterminate(
                    "native termination unconfirmed; retain original lease", state
                )
            state["phase"] = "reading_confirmed_buffers"
            records = response.get("buffers")
            require(
                type(records) is list and len(records) == 3,
                "complete buffer artifacts missing",
            )
            buffers = tuple(
                read_artifact(
                    self.service,
                    self.binding.catalog_sha256,
                    record.get("artifact"),
                    limit=512,
                )
                for record in records
            )
            state["buffers_hex"] = [value.hex() for value in buffers]
            observation = decode_observation(source, response, lease, buffers)
            state["phase"] = "checking_delivery_currentness"
            self._current(deadline_ns, "after_result", observation)
        except BaseException as error:
            state.update(error_type=type(error).__name__, error=str(error))
            if isinstance(error, Exception) and state["phase"] in (
                "acquiring",
                "invoking",
            ):
                raise HorizonIndeterminate(
                    "original operation outcome requires observation; do not retry",
                    state,
                ) from error
            raise
        finally:
            try:
                if safe_to_release:
                    state.update(phase="releasing", release_attempted=True)
                    try:
                        released = self.service.release_slot(state["lease"])
                        state["release_response"] = released
                        require(
                            type(released) is dict
                            and released.get("released") is True
                            and released.get("generation")
                            == state["lease"]["generation"],
                            "lease release did not complete with the original identity",
                        )
                        state.update(phase="released", release_confirmed=True)
                    except Exception as error:
                        state.update(error_type=type(error).__name__, error=str(error))
                        raise HorizonIndeterminate(
                            "observe original release; do not automatically release again",
                            state,
                        ) from error
            finally:
                self.last_call_json = json.dumps(state, sort_keys=True)
                if not state["release_confirmed"]:
                    self.unresolved_state_json = self.last_call_json
                self._busy.release()
        # No public service call or successful-path serialization follows this gate.
        try:
            require(
                state["release_confirmed"], "confirmed release required before delivery"
            )
            self._current(deadline_ns, "after_release", observation)
        except BaseException as error:
            state.update(
                phase="checking_after_release",
                error_type=type(error).__name__,
                error=str(error),
            )
            self.last_call_json = json.dumps(state, sort_keys=True)
            raise
        return observation
