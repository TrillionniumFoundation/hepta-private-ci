"""Synthetic independent source transitions on the existing two-fragment receiver."""
from itertools import product

from ..student_teacher_crosssync.state import (Receiver, request, CATALOG, HEADER,
                                              bit, check, MODES, PART, MAP, GET)
from ..student_teacher_crossvacancy.node import offer, deliver, EMPTY

NAMES = (*MODES, "empty", "hint")
RESERVED = ({base+i for base in (*MODES.values(), MAP) for i in range(3)}
            | {base+i for base in (GET, PART) for i in range(6)}
            | set(range(EMPTY, EMPTY+12)))
CODES = sorted(set(range(256))-RESERVED)
check(len(RESERVED) == 36 and len(CODES) == 220)
Q = bytes(range(1, 7))

# Last known version, status, payload possession, new version, new status.
HISTORY = (
    (2, False, False, 2, False),
    (2, False, False, 3, True),
    (1, True, True, 1, True),
    (1, True, True, 2, False),
    (1, True, True, 2, True),
    (1, True, True, 3, True),
    (1, True, False, 1, True),
    (1, True, True, 8, True),
    (3, True, True, 4, False),
)
# None loses the directory. Bit i loses the transmitted body of slot i.
FAULT = (0, None, 1, 2, 3)
CASES = tuple(product(HISTORY, HISTORY, FAULT))


def body(s, i, v):
    return (Q+bytes([(s+i+int(v != 1)) % 2]))*4


def position(version):
    return 1+(version-1)%7


def hint(m, s):
    version = m.state[s]
    flags = m.present(s)
    x, y = [position(version[i]) if bit(flags, i) else 0 for i in (0, 1)]
    return request(CODES[64*s+8*x+y], m.generation, m.query)


def attach(s, current, poll, bodies):
    tag, g, q = HEADER.unpack(poll)
    check(tag in CODES)
    offset = CODES.index(tag)-64*s
    check(0 <= offset < 64)
    visible = divmod(offset, 8)
    needed = sum((visible[i] != position(current[i])) << i for i in (0, 1))
    equivalent = request(EMPTY+4*s+needed, g, q)
    return deliver(s, current, equivalent, bodies)


def stamp(condition, early):
    a, b, _ = condition
    j = 0 if early else 3
    return a[j], b[j], int(a[j+1])+2*int(b[j+1])


def inject(m, s, condition):
    before = stamp(condition, True)
    payloads = [body(s, i, before[i]) for i in (0, 1)]
    packets = deliver(s, before, m.poll("push", s), payloads)
    for index, p in enumerate(packets):
        if not index or condition[HEADER.unpack_from(p)[0] % 2][2]:
            check(m.receive(s, p) == "applied")
    return packets


def apply(m, s, condition, mode, retry):
    current = stamp(condition, False)
    fault = 0 if retry else condition[2]
    source = [body(s, i, current[i]) for i in (0, 1)]
    if mode == "hint":
        poll = hint(m, s)
        frames = attach(s, current, poll, source)
    else:
        poll = offer(m, s) if mode == "empty" else m.poll(mode, s)
        frames = deliver(s, current, poll, source)
    fee = len(poll)+sum(map(len, frames))
    if fault is None:
        check(s not in m.seen)
        return (fee, len(frames)-1, 0, sum(map(len, frames))), frames
    check(m.receive(s, frames[0]) == "applied")
    for i in range(2):
        if not bit(current[2], i):
            check(m.cells[2*s+i] is None)
    included = 0
    dropped = 0
    for packet in frames[1:]:
        i = HEADER.unpack_from(packet)[0] % 2
        included |= 1<<i
        if bit(fault, i):
            dropped += len(packet)
        else:
            check(m.receive(s, packet) in ("repeat", "applied"))
    # A lost attached body is retried only after opening a new request.
    follow = m.missing(s) & ~included
    for i in (0, 1):
        if bit(follow, i):
            check(mode in ("empty", "pull", "hint"))
            charge = m.fetch(s, i)
            extra, = deliver(s, current, charge, source)
            frames.append(extra)
            fee += len(charge)+len(extra)
            if bit(fault, i):
                dropped += len(extra)
            else:
                check(m.receive(s, extra) == "applied")
    return (fee, len(frames)-1, follow.bit_count(), dropped), frames


def expected(s, condition, retry):
    local = []
    target = []
    for i in (0, 1):
        v, _, held, w, active = condition[i]
        start = body(s, i, v) if held else None
        finish = body(s, i, w) if active else None
        target.append(finish)
        if retry:
            local.append(finish)
        elif condition[2] is None:
            local.append(start)
        elif bit(condition[2], i) and start != finish:
            local.append(None)
        else:
            local.append(finish)
    return local, target


def phase(m, s, condition, retry):
    visible = retry or condition[2] is not None
    local, target = expected(s, condition, retry)
    check(m.state[s] == stamp(condition, not visible))
    check(m.cells[2*s:2*s+2] == local)
    check((s in m.seen) == visible)
    complete = visible and local == target
    check(complete == (s in m.seen and not m.missing(s)))
    return complete, counts(local), counts(target)


def counts(rows):
    return sum(x is not None for x in rows), sum(x[6] for x in rows if x is not None)


def verify(m, parts):
    opened = all(x[0] for x in parts)
    active = sum(x[1][0] for x in parts)
    veto = sum(x[1][1] for x in parts)
    goal = sum(x[2][0] for x in parts)
    lost = sum(x[2][1] for x in parts)
    cn = bytearray(290)
    cn[1:7] = bytes([4*(active-veto)])*6
    cn[146:152] = bytes([4*veto])*6
    check(cn == m.tally)
    check(m.ready() == opened)
    check(m.predict(Q) == (bool(goal and not lost) if opened else None))
    if opened:
        check(active == goal and veto == lost)
    return (opened, active, veto, goal, lost)


def race(mode, selection, order, reboot, single=False):
    m = Receiver()
    m.open(1, 1)
    prior = {s: inject(m, s, selection[s]) for s in order}
    m.open(1, 2)
    first = {}
    messages = {}
    first_cost = {}
    for s in order:
        check(not m.ready())
        first_cost[s], messages[s] = apply(m, s, selection[s], mode, False)
        for frame in prior[s]:
            check(m.receive(s, frame) == "late")
        first[s] = phase(m, s, selection[s], False)
    if not single:
        verify(m, first.values())
    watermark = m.checkpoint()
    if reboot:
        m = Receiver(watermark)
        check(m.checkpoint() == watermark and not any(m.cells) and not any(m.tally))
    m.open(1, 3)
    final = {}
    retry_cost = {}
    for s in reversed(order):
        check(not m.ready())
        for frame in messages[s]:
            check(m.receive(s, frame) == "late")
        retry_cost[s], _ = apply(m, s, selection[s], mode, True)
        final[s] = phase(m, s, selection[s], True)
        check(final[s][0])
    if not single:
        check(verify(m, final.values())[0])
    m.open(1, 4)
    # Recheck a superseded catalog with a current request identifier. Test
    # fixtures synthesize this mismatch. A real single writer never emits it.
    for s in order:
        if stamp(selection[s], True) != stamp(selection[s], False):
            lower = request(MAP+s, 1, 4)+CATALOG.pack(*stamp(selection[s], True))
            check(m.receive(s, lower) == "reject")
    return {s: (first[s], first_cost[s], retry_cost[s]) for s in order}
