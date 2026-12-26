"""Frozen finite direct-quarter roster; building cases does not invoke native."""
import hashlib
from direct_wire import Q, bind, encode

def native_cases():
    rows = []
    def add(case_id, raw, status, capacity=128, workspace=0):
        rows.append({"case_id": case_id, "raw": raw, "expected_status": status,
                     "output_capacity": capacity, "workspace_length": workspace})
    def good(theta, label):
        return encode(theta, hashlib.sha256(("direct-quarter-case:" + label).encode()).digest())
    for name, theta in (
        ("neg-q", -Q), ("neg-q-plus4", -Q + 4), ("neg8", -8), ("neg4", -4),
        ("zero", 0), ("pos4", 4), ("pos8", 8), ("q-minus4", Q - 4), ("q", Q)
    ):
        add("valid-" + name, good(theta, name), 128)
    add("valid-long-output", good(4, "long"), 128, capacity=160)
    base = good(0, "invalid")
    def edited(case_id, offset, value, status, *, rebind=True):
        raw = bytearray(base)
        raw[offset:offset + len(value)] = value
        actual = bind(bytes(raw)) if rebind else bytes(raw)
        add(case_id, actual, status)
    edited("invalid-magic", 0, b"BADMAGIC", 0xffffffff)
    edited("invalid-version", 8, (2).to_bytes(8, "little"), 0xffffffff)
    edited("invalid-zero-context", 32, bytes(32), 0xffffffff)
    edited("invalid-zero-binding", 64, bytes(32), 0xffffffff, rebind=False)
    for word in (3, 12, 13, 14, 15):
        edited("invalid-reserved-" + str(word), 8 * word, (1).to_bytes(8, "little"), 0xffffffff)
    for name, theta in (("below", -Q - 4), ("above", Q + 4),
                        ("i64-min", -(1 << 63)), ("i64-max", (1 << 63) - 1)):
        edited("invalid-range-" + name, 16, theta.to_bytes(8, "little", signed=True), 0xfffffffd)
    for name, theta in (("neg1", -1), ("pos1", 1), ("near-low", -Q + 1), ("near-high", Q - 1)):
        edited("invalid-grid-" + name, 16, theta.to_bytes(8, "little", signed=True), 0xfffffffd)
    add("invalid-input-short", base[:-1], 0xffffffff)
    add("invalid-input-long", base + bytes(1), 0xffffffff)
    add("short-output-zero", base, 0xfffffffe, capacity=0)
    add("short-output-127", base, 0xfffffffe, capacity=127)
    add("invalid-workspace", base, 0xffffffff, workspace=1)
    add("shape-before-output", base[:-1], 0xffffffff, capacity=0)
    if len(rows) != 33 or len({r["case_id"] for r in rows}) != 33:
        raise RuntimeError("fixed native roster changed")
    return rows


def host_cases():
    # Five invalid pointer representations/ranges and one complete-frame binding.
    return (
        ("input-endpoint-overflow", (2**64 - 64, 128, 1000, 128)),
        ("output-endpoint-overflow", (1000, 128, 2**64 - 64, 128)),
        ("same-nonempty-range", (1000, 128, 1000, 128)),
        ("partial-overlap", (1000, 128, 1100, 128)),
        ("negative-address", (-1, 128, 1000, 128)),
        ("frame-binding-mismatch", None),
    )
