"""Literal integer specification; independent of the HIA emitter."""
from wire import Q, MAX_WORD, FRAME_BYTES, INPUT_MAGIC, OUTPUT_MAGIC, STATE_MAGIC
from wire import BIRTH, ADVANCE, READ, INVALID, SHORT_OUTPUT, FULL, TRANSITION, COUNTER
from wire import pack, words, signed


def rne(n, d):
    magnitude, remainder = divmod(abs(n), d)
    if 2 * remainder > d or (2 * remainder == d and magnitude % 2):
        magnitude += 1
    return -magnitude if n < 0 else magnitude


def valid_state(s):
    if s[:3] != [int.from_bytes(STATE_MAGIC, "little"), 1, 1]:
        return False
    t, revision, v, kept, total = s[3:8]
    if t > 128 or revision > 136 or v > 8 or kept > 7 or total > 7:
        return False
    rows = [s[8 + 8 * j:16 + 8 * j] for j in range(8)]
    for version, birth, retire, age, count, e, kind, reserved in rows:
        if (version > 8 or birth > 128 or age > 128 or count > 16 or kind > 2
                or reserved or not -Q - 2 <= signed(e) <= Q + 2
                or (retire > 128 and retire != MAX_WORD)):
            return False
    if v == 0:
        return s[3:] == [0] * 69
    if kept != v - 1 or total != v - 1 or revision != v + t:
        return False
    if sum(row[4] for row in rows) != t:
        return False
    for j, row in enumerate(rows):
        if j >= v:
            if row != [0] * 8:
                return False
            continue
        version, birth, retire, age, count, e, kind, _ = row
        if version != v - j or (version == 1 and birth != 0):
            return False
        if j == 0:
            if (kind != 1 or retire != MAX_WORD or age != 0 or birth > t
                    or count != t - birth or (count == 0 and e != 0)):
                return False
        elif (kind != 2 or not birth <= retire <= t or not 1 <= count <= 16
              or count != retire - birth or age != t - retire
              or rows[j - 1][1] != retire):
            return False
    return True


def evaluate(raw, *, output_capacity=FRAME_BYTES, workspace_length=0):
    if len(raw) != FRAME_BYTES or workspace_length != 0:
        return INVALID, None
    if output_capacity < FRAME_BYTES:
        return SHORT_OUTPUT, None
    w = words(raw)
    if w[:8] != [int.from_bytes(INPUT_MAGIC, "little"), 1, 1, 8, 1, 1, 24, 1]:
        return INVALID, None
    if any(w[i:i + 4] == [0] * 4 for i in (8, 12, 16, 20)):
        return INVALID, None
    op, expected, target, reserved, b, g, r0, r1 = w[24:32]
    b, g = signed(b), signed(g)
    if (op not in (BIRTH, ADVANCE, READ) or target > 9 or reserved or r0 or r1
            or not -Q // 4 <= b <= Q // 4 or not -Q <= g <= Q):
        return INVALID, None
    s = w[32:]
    if not valid_state(s):
        return INVALID, None
    t, revision, v = s[3:6]
    count = s[12]
    if (expected != revision or target != v + (op == BIRTH)
            or (op == BIRTH and (b != 0 or g != 0))
            or (op == ADVANCE and g != 0) or (op == READ and b != 0)
            or (v == 0 and op != BIRTH) or (op == BIRTH and v and count == 0)):
        return TRANSITION, None
    if (op != READ and revision >= 136) or (op == ADVANCE and (count >= 16 or t >= 128)):
        return COUNTER, None
    if op == BIRTH and v == 8:
        return FULL, None
    result = list(s)
    rows = [list(s[8 + 8 * j:16 + 8 * j]) for j in range(8)]
    if op == BIRTH:
        active = [v + 1, t, MAX_WORD, 0, 0, 0, 1, 0]
        if v:
            retired = list(rows[0])
            retired[2], retired[3], retired[6] = t, 0, 2
            rows = [active, retired] + rows[1:7]
        else:
            rows = [active] + [[0] * 8 for _ in range(7)]
        result[4:8] = [revision + 1, v + 1, v, v]
    elif op == ADVANCE:
        result[3], result[4] = t + 1, revision + 1
        for j in range(v):
            rows[j][5] = rne(3 * signed(rows[j][5]) + (4 * b if j == 0 else 0), 4)
            if j == 0:
                rows[j][4] += 1
            else:
                rows[j][3] += 1
    result[8:] = [x for row in rows for x in row]
    credit = [rne(signed(s[13 + 8 * j]) * g, Q) for j in range(8)] if op == READ else [0] * 8
    output = [int.from_bytes(OUTPUT_MAGIC, "little")] + w[1:24] + result + credit
    return FRAME_BYTES, pack(output)
