"""Only the selected searches after a single initialization on May 16."""
from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import (METHODS, Request, check, digest, fingerprint, usable)
from ..direct_flight_graph.wire import timed
from .state import DAYS, INITIAL, choose, keys, observe, schedule
from .wire import blank, initial, round_trip


def invoke(tool, q, arm, clocks):
    before = tool.db.flights.scans
    found = timed(clocks, "search_"+str(arm), getattr(tool, METHODS[arm]), q.origin, q.dest, q.date)
    scans = tool.db.flights.scans-before
    check(scans > 0 and (arm or scans == 1), "inventory sweeps")
    return found, scans


def refresh(tool, train, code, day, plan, reverse, clocks):
    start = tick()
    shards = [{} for _ in range(8)]
    trace, scans = [], 0
    for j, (a, b) in enumerate(train):
        part = shards[j % 8]
        for u, v in ((a, b), (b, a)):
            q = Request(u, v, day, 0)
            check((u, v) not in code, "refresh endpoint")
            found, amount = invoke(tool, q, 1, clocks)
            evidence = timed(clocks, "observe", observe, code, q, 1, found)
            for i, m in evidence.items():
                part[i] = part.get(i, 0) | m
            scans += amount
            trace.append([u, v, len(found), amount, evidence])
    rx, ledger = initial(plan, day, shards, reverse, clocks)
    clocks["elapsed"] = elapsed(start)
    check(len(trace) == 252, "refresh count")
    info = dict(date=day, calls=252, scans=scans, digest=digest(trace), wire=ledger,
                supported=int.from_bytes(rx[0], "little").bit_count(), table=digest(rx[0].hex()))
    return rx, info


def serve(tool, code, held, day, plan, rx, reverse, clocks):
    start = tick()
    seen, ledger, trace, transitions = {}, blank(), [], []
    scans = additions = removals = changes = transfers = observations = 0
    opening = rx[0]
    tasks = schedule(held, day)
    for block in range(48):
        batch = tasks[block*8:(block+1)*8]
        arms = [timed(clocks, "decide", choose, rx[i], code, q) for i, q in enumerate(batch)]
        reports = []
        for q, arm in zip(batch, arms, strict=True):
            changes += arm != choose(opening, code, q)
            transfers += arm
            found, cost = invoke(tool, q, arm, clocks)
            valid = timed(clocks, "filter", usable, q, arm, found)
            evidence = timed(clocks, "observe", observe, code, q, arm, found)
            reports.append(evidence)
            observations += len(evidence)
            scans += cost
            trace.append([vars(q), arm, digest(valid), len(found), cost])
        rx, seen, plus, minus = round_trip(plan, day, block, rx[0], seen, reports,
                                           reverse, ledger, clocks)
        additions += plus
        removals += minus
        transitions.append([rx[0].hex(), plus, minus, reports])
    check(ledger["messages"] == 14*48 and ledger["total"] == 7*48*220+ledger["up"],
          "wire accounting")
    initial_bits, final_bits = (int.from_bytes(t, "little").bit_count() for t in (opening, rx[0]))
    check(initial_bits+additions-removals == final_bits, "state drift ledger")
    summary = dict(start=initial_bits, finish=final_bits, add=additions, remove=removals,
                   changed_since_open=changes, selected_trace=digest(trace), states=digest(transitions),
                   reports=observations, transfers=transfers, calls=len(trace), scans=scans, wire=ledger)
    clocks["elapsed"] = elapsed(start)
    return rx, summary, trace


def forward(world, plan, reverse, clocks):
    start = tick()
    tool = world.fresh()
    state = fingerprint(tool)
    code = keys(world.held)
    rx, setup = refresh(tool, world.train, code, INITIAL, plan, reverse, clocks.setdefault("initial", {}))
    initial_table = rx[0]
    days, stream = {}, {}
    for day in DAYS:
        rx, days[day], stream[day] = serve(tool, code, world.held, day, plan, rx, reverse,
                                          clocks.setdefault(day, {}))
    check(fingerprint(tool) == state, "read-only path")
    counts = {k: sum(item[k] for item in days.values())
              for k in ("calls", "scans", "transfers", "add", "remove", "changed_since_open", "reports")}
    ledger = {k: sum(item["wire"][k] for item in days.values()) for k in blank()}
    check(counts["calls"] == 4608 and len(stream) == 12, "chosen trajectory")
    clocks["through_trace"] = elapsed(start)
    return dict(state=state, setup=setup, days=days, counts=counts, wire=ledger), initial_table, stream
