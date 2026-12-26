"""An exact replay of the paid, published, mode-11 path."""
from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check, digest
from ..direct_flight_credit.replay import COMMON, update
from ..direct_flight_socket.protocol import encode_short, decode_short, diff, install, ECHO
from ..direct_flight_arrival.rollout import SEEDS, ORDERS, reorder
from ..direct_flight_delay.route import assignment, accumulate
from ..direct_flight_factor.rollout import deploy
from ..direct_flight_period.rollout import round_schedule
from ..direct_flight_stream.state import DAYS, schedule, merge
from .codec import exchange, combine
from .kernel import Native

FIELDS = ("old_up", "old_down", "filtered_up", "packed_up", "packed_down", "individual_down",
          "old", "filtered", "packed", "personalized", "saved")


def legacy(base, sent, seq, reverse):
    peers = range(7, 0, -1) if reverse else range(1, 8)
    recovered = [sent[0]]
    up = down = 0
    for i in peers:
        frame = encode_short(seq, sent[i])
        recovered.append(decode_short(seq, True, frame))
        check(recovered[-1] == sent[i], "legacy upload")
        up += len(frame)+len(ECHO.pack(seq))
    value = update(base, merge(recovered))
    old, new = base.to_bytes(48, "little"), value.to_bytes(48, "little")
    payload = diff(old, new)
    for _ in peers:
        frame = encode_short(seq, payload)
        packet = decode_short(seq, False, frame)
        check(install(old, packet) == new, "legacy downlink")
        down += len(frame)+len(ECHO.pack(seq))
    return value, up, down


def bill(values):
    up, down, masked, packed_up, packed_down, private = values
    check(packed_up <= masked <= up and private <= packed_down <= down, "wire ordering")
    old, filtered = COMMON+up+down, COMMON+masked+down
    packed, total = COMMON+packed_up+packed_down, COMMON+packed_up+private
    return list(values)+[old, filtered, packed, total, old-total]


def replay(src, day, batches, index, order, native, measurements):
    local = [day.start]*8
    published, seen = day.start, [{} for _ in range(8)]
    dirty, sizes = [set() for _ in range(8)], [0]*6
    for step, batch in enumerate(batches):
        for i, (query, slot, j) in enumerate(batch):
            k = step*8+j
            a, f = day.choice[k], day.flags[k]
            check(a == 1-((local[i] >> slot) & 1), "route based on actual provisional table")
            record = src.selected(query, a).facts
            if f:
                record = merge((record, src.selected(query, 1-a).facts))
            local[i] = update(local[i], record)
            accumulate(seen[i], dirty[i], record)
        if (step+1) % 4:
            continue
        seq = 48*index+step+1
        j = step//4
        expected, old_up, old_down = day.publication[j]
        sent = [{k: seen[i][k] for k in dirty[i]} for i in range(8)]
        reference = None
        for backend in order:
            start = tick()
            if backend == "legacy":
                answer, up, down = legacy(published, sent, seq, order[0] != "legacy")
                check((answer, up, down) == (expected, old_up+35, old_down+35), "legacy trace")
            else:
                answer, amounts = exchange(published, local, list(map(len, sent)), seq,
                                           order[0] != "legacy", native[backend])
                check(answer == expected and amounts[:2] == (old_up+35, old_down+35), "new trace")
                if backend == "python":
                    sizes = [a+b for a, b in zip(sizes, amounts, strict=True)]
                if reference is None:
                    reference = amounts
                check(amounts == reference, "same coded sizes")
            duration = elapsed(start)
            measurements[backend] = [v+u for v, u in zip(measurements[backend], duration, strict=True)]
        published = answer
        local = [published]*8
        dirty = [set() for _ in range(8)]
    check(published == day.end and sum(sizes[:2]) == day.wire, "same day")
    return sizes


def anchor(src, days, old):
    arms = b"".join(d.choice for d in days)
    flags = b"".join(d.flags for d in days)
    wins = b"".join(d.wins for d in days)
    c, p = flags.count(1), flags.count(3)
    h = sum(w for f, w in zip(flags, wins, strict=True) if f == 1)
    scans = src.setup["scans"]+sum(d.initial_scans for d in days)
    empty = sum(d.empty for d in days)
    core = digest([arms.hex(), [v for d in days for v in d.publication], scans, empty])
    trace = digest([core, flags.hex(), [v for d in days for v in d.second]])
    record = [c, p, h, sum(wins)-h, scans+sum(d.extra_scans for d in days),
              COMMON+sum(d.wire for d in days), sum(d.rounds for d in days), 0, 4608-empty+h,
              int(c+p > 0), trace]
    check(record == old, "published mode-11 observations")


def perform(src, reverse, prior, clocks, calls):
    t = tick()
    order = ("legacy", "python", "c", "hia")
    if reverse:
        order = order[::-1]
    native = {"python": combine, "c": Native(calls["c"]), "hia": Native(calls["hia"])}
    measurements = {k: [0, 0] for k in order}
    assignments = [assignment(s)[0] for s in SEEDS]
    roster = [schedule(src.world.held, d) for d in DAYS]
    records = []
    for j, mode in enumerate(ORDERS):
        tasks = [reorder(q, mode, d) for q, d in zip(roster, DAYS, strict=True)]
        panels = []
        for i, selected in enumerate(assignments):
            sizes, days, state = [0]*6, [], src.initial
            for idx, (queries, choice) in enumerate(zip(tasks, selected, strict=True)):
                batches = round_schedule(queries, choice, src.roster)
                day = deploy(src, batches, idx, state, "11", reverse, None, None)
                values = replay(src, day, batches, idx, order, native, measurements)
                sizes = [a+b for a, b in zip(sizes, values, strict=True)]
                state = day.end
                days.append(day)
            old = prior["panels"][j][i]["11"]
            anchor(src, days, old)
            entry = bill(sizes)
            check(entry[6] == old[5], "original total")
            panels.append(entry)
        records.append(panels)
    clocks["exchange"] = measurements
    clocks["rollout"] = elapsed(t)
    rows = [row for panel in records[1:] for row in panel]
    return dict(fields=list(FIELDS), old_order=records[0], new_orders=records[1:],
                totals=[sum(v) for v in zip(*rows, strict=True)], worst=min(r[-1] for r in rows),
                best=max(r[-1] for r in rows), wins=sum(r[-1] > 0 for r in rows), barriers=17*4*144)
