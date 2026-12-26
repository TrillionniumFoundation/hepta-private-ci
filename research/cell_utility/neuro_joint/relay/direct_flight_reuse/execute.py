"""Replay all 257 frozen paths. Cache hits never enter evidence until selected."""
import numpy as np

from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check, digest, fingerprint
from ..direct_flight_audit.audit import positions
from ..direct_flight_audit.bitset import EVERY, FULL, LOCAL, Paths, selected
from ..direct_flight_graph.wire import timed
from ..direct_flight_stream.online import refresh
from ..direct_flight_stream.state import DAYS, INITIAL, keys, schedule
from .cache import Cache


def init_ledgers(setup):
    return {name: dict(calls=setup["calls"], scans=setup["scans"])
            for name in ("full", "frozen", "private")}


def standalone(refs, selected_keys, cold, caches, code, scans):
    for name in refs:
        key = selected_keys[name]
        if cold or key not in caches[name]:
            refs[name]["calls"] += 1
            refs[name]["scans"] += scans[code[name]]
            caches[name].add(key)


def fees(refs, charged, source):
    costs = {}
    for name, comparator in (("frozen", 0), ("private", LOCAL)):
        gain = source[FULL][0]-source[comparator][0]
        wire = source[FULL][3]-source[comparator][3]
        n = charged-refs[name]["calls"]
        costs[name] = dict(gain=gain, extra_calls=n, wire=wire, net_10000=10000*gain-1000*n-wire)
    return costs


def simulate(world, old, prior, mode, reverse):
    start = tick()
    clocks = dict(initial={}, online={})
    tool = world.fresh()
    check(fingerprint(tool) == old["online"]["state"], "typed inventory")
    roster = keys(world.held)
    states, setup = refresh(tool, world.train, roster, INITIAL, old["plan"], reverse, clocks["initial"])
    check(setup == old["online"]["setup"], "same warm-up")
    engine = Paths(states[0])
    book = Cache(mode, world.codes)
    refs = init_ledgers(setup)
    cold = mode in ("none", "audit")
    distinct = [set(), set()]
    ledgers = {k: set() for k in refs}
    n_rows = 257
    fees_used = np.full(n_rows, setup["scans"], dtype=np.int64)
    wins = np.zeros((64, n_rows), dtype=np.int64)
    feasible = np.zeros(n_rows, dtype=np.int64)
    flips = np.zeros(n_rows, dtype=np.int64)
    cases = []
    unresolved = 0
    for day in DAYS:
        engine.start_day()
        tasks = schedule(world.held, day)
        trace, updates = [], []
        for block in range(48):
            book.advance(world.original, day, block)
            batch = tasks[8*block:8*block+8]
            slots = positions(roster, batch)
            choices = engine.freeze(slots)
            reports, real = [], []
            for cell, (q, direct, slot) in enumerate(zip(batch, choices, slots, strict=True)):
                picks = dict(full=selected(direct, FULL), frozen=selected(direct, 0),
                             private=selected(direct, LOCAL))
                chosen = picks["full"]
                multiple = direct not in (0, EVERY)
                outcomes = {}
                work, ok, gains = [0, 0], [0, 0], [0, 0]
                for action in ((chosen, 1-chosen) if multiple else (chosen,)):
                    role = int(action != chosen)
                    key = book.key(q, action)
                    distinct[role].add(key)
                    a = book.lookup(role, key, q, action, tool, roster, clocks["online"])
                    outcomes[action] = a.price
                    work[action], ok[action] = a.scans, int(a.price is not None)
                    reports.append((cell, direct if not action else EVERY ^ direct, a.facts))
                    cases.append([format(direct, "x"), action, a.signature, a.facts, a.scans, a.raw, a.price])
                    if role == 0:
                        real.append(a.facts)
                        trace.append([vars(q), chosen, a.signature, a.raw, a.scans])
                standalone(refs, {k: book.key(q, v) for k, v in picks.items()},
                           cold, ledgers, picks, work)
                if multiple:
                    best = min((p for p in outcomes.values() if p is not None), default=None)
                    gains = [int(best is not None and outcomes[j] == best) for j in (0, 1)]
                else:
                    unresolved += ok[chosen]
                direct_picked = np.unpackbits(np.frombuffer(direct.to_bytes(33, "little"), dtype=np.uint8),
                                              bitorder="little", count=n_rows).astype(bool)
                wins[slot//6] += np.where(direct_picked, *gains)
                feasible += np.where(direct_picked, *ok)
                fees_used += np.where(direct_picked, *work)
                flips += direct_picked if picks["frozen"] else ~direct_picked
            before = int.from_bytes(engine.table(FULL), "little")
            timed(clocks["online"], "apply", engine.finish_round, reports, reverse)
            table = engine.table(FULL)
            after = int.from_bytes(table, "little")
            updates.append([table.hex(), (after & ~before).bit_count(), (before & ~after).bit_count(), real])
        record = old["online"]["days"][day]
        check(digest(trace) == record["selected_trace"] and digest(updates) == record["states"],
              "actual calls and states")
    check(fingerprint(tool) == old["online"]["state"] and digest(world.records) == world.original,
          "immutable inventory")
    groups = wins-wins[:, 0, None]
    matrix = [list(row) for row in zip(wins.sum(axis=0).tolist(), feasible.tolist(), fees_used.tolist(),
                                       engine.wire(), flips.tolist(), (groups > 0).sum(axis=0).tolist(),
                                       (groups < 0).sum(axis=0).tolist(), strict=True)]
    check(matrix == prior["data"] and unresolved == prior["unresolved"], "all 257 paths")
    main, extra = book.roles
    for row in book.roles:
        check(row["logical"] == row["misses"]+row["own"]+row["other"], "lookup counts")
    check(main["logical"] == 4608 and extra["logical"] == 111, "logical queries")
    P, V = distinct
    misses = main["misses"]+extra["misses"]
    predicted = {"none": 4719, "audit": 4608+len(V), "independent": len(P)+len(V),
                 "shared": len(P | V), "half": len(P | V)}
    check(misses == predicted[mode], "exact key count")
    calls = setup["calls"]+misses
    scans = setup["scans"]+main["scans"]+extra["scans"]
    result = dict(primary=main, verifier=extra, setup=dict(calls=setup["calls"], scans=setup["scans"]),
                  calls=calls, scans=scans, standalone=refs, cache=book.stats,
                  incremental_calls=calls-refs["full"]["calls"],
                  incremental_scans=scans-refs["full"]["scans"],
                  distinct=dict(primary=len(P), verifier=len(V), both=len(P & V), union=len(P | V)),
                  advantage=fees(refs, calls, matrix), trace=digest(cases), matrix=digest(matrix),
                  unresolved=unresolved)
    clocks["total"] = elapsed(start)
    return result, clocks
