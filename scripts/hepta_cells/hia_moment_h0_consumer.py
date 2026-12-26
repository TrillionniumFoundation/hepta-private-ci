"""Host consumer for a qualified HIA H0 slot; this grants no Cell authority.

The caller owns a configured HIAAgentService and a previously accepted slot.
Only that service's public read/acquire/invoke/release methods are used.  The
borrowed-buffer runner, rather than a scalar ctypes cast, checks the packed
u64 ABI status before returning the Core u32 status consumed here.
"""

import base64
from dataclasses import dataclass
from hashlib import sha256
import json
import struct


class ConsumerRejected(ValueError):
    """No executable action is available from this invocation."""


class ConsumerIndeterminate(ConsumerRejected):
    """Retain this lease and observe the original operation; do not reinvoke."""

    def __init__(self, message, lease):
        super().__init__(message)
        self.lease_json = json.dumps(lease, sort_keys=True)


def require(condition, message):
    if not condition:
        raise ConsumerRejected(message)


def read_artifact(service, catalog, artifact, *, limit=8 * 1024 * 1024):
    """Read a complete, bounded public artifact and check its retained hash."""
    require(
        type(artifact) is dict and type(artifact.get("sha256")) is str,
        "artifact reference is missing",
    )
    chunks, size, cursor, seen = [], 0, None, set()
    while True:
        args = {"catalog_sha256": catalog, "artifact": artifact, "max_bytes": 65536}
        if cursor is not None:
            require(cursor not in seen, "artifact cursor repeated")
            seen.add(cursor)
            args["cursor"] = cursor
        reply = service.call("hia_read", args)
        require(reply.get("status") == "completed", "artifact read did not complete")
        page = reply["result"]
        require(page.get("artifact") == artifact, "artifact read binding changed")
        if page.get("encoding") == "base64":
            data = base64.b64decode(page["content"], validate=True)
        else:
            require(page.get("encoding") == "utf8", "unknown artifact encoding")
            data = page["content"].encode("utf-8")
        size += len(data)
        require(size <= limit, "artifact exceeds consumer bound")
        chunks.append(data)
        cursor = page.get("next_cursor")
        if cursor is None:
            break
        require(type(cursor) is str and bool(data), "artifact read made no progress")
    data = b"".join(chunks)
    require(sha256(data).hexdigest() == artifact["sha256"], "artifact digest mismatch")
    return data


@dataclass(frozen=True)
class H0SlotBinding:
    """Immutable host configuration; JSON fields retain exact public identities."""

    catalog_sha256: str
    backend_ref_json: str
    installation_json: str
    native_ref_json: str
    slot: str
    generation: str


@dataclass(frozen=True)
class H0Observation:
    """Numerical output only; action is absent for Core rejection or zero mass."""

    core_status: int
    action: int | None
    numerators: tuple[int, ...]
    denominator: int | None
    mass: int | None
    output: bytes
    public_evidence_json: str


def check_backend(profile, installation):
    require(
        profile.get("schema") == "hepta.hia.agent.backend-profile.v1",
        "unsupported backend profile",
    )
    require(profile.get("implementation") == installation, "installation changed")
    snapshots = profile.get("borrowed_byte_snapshots", {})
    require(
        snapshots.get("workload_schema") == "hepta.hia.agent.workload.v2"
        and snapshots.get("profile") == "hepta.hia.agent.borrowed-byte-snapshots.v1"
        and snapshots.get("max_buffer_bytes", 0) >= 128
        and profile.get("self_hosted") is False,
        "this consumer requires the declared direct borrowed-buffer profile",
    )


def decode_observation(source, response, lease, buffers):
    """Validate the actual response and complete bytes, with no authority upgrade.

    This function is also usable for retained-response integrity diagnostics.
    It does not manufacture an HIA receipt or independently attest an executor.
    """
    require(
        type(source) is bytes and len(source) == 120, "input must be 120 owned bytes"
    )
    require(
        response.get("generation") == lease["generation"]
        and response.get("artifact") == lease["artifact"],
        "lease binding changed",
    )
    require(response.get("termination_confirmed") is True, "termination is unconfirmed")
    require(
        response.get("status") == "returned", "native or packed ABI status rejected"
    )
    values = response.get("values")
    require(
        type(values) is list
        and len(values) == 1
        and type(values[0]) is int
        and values[0] in (64, 0xFFFFFFFF),
        "invalid Core status or packed ABI bits",
    )
    require(
        type(buffers) is tuple and len(buffers) == 3, "three complete buffers required"
    )
    records = response.get("buffers")
    require(type(records) is list and len(records) == 3, "buffer artifacts are missing")
    for index, (record, data, kind, size) in enumerate(
        zip(
            records, buffers, ("readbuf", "mutbuf", "mutbuf"), (120, 64, 0), strict=True
        )
    ):
        require(type(data) is bytes and len(data) == size, "buffer extent changed")
        require(
            type(record.get("argument")) is int
            and record["argument"] == index
            and record.get("kind") == kind
            and type(record.get("byte_length")) is int
            and record["byte_length"] == size,
            "buffer descriptor changed",
        )
        digest = sha256(data).hexdigest()
        require(
            record.get("sha256") == digest
            and record.get("artifact", {}).get("sha256") == digest,
            "buffer content identity changed",
        )
    require(
        buffers[0] == source and buffers[2] == b"", "input or workspace was modified"
    )
    evidence = json.dumps({"lease": lease, "response": response}, sort_keys=True)
    if values[0] == 0xFFFFFFFF:
        require(buffers[1] == bytes([0xA5]) * 64, "rejected Core wrote output")
        return H0Observation(values[0], None, (), None, None, buffers[1], evidence)
    schema, action, hold, write, reset, denominator, mass, positive = struct.unpack(
        "<8Q", buffers[1]
    )
    words = struct.unpack("<15Q", source)
    require(
        schema == 1
        and words[0] == 1
        and 1 <= words[1] <= 2048
        and 0 <= words[9] <= words[10] <= 2**22
        and words[10] > 0
        and mass == words[2] <= 4096
        and positive == int(mass > 0),
        "output schema or input binding is invalid",
    )
    require(
        denominator == 10 * words[1] ** 2 * words[10] and denominator < 2**48,
        "denominator is not the declared common scale",
    )
    numerators = (hold, write, reset)
    require(
        all(number < 2**61 for number in numerators),
        "action value exceeds declared bound",
    )
    require(
        action == min(range(3), key=lambda index: numerators[index]),
        "action/tie rule mismatch",
    )
    require(mass != 0 or numerators == (0, 0, 0), "zero mass has nonzero value")
    return H0Observation(
        64,
        action if mass else None,
        numerators,
        denominator,
        mass,
        buffers[1],
        evidence,
    )


class HiaMomentH0Consumer:
    """Consume f0; release only before dispatch or after confirmed termination."""

    def __init__(self, service, binding):
        self.service, self.binding = service, binding
        profile = json.loads(
            read_artifact(
                service, binding.catalog_sha256, json.loads(binding.backend_ref_json)
            )
        )
        require(
            profile.get("catalog_sha256") == binding.catalog_sha256,
            "backend catalog changed",
        )
        check_backend(profile, json.loads(binding.installation_json))

    def invoke(self, source):
        require(
            type(source) is bytes and len(source) == 120,
            "input must be 120 owned bytes",
        )
        binding = self.binding
        lease = self.service.acquire_slot(binding.slot)
        may_release = True
        try:
            require(
                lease.get("slot") == binding.slot
                and lease.get("generation") == binding.generation
                and lease.get("artifact") == json.loads(binding.native_ref_json),
                "slot moved away from the qualified generation",
            )
            may_release = False
            try:
                response = self.service.invoke_lease(
                    lease,
                    "f0",
                    [
                        {"bytes_hex": source.hex()},
                        {"byte_length": 64, "fill_byte": 0xA5},
                        {"byte_length": 0, "fill_byte": 0},
                    ],
                )
            except Exception as error:
                raise ConsumerIndeterminate(
                    "observe the original invocation before releasing its lease", lease
                ) from error
            may_release = response.get("termination_confirmed") is True
            if not may_release:
                raise ConsumerIndeterminate(
                    "native termination is unconfirmed; lease retained", lease
                )
            require(
                response.get("status") == "returned"
                and response.get("termination_confirmed") is True,
                "invocation has no complete successful ABI return",
            )
            records = response.get("buffers", [])
            require(len(records) == 3, "complete output artifacts are unavailable")
            buffers = tuple(
                read_artifact(
                    self.service,
                    binding.catalog_sha256,
                    record.get("artifact"),
                    limit=128,
                )
                for record in records
            )
            return decode_observation(source, response, lease, buffers)
        finally:
            if may_release:
                try:
                    released = self.service.release_slot(lease)
                    require(
                        released.get("released") is True,
                        "lease release did not complete",
                    )
                except Exception as error:
                    raise ConsumerIndeterminate(
                        "observe the original lease release before retrying", lease
                    ) from error
