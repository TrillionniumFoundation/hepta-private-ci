"""Independent signed-integer semantics for the fixed two-tag, two-visible ABI.

This reference never imports the generator, HIA runtime or a native library.
Inputs are exact integer moments; there is no probability or value rounding.
"""

from dataclasses import dataclass
import struct

K, B, VMAX = 2048, 1 << 23, 1 << 22
REJECT = (1 << 32) - 1
HOLD, WRITE, RESET = range(3)


@dataclass(frozen=True)
class Frame:
    scale: int
    horizon: int
    q: int
    g: int
    r: int
    p: int
    v: int
    actual: tuple
    payload: int
    visible: tuple
    rows: tuple
    weights: tuple

    @property
    def mass(self):
        return sum(row[0] for row in self.rows)


def index(source, target, event, visible):
    return ((source * 2 + target) * 3 + event) * 2 + visible


def encode(frame):
    words = [1, frame.scale, frame.horizon, frame.q, frame.g, frame.r, frame.p, frame.v,
             K + frame.actual[0], K + frame.actual[1], frame.actual[2], K + frame.payload]
    for observation, payload in frame.visible:
        words.extend((observation, K + payload))
    for w, vf, mf, sf, vl, ml, sl in frame.rows:
        words.extend((w, vf, B + mf, sf, vl, B + ml, sl))
    words.extend(frame.weights)
    return struct.pack("<54Q", *words)


def require(value, message):
    if not value:
        raise ValueError(message)


def decode(source):
    require(type(source) is bytes and len(source) == 432, "432-byte input")
    words = struct.unpack("<54Q", source)
    schema, scale, horizon, q, g, r, p, v = words[:8]
    require(schema == 1 and 1 <= scale <= K and horizon in (0, 1, 2), "schema, scale, horizon")
    require(q in (1, 2, 4) and r in (1, 2) and 0 <= g <= r, "declared dyadic coefficients")
    require(1 <= v <= VMAX and 0 <= p <= v, "exact cost coefficient")
    actual = (words[8] - K, words[9] - K, words[10])
    require(actual[2] in (0, 1) and max(abs(actual[0]), abs(actual[1])) <= scale,
            "actual memory domain")
    require(actual[2] == 1 or actual[:2] == (0, 0), "zero invalid actual memory")
    payload = words[11] - K
    visible = ((words[12], words[13] - K), (words[14], words[15] - K))
    require(abs(payload) <= scale and all(0 <= obs < 16 and abs(value) <= scale
            for obs, value in visible), "current/future visible domain")
    require(visible[0] < visible[1], "strictly sorted distinct visible pairs")
    rows = []
    for start in (16, 23):
        w, vf, mf, sf, vl, ml, sl = words[start:start + 7]
        mf, ml = mf - B, ml - B
        require(w <= 16 and vf == vl and 0 <= vf <= w, "tag mass and paired validity")
        for valid, mean, second in ((vf, mf, sf), (vl, ml, sl)):
            if not valid:
                require(mean == second == 0, "invalid moments must vanish")
            else:
                require(abs(mean) <= scale * valid, "bounded integer-payload mean")
                k = mean // valid
                lower = (2 * k + 1) * mean - k * (k + 1) * valid
                require(lower <= second <= scale * scale * valid, "integer moment hull")
        rows.append((w, vf, mf, sf, vl, ml, sl))
    require(sum(row[0] for row in rows) <= 16, "root total mass at most 16")
    weights = words[30:]
    require(all(value <= q for value in weights), "kernel coefficient range")
    require(all(sum(weights[g0 * 12:(g0 + 1) * 12]) == q for g0 in range(2)),
            "both source rows have exact mass Q")
    return Frame(scale, horizon, q, g, r, p, v, actual, payload, visible, tuple(rows), weights)


def actual_step(memory, action, payload):
    first, latest, valid = memory
    if action == HOLD:
        return memory, 2
    if action == WRITE:
        return (first if valid else payload, payload, 1), 4 if valid else 5
    if action == RESET:
        return (0, 0, 0), 4
    raise ValueError("one of the fixed three actions")


def event_step(row, event, payload):
    w, vf, mf, sf, vl, ml, sl = row
    if event == HOLD:
        return row
    if event == WRITE:
        return (w, w, mf + payload * (w - vf), sf + payload * payload * (w - vf),
                w, payload * w, payload * payload * w)
    if event == RESET:
        return (w, 0, 0, 0, 0, 0, 0)
    raise ValueError("one of the fixed three hidden events")


def predict(frame, rows):
    branches = []
    for z in range(2):
        target_rows = [[0] * 7 for _ in range(2)]
        for source in range(2):
            for target in range(2):
                for event in range(3):
                    weight = frame.weights[index(source, target, event, z)]
                    moved = event_step(rows[source], event, frame.visible[z][1])
                    for j, value in enumerate(moved):
                        target_rows[target][j] += weight * value
        branches.append(tuple(tuple(row) for row in target_rows))
    return tuple(branches)


def immediate(frame, rows, memory, action, payload):
    after, calls = actual_step(memory, action, payload)
    w, vf, mf, sf, vl, ml, sl = (sum(row[j] for row in rows) for j in range(7))
    first, latest, valid = after
    numeric = first * first * w - 2 * first * mf + sf + latest * latest * w - 2 * latest * ml + sl
    validity = valid * w + vf - 2 * valid * vf + valid * w + vl - 2 * valid * vl
    return frame.v * (numeric + frame.scale ** 2 * validity) + 2 * frame.scale ** 2 * frame.p * calls * w


def integer_values(frame):
    def solve(rows, memory, payload, horizon):
        if not sum(row[0] for row in rows):
            return (0, 0, 0)
        factor = (frame.q * frame.r) ** horizon
        values = [factor * immediate(frame, rows, memory, action, payload) for action in range(3)]
        if horizon and frame.g:
            branches = predict(frame, rows)
            for action in range(3):
                after, _ = actual_step(memory, action, payload)
                values[action] += frame.g * sum(min(solve(child, after, frame.visible[z][1], horizon - 1))
                                                for z, child in enumerate(branches))
        return tuple(values)

    scores = solve(frame.rows, frame.actual, frame.payload, frame.horizon)
    denominator = 10 * frame.scale ** 2 * frame.v * (frame.q * frame.r) ** frame.horizon
    require(all(0 <= value < 1 << 60 for value in scores) and 0 < denominator < 1 << 54,
            "declared integer value bounds")
    return scores, denominator


def transition(source, output, workspace):
    if (len(source), len(output), len(workspace)) != (432, 96, 0):
        return REJECT, output
    try:
        frame = decode(source)
    except ValueError:
        return REJECT, output
    scores, denominator = integer_values(frame)
    action = min(range(3), key=scores.__getitem__)
    values = (1, action, *scores, denominator, frame.mass, int(frame.mass > 0),
              frame.horizon, frame.q, frame.r, frame.g)
    return 96, struct.pack("<12Q", *values)
