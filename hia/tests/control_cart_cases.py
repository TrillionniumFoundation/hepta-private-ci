"""Independent integer/rational model of the published synthetic Cart boundary.

The model uses unbounded integers and exact nearest-even Fraction rounding.
Existing typed Rust owner tests remain separate qualification obligations.
"""
from dataclasses import dataclass
from fractions import Fraction
import struct

SCALE = 1 << 24
U64 = (1 << 64) - 1
INVALID = (1 << 32) - 1
SHORT = INVALID - 1
INPUT_BYTES, OUTPUT_BYTES, CAPACITY = 928, 1280, 1 << 20
RANGES = {
    0: ((16, 32),), 1: ((16, 112),), 2: ((32, 264),),
    3: ((16, 112), (264, 512)), 4: ((104, 112), (128, 136), (248, 256)),
    5: ((32, 104), (136, 208), (512, 528), (544, 800)),
    6: ((520, 544), (672, 928)), 7: ((32, 112),),
    8: ((112, 208),), 9: ((280, 384),), 10: ((16, 32),),
}


def word(raw, offset, signed=False):
    return int.from_bytes(raw[offset:offset + 8], "little", signed=signed)


def put(raw, offset, value):
    raw[offset:offset + 8] = (value & U64).to_bytes(8, "little")


def change(raw, offset, value):
    result = bytearray(raw)
    if isinstance(value, int):
        put(result, offset, value)
    else:
        result[offset:offset + len(value)] = value
    return bytes(result)


def state_status(position, velocity):
    x, v, s = abs(position), abs(velocity), SCALE
    if x > s or v > s:
        return 1
    return 2 if 100 * x * s + 25 * v * v + v * s > 100 * s * s else 0


def acceleration(position, velocity, stopped):
    requested = -100 * velocity if stopped else -4 * (position + velocity)
    actual = max(-2 * SCALE, min(2 * SCALE, requested))
    return actual, int(stopped), int(actual != requested), int(stopped)


def canonical(raw):
    if len(raw) != INPUT_BYTES or word(raw, 0) != 1:
        return False
    mode = word(raw, 8)
    if mode not in RANGES:
        return False
    admitted = {i for start, end in RANGES[mode] for i in range(start, end)}
    if any(v and i not in admitted for i, v in enumerate(raw) if i >= 16):
        return False
    flags = {2: (208, 224, 240, 256), 3: (272, 360, 376), 9: (360, 376)}
    if any(word(raw, i) not in (0, 1) for i in flags.get(mode, ())):
        return False
    if mode == 2 and any(word(raw, flag) == 0 and word(raw, value) != 0
                         for flag, value in ((208, 216), (224, 232))):
        return False
    if mode in (3, 10) and state_status(word(raw, 16, True), word(raw, 24, True)):
        return False
    ids = {5: ((512, 544), (520, 672)), 6: ((520, 672), (528, 800))}
    for size_at, bytes_at in ids.get(mode, ()):
        length = word(raw, size_at)
        if length > 128 or any(raw[bytes_at + length:bytes_at + 128]):
            return False
    return True


def answer(raw):
    """Complete 1280-byte reference reply; None denotes noncanonical framing."""
    if not canonical(raw):
        return None
    mode = word(raw, 8)
    status, values, preimage = 0, (0, 0, 0, 0), b""
    if mode in (0, 1):
        status = state_status(word(raw, 16, True), word(raw, 24, True))
        if mode == 1 and status == 0 and (not any(raw[40:72]) or not any(raw[72:104])):
            status = 3
    elif mode == 2:
        if (raw[32:40] != raw[136:144] or raw[40:72] != raw[144:176]
                or raw[72:104] != raw[176:208] or not any(raw[144:176])
                or not any(raw[176:208])):
            status = 3
        elif word(raw, 248) > word(raw, 104):
            status = 4
        elif word(raw, 128) > word(raw, 248) or word(raw, 248) - word(raw, 128) > 2:
            status = 5
        elif ((word(raw, 208) and word(raw, 128) <= word(raw, 216))
              or (word(raw, 224) and word(raw, 248) < word(raw, 232))):
            status = 6
        else:
            position, velocity = word(raw, 112, True), word(raw, 120, True)
            status = state_status(position, velocity)
            if status == 0:
                values = acceleration(position, velocity, bool(word(raw, 240) or word(raw, 256)))
    elif mode == 3:
        position, velocity = word(raw, 16, True), word(raw, 24, True)
        command = word(raw, 368, True)
        stopped = bool(word(raw, 272) or word(raw, 360))
        if (raw[280:288] != raw[32:40] or raw[288:296] != raw[264:272]
                or raw[296:328] != raw[416:448] or raw[328:360] != raw[448:480]
                or abs(command) > 2 * SCALE or not any(raw[384:416])
                or raw[384:416] != raw[480:512]
                or (word(raw, 272) and not word(raw, 360))
                or (stopped and command != acceleration(position, velocity, True)[0])):
            status = 7
        elif word(raw, 264) == U64:
            status = 8
        else:
            position += round(Fraction(velocity, 100))
            velocity += round(Fraction(command, 100))
            status = state_status(position, velocity)
            if status == 0:
                values = position, velocity, word(raw, 264) + 1, int(stopped)
    elif mode == 4:
        if word(raw, 248) > word(raw, 104):
            status = 4
        elif word(raw, 128) > word(raw, 248) or word(raw, 248) - word(raw, 128) > 2:
            status = 5
    elif mode == 5:
        if (not word(raw, 512) or not word(raw, 520) or raw[32:40] != raw[136:144]
                or raw[40:72] != raw[144:176] or raw[72:104] != raw[176:208]):
            status = 9
    elif mode == 6:
        if word(raw, 536):
            status = 10
        elif word(raw, 520) != word(raw, 528) or raw[672:800] != raw[800:928]:
            status = 11
    elif mode == 7:
        preimage = (b"hepta.synthetic-cart.sensor-profile.v1\0" + raw[32:40][::-1]
                    + raw[40:104] + raw[104:112][::-1])
    elif mode == 8:
        preimage = (b"hepta.synthetic-cart.observation.v1\0"
                    + b"".join(raw[i:i + 8][::-1] for i in (112, 120, 128, 136))
                    + raw[144:208])
    elif mode == 9:
        preimage = (b"hepta.synthetic-cart.command.v1\0" + raw[280:288][::-1]
                    + raw[288:296][::-1] + raw[296:360] + bytes([word(raw, 360)])
                    + raw[368:376][::-1] + bytes([word(raw, 376)]))
    elif mode == 10:
        values = acceleration(word(raw, 16, True), word(raw, 24, True), True)
    header = struct.pack("<8Q", 1, mode, status, *(v & U64 for v in values), len(preimage))
    result = header + preimage.ljust(192, b"\0") + raw + bytes(96)
    if len(result) != OUTPUT_BYTES:
        raise ValueError("model reply width changed")
    return result


def base(mode):
    raw = bytearray(INPUT_BYTES)
    put(raw, 0, 1)
    put(raw, 8, mode)
    if mode in (0, 1, 3, 10):
        put(raw, 16, SCALE // 4)
        put(raw, 24, SCALE // 8)
    if mode in (1, 2, 3, 5, 7):
        put(raw, 32, 7)
        raw[40:72], raw[72:104] = bytes(range(1, 33)), bytes(range(33, 65))
        if mode != 5:
            put(raw, 104, 1000)
    if mode in (2, 8):
        put(raw, 112, SCALE // 4)
        put(raw, 120, -SCALE // 8)
        put(raw, 128, 10)
    if mode in (2, 5, 8):
        put(raw, 136, 7)
        raw[144:176], raw[176:208] = bytes(range(1, 33)), bytes(range(33, 65))
    if mode == 2:
        for offset, value in ((208, 1), (216, 9), (224, 1), (232, 10), (248, 10)):
            put(raw, offset, value)
    if mode in (3, 9):
        put(raw, 280, 7)
        put(raw, 288, 10)
        raw[296:328], raw[328:360] = bytes([17]) * 32, bytes([34]) * 32
        put(raw, 368, -SCALE // 2)
    if mode == 3:
        put(raw, 264, 10)
        raw[384:416] = bytes([51]) * 32
        raw[416:448], raw[448:480], raw[480:512] = raw[296:328], raw[328:360], raw[384:416]
    if mode == 4:
        for offset, value in ((104, 1000), (128, 10), (248, 10)):
            put(raw, offset, value)
    if mode == 5:
        put(raw, 512, 8)
        raw[544:552] = b"sensor-a"
    if mode in (5, 6):
        put(raw, 520, 7)
        raw[672:679] = b"motor-a"
    if mode == 6:
        put(raw, 528, 7)
        raw[800:807] = b"motor-a"
    result = bytes(raw)
    if answer(result) is None or word(answer(result), 16):
        raise ValueError(f"invalid canonical baseline {mode}")
    return result


@dataclass(frozen=True)
class Case:
    label: str
    source: bytes


def cases():
    rows = [Case(f"baseline/{mode}", base(mode)) for mode in RANGES]

    def add(label, mode, changes):
        raw = base(mode)
        for offset, value in changes:
            raw = change(raw, offset, value)
        if not canonical(raw):
            raise ValueError("semantic case is not canonical: " + label)
        rows.append(Case(label, raw))

    edges = (-1 << 63, -SCALE - 1, -SCALE, -3 * SCALE // 4, -SCALE // 2,
             -151, -150, -149, -51, -50, -49, -1, 0, 1, 49, 50, 51,
             149, 150, 151, SCALE // 2, 3 * SCALE // 4, SCALE, SCALE + 1, (1 << 63) - 1)
    for x in edges:
        for v in edges:
            add(f"state/{x}/{v}", 0, ((16, x), (24, v)))
            if state_status(x, v) == 0:
                for stopped in (0, 1):
                    add(f"controller/{x}/{v}/{stopped}", 2,
                        ((112, x), (120, v), (240, stopped)))
                add(f"emergency/{x}/{v}", 10, ((16, x), (24, v)))
    for index, changes in enumerate((
        ((40, bytes(32)),), ((72, bytes(32)),), ((16, SCALE + 1), (40, bytes(32))),
        ((16, SCALE), (24, 1), (72, bytes(32))),
    )):
        add(f"plant-admission/{index}", 1, changes)
    for index, changes in enumerate((
        ((136, 8),), ((144, bytes(32)),), ((176, bytes(32)),),
        ((104, 9),), ((128, 11),), ((128, 7),), ((216, 10),), ((232, 11),),
        ((112, SCALE + 1),), ((112, SCALE), (120, 1)),
        ((136, 8), (104, 0), (128, 0), (112, SCALE + 1)),
        ((104, 0), (128, 0), (112, SCALE + 1)),
        ((128, 0), (112, SCALE + 1)), ((216, 10), (112, SCALE + 1)),
        ((208, 0), (216, 0), (224, 0), (232, 0)),
        ((256, 1),), ((240, 1),),
        ((104, U64), (128, U64), (248, U64), (216, U64 - 1), (232, U64)),
    )):
        add(f"controller-priority/{index}", 2, changes)
    ties = (-251, -250, -249, -151, -150, -149, -51, -50, -49, 0,
            49, 50, 51, 149, 150, 151, 249, 250, 251)
    for v in ties:
        for a in ties:
            add(f"euler-ties/{v}/{a}", 3, ((16, 0), (24, v), (368, a)))
    for index, changes in enumerate((
        ((280, 8),), ((288, 11),), ((296, bytes(32)),), ((328, bytes(32)),),
        ((384, bytes(32)),), ((480, bytes(32)),), ((368, 2 * SCALE + 1),),
        ((368, -(1 << 63)),), ((272, 1),), ((360, 1),),
        ((360, 1), (368, -2 * SCALE)), ((272, 1), (360, 1), (368, -2 * SCALE)),
        ((264, U64), (288, U64)), ((264, U64), (288, U64), (280, 8)),
        ((16, SCALE - 1), (24, 0), (368, 2 * SCALE)),
        ((16, 0), (24, SCALE), (368, 2 * SCALE)),
    )):
        add(f"advance-priority/{index}", 3, changes)
    for expiry in (0, 9, 10, 11, U64):
        for tick in (0, 7, 8, 9, 10, 11, U64):
            add(f"read/{expiry}/{tick}", 4, ((104, expiry), (128, tick)))
    for index, changes in enumerate((
        ((512, 0), (544, bytes(128))), ((520, 0), (672, bytes(128))),
        ((136, 8),), ((144, bytes(32)),), ((176, bytes(32)),),
        ((512, 128), (544, bytes(range(128))), (520, 128), (672, bytes(range(128)))),
    )):
        add(f"new-io/{index}", 5, changes)
    for authority in (1, 2, 1 << 32, 1 << 63, U64):
        add(f"authority/{authority}", 6, ((536, authority), (800, b"x")))
    for index, changes in enumerate((
        ((800, b"x"),), ((528, 0), (800, bytes(128))),
        ((520, 0), (528, 0), (672, bytes(256))),
        ((520, 128), (528, 128), (672, bytes(range(128))), (800, bytes(range(128)))),
    )):
        add(f"dispatch/{index}", 6, changes)
    for mode in (7, 8, 9):
        for begin, end in RANGES[mode]:
            for offset in range(begin, end):
                if mode == 9 and offset in range(360, 368):
                    continue
                if mode == 9 and offset in range(376, 384):
                    continue
                raw = bytearray(base(mode))
                raw[offset] ^= 0xA5
                rows.append(Case(f"preimage-byte/{mode}/{offset}", bytes(raw)))
    for offset in (360, 376):
        add(f"preimage-flag/{offset}", 9, ((offset, 1),))
    for velocity in (0, 1, 49, 50, 51, SCALE // 4, SCALE // 2, SCALE - 1, SCALE):
        bound = (100 * SCALE * SCALE - 25 * velocity * velocity - velocity * SCALE) // (100 * SCALE)
        for xsign in (-1, 1):
            for vsign in (-1, 1):
                for delta in (0, 1):
                    add(f"stopping-boundary/{velocity}/{xsign}/{vsign}/{delta}", 0,
                        ((16, xsign * (bound + delta)), (24, vsign * velocity)))

    # Fixed acceptance values from the existing Rust owner golden tests.
    x, v = SCALE // 2, 0
    for tick in range(1000):
        control = base(2)
        for offset, value in ((104, 10000), (112, x), (120, v), (128, tick),
                              (208, int(tick > 0)), (216, max(0, tick - 1)),
                              (224, int(tick > 0)), (232, max(0, tick - 1)), (248, tick)):
            control = change(control, offset, value)
        reply = answer(control)
        if reply is None or word(reply, 16):
            raise ValueError("reference closed-loop command failed")
        rows.append(Case(f"golden-controller/{tick}", control))
        advance = base(3)
        for offset, value in ((16, x), (24, v), (264, tick), (288, tick),
                              (368, word(reply, 24, True)), (376, word(reply, 40))):
            advance = change(advance, offset, value)
        result = answer(advance)
        if result is None or word(result, 16):
            raise ValueError("reference closed-loop advance failed")
        rows.append(Case(f"golden-advance/{tick}", advance))
        x, v = word(result, 24, True), word(result, 32, True)
        if tick == 0 and (x, v) != (8388608, -335544):
            raise ValueError("original first Euler step differs")
    if (x, v) != (13, -25):
        raise ValueError("original 1000-step golden differs")
    x, v = 0, SCALE
    for tick in range(100):
        emergency = change(change(base(10), 16, x), 24, v)
        reply = answer(emergency)
        rows.append(Case(f"golden-emergency/{tick}", emergency))
        advance = base(3)
        for offset, value in ((16, x), (24, v), (264, tick), (272, 1),
                              (288, tick), (360, 1), (368, word(reply, 24, True)),
                              (376, word(reply, 40))):
            advance = change(advance, offset, value)
        result = answer(advance)
        if result is None or word(result, 16):
            raise ValueError("reference emergency advance failed")
        rows.append(Case(f"golden-emergency-advance/{tick}", advance))
        x, v = word(result, 24, True), word(result, 32, True)
        if tick == 49 and v != 16:
            raise ValueError("original quantization residual differs")
        if v == 0:
            break
    if (tick + 1, x, v) != (51, 4278194, 0):
        raise ValueError("original quantized braking golden differs")
    if len(rows) != len({row.label for row in rows}):
        raise ValueError("duplicate fixed Cart case label")
    return rows


def malformed():
    sample = base(0)
    for length in range(INPUT_BYTES):
        yield f"source-length/{length}", sample[:length]
    for length in (INPUT_BYTES + 1, INPUT_BYTES + 8, CAPACITY, CAPACITY + 1):
        yield f"source-length/{length}", sample + bytes(length - INPUT_BYTES)
    for value in (0, 2, 1 << 32, U64):
        yield f"version/{value}", change(sample, 0, value)
    for value in (11, 1 << 32, U64):
        yield f"operation/{value}", change(sample, 8, value)
    for mode, ranges in RANGES.items():
        raw = base(mode)
        allowed = {i for start, end in ranges for i in range(start, end)}
        for offset in range(16, INPUT_BYTES):
            if offset not in allowed:
                yield f"padding/{mode}/{offset}", change(raw, offset, b"\xa5")
    flags = ((2, (208, 224, 240, 256)), (3, (272, 360, 376)), (9, (360, 376)))
    for mode, offsets in flags:
        for offset in offsets:
            for value in (2, 1 << 32, U64):
                yield f"boolean/{mode}/{offset}/{value}", change(base(mode), offset, value)
    for flag, value in ((208, 216), (224, 232)):
        yield f"absent-value/{flag}", change(change(base(2), flag, 0), value, 1)
    for mode, length_at, area_at in ((5, 512, 544), (5, 520, 672), (6, 520, 672), (6, 528, 800)):
        for length in (129, 1 << 32, U64):
            yield f"id-length/{mode}/{length_at}/{length}", change(base(mode), length_at, length)
        length = word(base(mode), length_at)
        for offset in range(area_at + length, area_at + 128):
            yield f"id-padding/{mode}/{offset}", change(base(mode), offset, b"\xa5")
    for mode in (3, 10):
        for x, v in ((SCALE + 1, 0), (0, -SCALE - 1), (SCALE, 1), (-(1 << 63), 0)):
            yield f"private-state/{mode}/{x}/{v}", change(change(base(mode), 16, x), 24, v)
