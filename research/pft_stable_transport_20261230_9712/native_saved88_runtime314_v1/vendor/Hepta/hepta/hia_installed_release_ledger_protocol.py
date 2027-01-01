"""Internal operator wire contract for a durable installed-release lease ledger.

Receipt digests bind observations; they do not prove remote termination. The
caller must authenticate its original process owner. No event executes,
retries or deletes a Worker.
"""
from __future__ import annotations
import struct
SCHEMA = "hepta.hia.installed-release-ledger.v1"
SOURCE_NAME = "examples/hia_bootstrap/installed_release_ledger.hepta"
REQUEST_MAGIC = int.from_bytes(b"HIRJEV01", "little")
STATE_MAGIC = int.from_bytes(b"HIRJNL01", "little")
REQUEST_BYTES, HEADER_BYTES, ROW_BYTES, MAX_LEASES = 256, 320, 144, 4096
MAX_STATE_BYTES = HEADER_BYTES + ROW_BYTES * MAX_LEASES
INITIALIZE, ACQUIRE, BIND, UNKNOWN, RELEASE, NO_EFFECT, REFERENCES, RETIRE, RECLAIM, ABSENT, OBSERVE = range(11)
ACTIVE, DRAINING, RECLAIMING, CONFIRMED_ABSENT = range(1, 5)
RESERVED, BOUND, RELEASED, FENCED, UNLAUNCHED = range(1, 6)
INVALID, CONFLICT, BUSY, CAPACITY = 4294967293, 4294967292, 4294967291, 4294967290
MAX_SEQUENCE = (1 << 64) - 1
ZERO = b"\0" * 32

def digest_bytes(value):
    if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("an exact lowercase SHA256 digest is required")
    return bytes.fromhex(value)

def request(event, sequence, subject, *, lease=ZERO, body=ZERO, job=ZERO, receipt=ZERO, flags=0):
    if type(event) is not int or not 0 <= event <= OBSERVE or type(sequence) is not int or not 0 <= sequence <= MAX_SEQUENCE:
        raise ValueError("invalid ledger event or original sequence")
    if type(flags) is not int or not 0 <= flags <= MAX_SEQUENCE:
        raise ValueError("invalid ledger observation bits")
    values = (subject, lease, body, job, receipt)
    if any(type(value) is not bytes or len(value) != 32 for value in values):
        raise ValueError("ledger bindings must be complete 32-byte values")
    return struct.pack("<4Q", REQUEST_MAGIC, 1, event, sequence) + b"".join(values) + struct.pack("<Q", flags) + b"\0" * 56

def snapshot(raw):
    """Decode a previously native-admitted state for operator diagnostics."""
    if type(raw) is not bytes or len(raw) < HEADER_BYTES or (len(raw) - HEADER_BYTES) % ROW_BYTES:
        raise ValueError("invalid ledger extent")
    magic, version, sequence, phase, count, current, rollback, reserved = struct.unpack_from("<8Q", raw)
    if magic != STATE_MAGIC or version != 1 or count > MAX_LEASES or len(raw) != HEADER_BYTES + count * ROW_BYTES:
        raise ValueError("invalid ledger header")
    rows = []
    for index in range(count):
        offset = HEADER_BYTES + index * ROW_BYTES
        rows.append({"lease": raw[offset:offset+32].hex(), "body": raw[offset+32:offset+64].hex(),
                     "job": raw[offset+64:offset+96].hex(), "receipt": raw[offset+96:offset+128].hex(),
                     "state": struct.unpack_from("<Q", raw, offset+128)[0]})
    return {"sequence": sequence, "phase": phase, "current_reference": bool(current),
            "rollback_reference": bool(rollback), "subject": raw[64:96].hex(),
            "collection": raw[96:128].hex(), "worker_inventory": raw[128:160].hex(),
            "authority": raw[160:192].hex(), "leases": rows}
