"""Deterministic outcomes for a fixed public mock database and causal re-execution."""
from dataclasses import dataclass

from ..direct_flight.run import elapsed, labels, tick
from ..direct_flight.simulator import check, digest, fingerprint, independent, usable
from ..direct_flight_stream.online import invoke, refresh
from ..direct_flight_stream.state import DAYS, INITIAL, keys, observe, schedule, transition

STRIDE = (8**128-1)//7
COMMON = 7*(228+212)
ALL = 255


@dataclass(frozen=True, slots=True)
class Case:
    q: object
    slot: int
    group: int
    evidence: tuple
    cheap: list
    feasible: list
    scans: list
    responses: list


def load(world, path, reverse, times):
    start = tick()
    tools = [world.fresh() for _ in range(3)]
    code = keys(world.held)
    old = path["online"]
    check(all(fingerprint(v) == old["state"] for v in tools), "same state")
    rx, initial = refresh(tools[2], world.train, code, INITIAL, path["plan"], reverse,
                          times.setdefault("initial", {}))
    check(initial == old["setup"], "warm start")
    rows, scans, queries = [], initial["scans"], initial["calls"]
    for day in DAYS:
        daily = []
        for j, q in enumerate(schedule(world.held, day)):
            data, work, raw = [None, None], [0, 0], [0, 0]
            evidence = [None, None]
            for arm in ((0, 1) if (j+reverse) % 2 == 0 else (1, 0)):
                returns, work[arm] = invoke(tools[arm], q, arm, times)
                evidence[arm] = observe(code, q, arm, returns)
                raw[arm] = len(returns)
                data[arm] = usable(q, arm, returns)
            check(data == independent(world.records, q), "independent candidate lists")
            i = code[q.origin, q.dest]
            daily.append(Case(q, i*3+q.profile, i//2, tuple(evidence), labels(data), list(map(int, map(bool, data))),
                              work, [[digest(v), n, s] for v, n, s in zip(data, raw, work, strict=True)]))
            scans += sum(work)
            queries += 2
        rows.append([daily[j:j+8] for j in range(0, 384, 8)])
    check(queries == 9468 and all(fingerprint(v) == old["state"] for v in tools)
          and digest(world.records) == world.original, "evaluator cost and inventory")
    times["cache_and_verify"] = elapsed(start)
    return rows, int.from_bytes(rx[0], "little"), dict(calls=queries, scans=scans,
                                                        independent_joins=4608, setup=initial["scans"])


def update(bits, facts):
    for i, mask in facts.items():
        shift = 3*i
        if mask & 8:
            bits &= ~(7 << shift)
        bits |= (mask & 7) << shift
    return bits


def compact(before, facts):
    changed = 0
    for i, value in facts.items():
        old = before.get(i, 0)
        after = old | value
        check((old < 8 or old == after) and (value < 8 or after == value), "daily evidence")
        if old != after:
            before[i] = after
            changed += 1
    return changed


def bytes_by_link(members, entries, broadcast):
    result = []
    for cell in range(1, 8):
        receive = 576 if members else 0
        upload = 576 if members & (1 << cell) else 0
        result.append((228+3*receive+broadcast+2*upload, 212+2*receive+3*upload+2*entries[cell]))
    return result


def run_path(rows, initial, setup_scans, members, reverse=False, replay=None, private=False):
    check(0 <= members <= ALL and (not private or (members == 0 and replay is None)), "policy")
    selected = bytearray()
    groups = [0]*64
    entries = [0]*8
    feasible = scans = broadcast = incompatible = 0
    table, local = initial, [initial]*8
    order = range(7, -1, -1) if reverse else range(8)
    active = [i for i in order if members & (1 << i)]
    for daily in rows:
        cumulative = [{} for _ in range(8)]
        for batch in daily:
            offset = len(selected)
            for i, row in enumerate(batch):
                bits = local[i] if private else table
                a = 1 ^ ((bits >> row.slot) & 1)
                selected.append(a)
                groups[row.group] += row.cheap[a]
                feasible += row.feasible[a]
                scans += row.scans[a]
            if private:
                for i in order:
                    local[i] = update(local[i], batch[i].evidence[selected[offset+i]])
                continue
            previous = table
            for i in active:
                a = selected[offset+i]
                if replay is not None:
                    incompatible += replay[offset+i] != a
                    a = replay[offset+i]
                facts = batch[i].evidence[a]
                if i:
                    entries[i] += compact(cumulative[i], facts)
                table = update(table, facts)
            changes = previous ^ table
            if changes:
                records = ((changes | (changes >> 1) | (changes >> 2)) & STRIDE).bit_count()
                broadcast += min(48, 2*records)
    links = bytes_by_link(members, entries, broadcast)
    return dict(cheap=sum(groups), feasible=feasible, scans=scans+setup_scans,
                wire=sum(a+b for a, b in links), links=links, calls=4860,
                incompatible=incompatible, groups=groups, selected=bytes(selected))


def audit_full(rows, initial, result, prior, socket):
    old = prior["online"]
    decisions = result["selected"]
    table = initial.to_bytes(48, "little")
    for j, day in enumerate(DAYS):
        seen, selected, transitions = {}, [], []
        for r, batch in enumerate(rows[j]):
            reports = []
            for i, example in enumerate(batch):
                arm = decisions[384*j+8*r+i]
                selected.append([vars(example.q), arm]+example.responses[arm])
                reports.append(example.evidence[arm])
            table, seen, add, subtract = transition(table, seen, reports)
            transitions.append([table.hex(), add, subtract, reports])
        check(digest(selected) == old["days"][day]["selected_trace"]
              and digest(transitions) == old["days"][day]["states"], "full decisions and states")
    check(socket["trace"] == digest(prior), "same trace")
    delta = socket["modes"]["delta"]
    check(result["wire"] == delta["wire"] and result["scans"] == delta["scans"],
          "process totals")
    for (a, b), actual in zip(result["links"], delta["ledger"], strict=True):
        check((a, b) == (actual["root"]["sent"], actual["peer"]["sent"]), "directional links")
