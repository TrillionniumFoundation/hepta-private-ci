"""Independent fixture framing for the bounded Objective borrowed ABI."""
import struct

SOURCE_LIMIT = 446848
WORKSPACE_BYTES = 32768
OUTPUT_BYTES = 10304
REASONS = {
    1: "pilot count bound", 2: "invalid registered interval",
    3: "invalid registered enum", 4: "invalid registered profile",
    5: "duplicate atom identity", 6: "enum atom count bound",
    7: "pilot payload bound", 8: "unregistered or unsupported atom",
}
MASK = (1 << 64) - 1


def word(data, offset):
    return struct.unpack_from("<Q", data, offset)[0]


def words(values):
    return struct.pack("<" + "Q" * len(values), *(v & MASK for v in values))


def encode(case):
    axes = sorted(case["axes"], key=lambda row: row["id"])
    atoms = case["atoms"]
    evidence = sorted(set(case["evidence"]))
    header = bytearray(words([1, len(axes), len(atoms), len(evidence), 0, 0, 0, 0]))
    header += bytes(32) if case.get("schema_zero") else bytes([1]) * 32
    header += bytes(32)
    if max(len(axes), len(atoms), len(evidence)) > 256:
        return bytes(header)
    handles, lengths, values = {}, bytearray(), []

    def ident(text):
        raw = text.encode("utf-8")
        assert 1 <= len(raw) <= 128
        if text not in handles:
            handles[text] = len(lengths)
            lengths.append(len(raw))
        return handles[text]

    def enum_items(items):
        items = sorted(set(items))
        start = len(values)
        values.extend(ident(v) for v in items[:128])
        return len(items), start

    axis_data = bytearray()
    for axis in axes:
        row = [ident(axis["id"]), ident(axis["unit"]), 0, 0, 0, 0, 0, 0]
        kind = axis["kind"]
        if kind == "scalar":
            row[3:5] = [axis["lower"], axis["upper"]]
        elif kind == "enum":
            row[2] = 1
            row[5:7] = enum_items(axis["values"])
        elif kind == "action":
            row[2] = 2
        elif kind == "scope":
            row[2:4] = [3, ident(axis["value"])]
        elif kind == "generation":
            row[2:4] = [4, axis["value"]]
        else:
            raise ValueError(kind)
        assert len(row) == 8
        axis_data += words(row)
    atom_data = bytearray()
    tags = {"scalar": 0, "include": 1, "exclude": 2, "require": 3,
            "forbid": 4, "implies": 5, "scope": 6, "generation": 7, "unsupported": 8}
    for atom in atoms:
        kind = atom["kind"]
        row = [ident(atom["id"]), atom["precedence"], ident(atom["axis"]),
               ident(atom["unit"]), ident(atom["evidence"]), tags[kind],
               0, 0, 0, 0, int(atom.get("terminal", False)), 0]
        if kind == "scalar":
            row[6:8] = [atom["lower"], atom["upper"]]
        elif kind in ("include", "exclude"):
            row[8:10] = enum_items(atom["values"])
        elif kind in ("implies", "scope", "unsupported"):
            row[6] = ident(atom["value"])
        elif kind == "generation":
            row[6] = atom["value"]
        assert len(row) == 12
        atom_data += words(row)
        atom_data += bytes(32) if atom.get("origin_zero") else bytes([1]) * 32
    evidence_data = words([ident(e) for e in evidence])
    header[32:48] = words([len(lengths), len(values)])
    result = header + axis_data + atom_data + evidence_data + lengths
    result += bytes(-len(result) % 8)
    result += struct.pack("<" + "I" * len(values), *values)
    result += bytes(-len(result) % 8)
    for atom in atoms:
        for field in ("id", "axis"):
            raw = atom[field].encode()
            result += raw + bytes(128 - len(raw))
    assert len(lengths) <= 67840 and len(values) <= 65536 and len(result) <= SOURCE_LIMIT
    return bytes(result)


def decode(case, source, data, calls):
    protocol, status, reason, seen_calls, axes_count, atoms_count, count, source_len = struct.unpack_from("<8Q", data)
    axes = sorted(case["axes"], key=lambda row: row["id"])
    assert (protocol, seen_calls, axes_count, atoms_count, source_len) == (
        1, calls, len(axes), len(case["atoms"]), len(source))
    if status in (0, 1):
        assert reason == count == 0 and len(data) == 64
        return status, None
    if status in (3, 4):
        assert len(data) == 64 + count * 8
        positions = [word(data, 64 + i * 8) for i in range(count)]
        assert len(set(positions)) == len(positions)
        ids = [case["atoms"][i]["id"] for i in positions]
        if status == 3:
            assert reason == 0
            return status, {"status": "infeasible", "ids": ids}
        return status, {"status": "unsupported", "reason": REASONS[reason], "ids": ids}
    assert status == 2 and reason == 0 and count == len(axes) and len(data) == 64 + count * 32
    domains, required, unforced = [], [], []
    for i, axis in enumerate(axes):
        a, b, zero1, zero2 = struct.unpack_from("<4Q", data, 64 + i * 32)
        assert zero1 == zero2 == 0
        kind = axis["kind"]
        if kind == "scalar":
            signed = lambda v: v if v < (1 << 63) else v - (1 << 64)
            value = ["scalar", signed(a), signed(b)]
        elif kind == "enum":
            value = ["enum", [v for j, v in enumerate(sorted(set(axis["values"])))
                               if (a | (b << 64)) & (1 << j)]]
        elif kind == "action":
            assert a in (0, 1) and b in (0, 1) and a + b <= 1
            if a:
                required.append(axis["id"])
            if b:
                unforced.append(axis["id"])
            value = ["action"]
        else:
            assert b == 0
            expected = axis["value"] if kind == "generation" else word(source, 128 + i * 64 + 24)
            assert a == expected
            value = [kind, axis["value"]]
        domains.append([axis["id"], axis["unit"], value])
    return status, {"status": "feasible", "domains": domains, "required": required, "unforced": unforced}
