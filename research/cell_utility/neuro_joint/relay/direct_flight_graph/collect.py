"""Build graph summaries solely from training queries and public roster."""
from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import (METHODS, check, digest, fingerprint, requests, usable)
from .graph import N, minima, position, project, tables
from .wire import BIT_BYTES, distribute, timed, upload


def observe(world, previous, order, times):
    t = tick()
    tools = [world.fresh(), world.fresh()]
    expected = previous["fingerprints"]
    check(all(fingerprint(v) == expected["state"] for v in tools), "training state")
    times["setup"] = elapsed(t)
    codes, dates = world.codes, world.dates
    permitted = {tuple(sorted((codes.index(u), codes.index(v)))) for u, v in world.train}
    local = [{k: set() for k in "DEA"} for _ in range(8)]
    signatures = []
    for j, q in enumerate(requests(world.train, dates)):
        cell = local[(j//18) % 8]
        sig, scans, raw = [None, None], [0, 0], [0, 0]
        for arm in ((0, 1) if (j+order) % 2 == 0 else (1, 0)):
            before = tools[arm].db.flights.scans
            found = timed(times, "lookup_"+str(arm), getattr(tools[arm], METHODS[arm]),
                          q.origin, q.dest, q.date)
            scans[arm] = tools[arm].db.flights.scans-before
            raw[arm] = len(found)
            sig[arm] = digest(usable(q, arm, found))
            start = tick()
            for row in found:
                for leg in row if arm else [row]:
                    edge = project(leg, q.date, codes, dates)
                    if edge is None:
                        continue
                    cell["A"].add(edge)
                    if tuple(sorted((edge.u, edge.v))) in permitted:
                        cell["E"].add(edge)
                    if arm == 0:
                        cell["D"].add(edge)
            d = elapsed(start)
            key = "edge_extraction_"+str(arm)
            tm = times.setdefault(key, [0, 0])
            tm[0] += d[0]
            tm[1] += d[1]
        signatures.append([vars(q), sig, scans, raw])
    check(digest(signatures) == expected["paired"] and all(fingerprint(v) == expected["state"] for v in tools),
          "same training responses")
    return local


def build(world, prior, source, order, clocks):
    check(world.metadata() == prior["meta"], "roster")
    local = observe(world, prior, order, clocks)
    schedule = bytes.fromhex(digest([prior["meta"], source]))
    costs, all_edges, projected, tables_received = {}, {}, {}, {}
    aggregate = dict(schedule=schedule.hex(), uploads=costs, graphs={}, tables={})
    for k in ("A", "D", "E", "support"):
        values, ledger = upload(local, k, schedule, clocks.setdefault("up_"+k, {}))
        costs[k] = ledger
        if k == "support":
            check(values == set(projected["A"][0]), "bitmap-only equality")
            continue
        all_edges[k] = values
        projected[k] = timed(clocks, "compose_"+k, minima, values)
        d, t = projected[k]
        aggregate["graphs"][k] = dict(direct=len(d), via=len(t), both=len(d.keys() & t.keys()),
                                      edge_digest=digest([e.fields() for e in sorted(values)]),
                                      min_digest=digest(projected[k]))
    D, E, A = (all_edges[k] for k in "DEA")
    check(D == E <= A, "complete training direct coverage")
    projected["rotated"] = timed(clocks, "compose_rotated", minima, {e.rotated() for e in A})
    codes, dates = world.codes, world.dates
    catalog = list(requests(world.train+world.held, dates))
    check({position(q, codes, dates) for q in catalog} == set(range(N)), "global catalog")
    route = timed(clocks, "form_tables", tables, projected, catalog, prior["model"], codes, dates)
    hold = {position(q, codes, dates) for q in requests(world.held, dates)}
    check(hold <= route["removed"] and not (hold & set(projected["E"][0])),
          "held direct removal")
    extra = A-E
    keys = {tuple(sorted((e.u, e.v))) for e in extra}
    check(keys <= {tuple(sorted((codes.index(a), codes.index(b)))) for a, b in world.held},
          "only target edges added")
    aggregate["overlap"] = dict(added=len(extra), unordered=len(keys),
                                ordered=len({(e.u, e.v) for e in extra}),
                                date_pairs=len({(e.u, e.v, e.day) for e in extra}),
                                queries=len(hold & set(projected["A"][0])),
                                held=len(hold), via_A=len(hold & set(projected["A"][1])),
                                via_E=len(hold & set(projected["E"][1])),
                                changed_vs_bitmap=len(hold & (route["full"] ^ route["bitmap"])))
    for ordinal, name in enumerate(sorted(route)):
        bits = route[name]
        received, fees = distribute(bits, ordinal, schedule, clocks.setdefault("down_"+name, {}))
        tables_received[name] = received
        up = ("support" if name == "bitmap" else "E" if name.startswith("removed") else
              "D" if name.startswith("direct_train") else "A")
        total = fees["total"]+costs[up]["total"]
        aggregate["tables"][name] = dict(uploads=up, broadcast=fees, decision_digest=digest(sorted(bits)),
                                         receiver_bytes=BIT_BYTES, total=total, amortized=total/len(hold),
                                         held_transfer=len(bits & hold))
    return aggregate, projected, tables_received
