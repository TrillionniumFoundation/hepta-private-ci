"""Fixed transport and result comparison, without a host selection algorithm."""
import json
import struct

CAP = 1_048_576
SOURCE = 384_008
REPLY = 953_352
WORK = 710_920
FACTORS = 512
EDGES = 64_520
CONSTRAINTS = 224_264
RECORDS = 384_136
TRACE = 384_392
TRACE_ROW = 280
INVALID = 0xFFFFFFFF
SHORT = 0xFFFFFFFE
U64_MAX = (1 << 64) - 1


def word(raw, offset):
    return struct.unpack_from("<Q", raw, offset)[0]


def put(raw, offset, value):
    struct.pack_into("<Q", raw, offset, value & U64_MAX)


def signed(value):
    return value if value < (1 << 63) else value - (1 << 64)


def fixed_id(raw, offset, value):
    value = value.encode("ascii")
    assert 1 <= len(value) <= 128
    put(raw, offset, len(value))
    raw[offset + 8:offset + 8 + len(value)] = value


def frame(value):
    raw = bytearray(SOURCE)
    for offset, number in ((0, 1), (8, 1), (16, len(value["factors"])),
                           (24, value["maximum"]), (32, len(value["edges"])),
                           (40, len(value["constraints"])), (48, value["budget"])):
        put(raw, offset, number)
    fixed_id(raw, 64, value["decision"])
    fixed_id(raw, 200, value["baseline"])
    for offset, field in ((336, "objective"), (368, "state"), (400, "registry"),
                          (432, "baseline_registry"), (464, "baseline_support")):
        raw[offset:offset + 32] = value[field]
    if (len(value["factors"]) > 127 or value["maximum"] > 16
            or len(value["edges"]) > 512 or len(value["constraints"]) > 512
            or value["budget"] > 1_000_000):
        return bytes(raw)
    for index, row in enumerate(value["factors"]):
        at = FACTORS + index * 504
        for gap, field in ((0, "candidate"), (136, "factor"), (272, "realization")):
            fixed_id(raw, at + gap, row[field])
        for gap, field in ((408, "admitted"), (416, "legal"), (424, "gain"), (432, "cost")):
            put(raw, at + gap, int(row[field]))
        raw[at + 440:at + 472] = row["registry"]
        raw[at + 472:at + 504] = row["support"]
    for index, row in enumerate(value["edges"]):
        at = EDGES + index * 312
        fixed_id(raw, at, row["left"])
        fixed_id(raw, at + 136, row["right"])
        put(raw, at + 272, row["gain"])
        raw[at + 280:at + 312] = row["support"]
    for index, row in enumerate(value["constraints"]):
        at = CONSTRAINTS + index * 312
        put(raw, at, row["kind"])
        fixed_id(raw, at + 8, row["left"])
        fixed_id(raw, at + 144, row["right"])
        raw[at + 280:at + 312] = row["support"]
    return bytes(raw)


class Cursor:
    def __init__(self, raw):
        self.raw, self.at = raw, 0
    def bytes(self, count):
        assert self.at + count <= len(self.raw)
        value = self.raw[self.at:self.at + count]
        self.at += count
        return value
    def number(self, width):
        return int.from_bytes(self.bytes(width), "little")
    def text(self):
        return self.bytes(self.number(4)).decode("ascii")


def answer(raw):
    cursor = Cursor(raw)
    assert cursor.number(8) == 1
    kind = cursor.number(1)
    if kind == 1:
        value = dict(ok=False, display=cursor.text(), debug=cursor.text())
    else:
        assert kind == 0
        baseline = cursor.text()
        total = cursor.number(4)
        selected = [(cursor.text(), cursor.text()) for _ in range(cursor.number(4))]
        cost, remaining, gain = (cursor.number(8) for _ in range(3))
        digests = [cursor.bytes(32).hex() for _ in range(4)]
        assert cursor.bytes(4) == bytes(4)
        value = dict(ok=True, baseline=baseline, total=total, selected=selected,
                     cost=cost, remaining=remaining, gain=signed(gain), digests=digests)
    assert cursor.at == len(raw)
    return value


def error_text(value, status, first, second):
    """Decode a returned variant; no search for the original first error."""
    quoted = lambda text: json.dumps(text, ensure_ascii=True)
    invalid = lambda name: "invalid input: " + name
    insufficient = lambda name: "insufficient evidence: " + name
    arithmetic = lambda name: "arithmetic invariant: " + name
    prefix = {
        1: arithmetic("CandidateCount"),
        2: invalid("TotalCandidateLimitExceeded"),
        3: invalid("SelectedFactorLimitExceeded"),
        4: invalid("InteractionEdgeLimitExceeded"),
        5: invalid("HardConstraintLimitExceeded"),
        6: invalid("TokenBudgetLimitExceeded"),
        7: invalid('EmptyIdentifier("decision")'),
        8: invalid('EmptyDigest("objective")'),
        9: invalid('EmptyDigest("state")'),
        10: invalid('EmptyDigest("registry snapshot")'),
        11: invalid('EmptyDigest("no-intervention registry")'),
        12: invalid("InvalidNoInterventionIdentity(" + quoted(value["baseline"]) + ")"),
        13: insufficient('EmptySupportReference("no-intervention baseline")'),
        14: "integrity mismatch: RegistrySnapshot(" + quoted(value["baseline"]) + ")",
        15: invalid('EmptyIdentifier("factor candidate")'),
        16: invalid('EmptyIdentifier("factor")'),
        17: invalid('EmptyIdentifier("realization")'),
        22: insufficient('EmptySupportReference("factor candidate")'),
        26: invalid("NonCanonicalCandidateOrder"),
        27: invalid("InvalidInteractionEndpoints"),
        29: insufficient('EmptySupportReference("pair interaction")'),
        31: invalid("NonCanonicalInteractionOrder"),
        32: invalid("InvalidHardConstraintEndpoints"),
        34: insufficient('EmptySupportReference("hard constraint")'),
        36: invalid("NonCanonicalHardConstraintOrder"),
        38: arithmetic("TokenAccounting"),
        39: arithmetic("FixedPointOverflow"),
    }
    if status in prefix:
        return prefix[status]
    if status in (18, 19, 20, 21, 23, 24, 25):
        row = value["factors"][first]
        name, field = {18: ("DuplicateCandidate", "candidate"), 19: ("DuplicateFactor", "factor"),
                       20: ("DuplicateRealization", "realization"), 21: ("RegistrySnapshot", "candidate"),
                       23: ("UnadmittedFactor", "candidate"), 24: ("IllegalFactor", "candidate"),
                       25: ("InvalidFactorCost", "candidate")}[status]
        prefix = "integrity mismatch: " if status == 21 else "invalid input: "
        return prefix + name + "(" + quoted(row[field]) + ")"
    if status in (28, 30):
        row = value["edges"][first]
        if status == 28:
            assert second in (0, 1)
            return invalid("UnknownInteractionEndpoint(" + quoted(row["left" if second == 0 else "right"]) + ")")
        return invalid("DuplicateInteractionEdge(" + quoted(row["left"]) + ", " + quoted(row["right"]) + ")")
    if status in (33, 35):
        row = value["constraints"][first]
        if status == 33:
            assert second in (0, 1)
            return invalid("UnknownHardConstraintEndpoint(" + quoted(row["left" if second == 0 else "right"]) + ")")
        return invalid("DuplicateHardConstraint(" + quoted("conflict" if row["kind"] == 0 else "requires")
                       + ", " + quoted(row["left"]) + ", " + quoted(row["right"]) + ")")
    if status == 37:
        return insufficient("MissingPairInteraction(" + quoted(value["factors"][first]["candidate"])
                            + ", " + quoted(value["factors"][second]["candidate"]) + ")")
    raise AssertionError(("unknown status", status))


def check_reply(value, raw_source, returned, output, expected):
    assert returned == REPLY and len(output) >= REPLY
    assert word(output, 0) == 1 and word(output, 8) == 1
    assert output[128:RECORDS] == raw_source
    for offset, number in ((72, len(value["factors"])), (80, value["maximum"]),
                           (88, len(value["edges"])), (96, len(value["constraints"])),
                           (104, value["budget"]), (112, SOURCE)):
        assert word(output, offset) == number
    status = word(output, 16)
    if not expected["ok"]:
        assert status != 0
        assert output[40:72] == bytes(32) and word(output, 120) == 0
        assert output[RECORDS:REPLY] == bytes(REPLY - RECORDS)
        assert error_text(value, status, word(output, 24), word(output, 32)) == expected["display"], value["label"]
        return
    assert status == 0 and word(output, 24) == 0 and word(output, 32) == 0
    count = word(output, 40)
    assert count == len(expected["selected"]) <= min(16, value["maximum"])
    assert expected["total"] == len(value["factors"]) + 1
    assert expected["baseline"] == value["baseline"]
    indices = [word(output, RECORDS + i * 16) for i in range(count)]
    assert len(set(indices)) == count and all(index < len(value["factors"]) for index in indices)
    actual = [(value["factors"][i]["candidate"], value["factors"][i]["factor"]) for i in indices]
    assert actual == expected["selected"], value["label"]
    assert word(output, 48) == expected["cost"]
    assert word(output, 56) == expected["remaining"]
    assert signed(word(output, 64)) == expected["gain"]
    assert sum(signed(word(output, RECORDS + i * 16 + 8)) for i in range(count)) == expected["gain"]
    assert all(signed(word(output, RECORDS + i * 16 + 8)) > 0 for i in range(count))
    assert output[RECORDS + count * 16:TRACE] == bytes(TRACE - RECORDS - count * 16)
    rounds = count + int(count < value["maximum"])
    assert word(output, 120) == rounds <= 16
    for round_index in range(16):
        start = TRACE + round_index * 127 * TRACE_ROW
        if round_index >= rounds:
            assert output[start:start + 127 * TRACE_ROW] == bytes(127 * TRACE_ROW)
        else:
            for index in range(127):
                at = start + index * TRACE_ROW
                row = output[at:at + TRACE_ROW]
                if index >= len(value["factors"]):
                    assert row == bytes(TRACE_ROW)
                else:
                    assert 1 <= word(row, 0) <= 4
    # Full witness semantics and the four original digests are separately
    # checked by the actual, unmodified current Rust adapter execution.
