"""Test-only wire framing from executed original Rust answers and visits.

This is not a production parity fallback. Only the frozen typed oracle
supplies matched/visited/matching_positions/first_probability_equal.
"""
import random
import struct

ONE, U64 = 1 << 32, (1 << 64) - 1
PREFIX, ROW, PACKET = 320, 144, 64
INVALID, SHORT = (1 << 32) - 1, (1 << 32) - 2


def words(*values):
    return struct.pack("<" + "Q" * len(values), *values)


def slot(value, padding=0xA7):
    value = value.encode("ascii") if isinstance(value, str) else value
    assert len(value) <= 128
    return value + bytes([padding]) * (128 - len(value))


def begin(case):
    left, right = case["canonical_id"], case["authenticated_id"]
    return words(1, 0, case["canonical"], case["authenticated"],
                 case["probability"], len(case["rows"]), len(left), len(right)) + slot(left) + slot(right, 0xB8)


def feed(state, position, rows):
    assert len(state) == 256 and 1 <= len(rows) <= PACKET
    return words(1, 1, len(rows), position, 0, 0, 0, 0) + state + b"".join(
        words(len(row["candidate_id"]), row["probability"]) + slot(row["candidate_id"], 0xC9)
        for row in rows)


def finish(state, position):
    assert len(state) == 256
    return words(1, 2, 0, position, 0, 0, 0, 0) + state


def reply(raw, reason, consumed, processed, first):
    operation = struct.unpack_from("<Q", raw, 8)[0]
    phase = 0 if reason == 0 else 1 if reason in (1, 7) else 2
    if operation == 0:
        total, length, probability = (struct.unpack_from("<Q", raw, offset)[0]
                                      for offset in (40, 48, 32))
        target = raw[64:192]
    else:
        total, length, probability = (struct.unpack_from("<Q", raw, offset)[0]
                                      for offset in (80, 104, 112))
        target = raw[192:320]
    header = words(1, operation, phase, consumed, processed, first, reason, 0)
    state = words(1, phase, total, processed, first, length, probability, reason)
    return header + state + bytes(64) + target + raw


def trace_plan(case, answer, chunks=(64,)):
    """Frame a private chain using the actual original boolean and visitation."""
    assert answer["case_id"] == case["case_id"]
    assert answer["original_and_trace_equal"] is True
    assert type(answer["matched"]) is bool
    visited, hits = answer["visited"], answer["matching_positions"]
    assert visited == list(range(len(visited))) and len(visited) <= len(case["rows"])
    assert hits == sorted(set(hits)) and len(hits) <= 2
    assert all(type(index) is int and index in visited for index in hits)
    assert chunks and all(type(size) is int and 1 <= size <= PACKET for size in chunks)
    assert (answer["first_probability_equal"] is None) == (not hits)
    if hits:
        assert type(answer["first_probability_equal"]) is bool
    canonical, authenticated = case["canonical"], case["authenticated"]
    raw = begin(case)
    if canonical != 0:
        reason = 1 if answer["matched"] else 2
    elif authenticated != 0:
        reason = 2
    elif case["canonical_id"] != case["authenticated_id"]:
        reason = 3
    elif case["probability"] == 0:
        reason = 4
    else:
        reason = 0
    if reason:
        assert not visited and not hits
        assert answer["matched"] == (reason == 1)
    initial = reply(raw, reason, 0, 0, 0)
    plan = [(raw, initial)]
    if reason:
        return plan
    if hits and answer["first_probability_equal"] is False:
        assert answer["matched"] is False and len(hits) == 1
        terminal = 5
    elif len(hits) == 2:
        assert answer["matched"] is False and answer["first_probability_equal"] is True
        terminal = 6
    else:
        assert len(visited) == len(case["rows"])
        assert answer["matched"] == bool(hits)
        terminal = 7 if answer["matched"] else 8
    state, position, packet_index = initial[64:320], 0, 0
    while position < len(case["rows"]):
        count = chunks[packet_index % len(chunks)]
        rows = case["rows"][position:position + count]
        raw = feed(state, position, rows)
        consumed = min(len(rows), len(visited) - position) if terminal in (5, 6) else len(rows)
        assert consumed > 0
        processed = position + consumed
        reason = terminal if terminal in (5, 6) and processed == len(visited) else 0
        first = hits[0] + 1 if hits and hits[0] < processed else 0
        expected = reply(raw, reason, consumed, processed, first)
        plan.append((raw, expected))
        state, position = expected[64:320], processed
        packet_index += 1
        if reason:
            break
    if terminal in (7, 8):
        raw = finish(state, position)
        plan.append((raw, reply(raw, terminal, 0, position, hits[0] + 1 if hits else 0)))
    return plan


def cases():
    result = []

    def add(label, rows, *, canonical=0, authenticated=0, target="a",
            authenticated_id=None, probability=ONE):
        result.append({"case_id": label, "canonical": canonical, "authenticated": authenticated,
                       "canonical_id": target if canonical == 0 else "",
                       "authenticated_id": (target if authenticated_id is None else authenticated_id)
                       if authenticated == 0 else "",
                       "probability": probability if canonical == 0 else 0,
                       "rows": [{"candidate_id": identity, "probability": value}
                                for identity, value in rows]})

    add("abi-wrong-first-ignored-tail", [("a", 0), ("b", ONE), ("b", 0)])
    add("abi-duplicate-ignored-probability", [("a", ONE), ("a", 0), ("b", 0)])
    add("abi-unrelated-ignored-probability", [("b", 0), ("a", ONE), ("c", 0)])
    for canonical in range(5):
        for authenticated in range(3):
            add(f"class-{canonical}-{authenticated}", [("a", ONE)] * 130,
                canonical=canonical, authenticated=authenticated)
    for target in ("a", "a" * 127, "a" * 128):
        for probability in (0, 1, ONE - 1, ONE):
            for authenticated_id in (target, "b" + target[1:],
                                     target + "b" if len(target) < 128 else target[:-1]):
                add(f"guard-{len(result)}", [(target, probability)], target=target,
                    authenticated_id=authenticated_id, probability=probability)
    for count in (0, 1, 63, 64, 65, 127, 128, 129, 130, 257, 1025):
        target = "t" * 128
        absent = [("other", 0)] * count
        add(f"slice-{count}-missing", absent, target=target)
        for position in sorted({value for value in (0, 63, 64, count - 1) if 0 <= value < count}):
            one = list(absent)
            one[position] = (target, ONE)
            add(f"slice-{count}-one-{position}", one, target=target)
            wrong = list(one)
            wrong[position] = (target, 0)
            add(f"slice-{count}-wrong-{position}", wrong, target=target)
            if position + 1 < count:
                duplicate = list(one)
                duplicate[-1] = (target, 0)
                add(f"slice-{count}-duplicate-{position}", duplicate, target=target)
                wrong[-1] = (target, ONE)
                add(f"slice-{count}-wrong-before-duplicate-{position}", wrong, target=target)
        if count > 64:
            edge = list(absent)
            edge[63], edge[64] = (target, ONE), (target, 0)
            add(f"slice-{count}-cross-63-64", edge, target=target)
    rng = random.Random(0x504152495459)
    for index in range(128):
        count = rng.randrange(301)
        target = "candidate:target"
        rows = [(rng.choice((target, "other:a", "other:b")),
                 rng.choice((0, 1, ONE - 1, ONE))) for _ in range(count)]
        add(f"random-{index}", rows, target=target,
            probability=rng.choice((0, 1, ONE - 1, ONE)))
    assert len({item["case_id"] for item in result}) == len(result)
    return result


def replace_word(raw, offset, value):
    changed = bytearray(raw)
    struct.pack_into("<Q", changed, offset, value)
    return bytes(changed)


def malformed_packets(valid_begin, valid_feed, valid_finish):
    """Objectively malformed states only; consistent forged state is not authenticated."""
    result = [(f"prefix-{size}", valid_begin[:size]) for size in range(PREFIX)]
    result += [("begin-extra", valid_begin + b"\0"), ("feed-short", valid_feed[:-1]),
               ("feed-extra", valid_feed + b"\0"), ("finish-extra", valid_finish + b"\0")]
    for offset, values in ((0, (0, 2)), (8, (3, U64)), (16, (5, U64)),
                           (24, (3, U64)), (32, (ONE + 1, U64)),
                           (48, (0, 129, U64)), (56, (0, 129, U64))):
        for value in values:
            result.append((f"begin-word-{offset}-{value}", replace_word(valid_begin, offset, value)))
    for offset, values in ((0, (0, 2)), (8, (3, U64)), (16, (0, 65, U64)),
                           (24, (U64,)), (32, (1,)), (40, (1,)), (48, (1,)), (56, (1,)),
                           (64, (0, 2)), (72, (1, 2)), (88, (U64,)), (96, (1,)),
                           (104, (0, 129)), (112, (0, ONE + 1)), (120, (1,)),
                           (128, (1,)), (184, (1,)), (320, (0, 129)), (328, (ONE + 1, U64))):
        for value in values:
            result.append((f"feed-word-{offset}-{value}", replace_word(valid_feed, offset, value)))
    # This feed has processed=0, first=0 and a target as its first row.
    result += [("finish-incomplete", replace_word(valid_finish, 80,
                                                  struct.unpack_from("<Q", valid_finish, 80)[0] + 1)),
               ("finish-count", replace_word(valid_finish, 16, 1)),
               ("finish-position", replace_word(valid_finish, 24, U64))]
    return result
