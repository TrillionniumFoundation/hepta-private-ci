"""Reuse the known mode-11 observations, including the warm-up shard assignment."""
from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import Request, check, digest, fingerprint
from ..direct_flight_stream.online import invoke
from ..direct_flight_stream.state import INITIAL, observe, DAYS, schedule, merge
from ..direct_flight_credit.replay import COMMON, update
from ..direct_flight_delay.route import assignment
from ..direct_flight_arrival.rollout import SEEDS, ORDERS, reorder
from ..direct_flight_period.rollout import round_schedule
from ..direct_flight_factor.rollout import deploy
from ..direct_flight_delta.replay import anchor
from ..direct_flight_delta.codec import combine
from .bucket import CODES, decode


def warm(src, clocks):
    t = tick()
    tool = src.world.fresh()
    shards, records = [0]*8, []
    for j, (a, b) in enumerate(src.world.train):
        for u, v in ((a, b), (b, a)):
            q = Request(u, v, INITIAL, 0)
            rows, sweeps = invoke(tool, q, 1, clocks)
            facts = observe(src.roster, q, 1, rows)
            shards[j % 8] = update(shards[j % 8], facts)
            records.append([u, v, len(rows), sweeps, facts])
    check(src.expected == fingerprint(tool) and len(records) == 252, "warm inventory")
    check(digest(records) == src.setup["digest"], "same paid setup")
    value = 0
    for v in shards:
        value |= v
    check(value == src.initial, "same warm state")
    clocks["total"] = elapsed(t)
    return shards


def trace(src, days, batches):
    base = src.initial
    states, changes = [base], [[] for _ in range(8)]
    for day, rows in zip(days, batches, strict=True):
        check(day.start == base, "initial state")
        local = [base]*8
        for step, queries in enumerate(rows):
            for i, (q, slot, j) in enumerate(queries):
                k = step*8+j
                a = day.choice[k]
                check(a == 1-((local[i] >> slot) & 1), "same policy")
                facts = src.selected(q, a).facts
                if day.flags[k]:
                    facts = merge((facts, src.selected(q, 1-a).facts))
                local[i] = update(local[i], facts)
            if (step+1) % 4 == 0:
                for inputs, current in zip(changes, local, strict=True):
                    inputs.append(current ^ base)
                base = day.publication[step//4][0]
                states.append(base)
                local = [base]*8
        check(base == day.end, "final state")
    check(len(states) == 145, "all barriers")
    return states, changes


def simulate(mode, states, changes, reverse):
    code = CODES[mode]
    up = down = empty_up = empty_down = 0
    peers = range(7, 0, -1) if reverse else range(1, 8)
    base = states[0]
    for seq, row in enumerate(zip(*changes, strict=True), 1):
        received = [row[0]]+[None]*7
        for i in peers:
            packet = code.encode(seq, row[i])
            received[i] = decode(code, seq, packet)
            check(received[i] == row[i], "upstream")
            up += len(packet)
            empty_up += len(packet) == 1
        new, _, *personal = combine(base, received)
        check(new == states[seq], "reference state")
        for i in peers:
            packet = code.encode(seq, personal[i])
            answer = decode(code, seq, packet)
            check(base ^ row[i] ^ answer == new, "endpoint")
            down += len(packet)
            empty_down += len(packet) == 1
        base = new
    down += 14
    return [up, down, empty_up, empty_down, COMMON+up+down]


def evaluate(states, changes, reverse, clocks):
    results = {}
    for kind in reversed(CODES) if reverse else CODES:
        t = tick()
        row = simulate(kind, states, changes, reverse)
        clocks[kind] = [a+b for a, b in zip(clocks[kind], elapsed(t), strict=True)]
        results[kind] = row
    joint, original = results["bucket"], results["full"]
    check(joint[2:4] == results["header"][2:4] == results["implicit"][2:4], "same tiny events")
    for i in range(2):
        check(original[i]-joint[i] == joint[i+2], "exact one-byte gain")
        check(joint[i] <= results["header"][i], "body improvement")
    return results


def perform(src, reverse, selected, prior, clocks):
    t = tick()
    plans = [assignment(s)[0] for s in SEEDS]
    tasks = [schedule(src.world.held, d) for d in DAYS]
    samples, frozen = [], None
    anchors = [prior["original"]]+prior["reordered"]
    cycles = {k: [0, 0] for k in CODES}
    for j, order in enumerate(ORDERS):
        queries = [reorder(qs, order, d) for qs, d in zip(tasks, DAYS, strict=True)]
        records = []
        for k, placement in enumerate(plans):
            batches = [round_schedule(qs, p, src.roster) for qs, p in zip(queries, placement, strict=True)]
            days, state = [], src.initial
            for i, batch in enumerate(batches):
                item = deploy(src, batch, i, state, "11", reverse, None, None)
                state = item.end
                days.append(item)
            anchor(src, days, selected["panels"][j][k]["11"])
            count = len(src.cache)
            states, changes = trace(src, days, batches)
            check(len(src.cache) == count, "replay cannot add searches")
            result = evaluate(states, changes, reverse, cycles)
            for kind in ("full", "implicit", "day"):
                check(result[kind] == anchors[j][k][kind], "same previous framing")
            if j == k == 0:
                frozen = states, changes
            records.append(result)
        samples.append(records)
    clocks["rollout"] = elapsed(t)
    clocks["cycles"] = cycles
    return dict(original=samples[0], reordered=samples[1:], fields=prior["fields"]), frozen
