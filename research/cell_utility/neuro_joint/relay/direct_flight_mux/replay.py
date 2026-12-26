"""Paid observations only. No use of unseen arms or a paired price oracle."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check, digest, encode
from ..direct_flight_bound.run import dependencies
from ..direct_flight_credit.replay import COMMON, update
from ..direct_flight_delay.route import assignment, accumulate
from ..direct_flight_arrival.rollout import SEEDS, ORDERS, reorder
from ..direct_flight_stream.state import DAYS, schedule, merge
from ..direct_flight_period.rollout import round_schedule
from ..direct_flight_retry.run import HERE as RETRY, lock as retry_lock, provider
from ..direct_flight_factor.run import HERE as FACTOR, lock as factor_lock
from ..direct_flight_factor.rollout import deploy
from ..direct_flight_delta.run import HERE as DELTA, lock as delta_lock
from ..direct_flight_delta.replay import anchor, bill
from ..direct_flight_delta.codec import exchange, combine
from ..direct_flight_fused.channel import Ledger, terminal
from ..direct_flight_rank import rank
from ..direct_flight_rank.run import lock as rank_lock, HERE as RANK
from .code import Code, END, PROFILES
from .run import HERE, lock as mux_lock

FILES = ("replay.py", "source.json", "test_replay.py", "../direct_flight_delta/results.json",
         "../direct_flight_factor/selection.json", "../direct_flight_rank/source.json",
         "../direct_flight_defer/test_defer.py")
MODES = ("rank", *PROFILES)
CODES = {k: Code.make(144, k) for k in PROFILES}


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def cycle(mode, seq, base, provisional, reverse):
    """
    Encode, read and apply the actual ranked masks for one round.
    Return directional lengths and counts of one-byte empty frames.
    """
    code = CODES.get(mode)
    pack = code.encode if code else rank.packet
    unpack = code.decode if code else rank.read
    up = [base ^ local for local in provisional]
    peers = range(7, 0, -1) if reverse else range(1, 8)
    charge = [0, 0, 0, 0]
    for i in peers:
        msg = pack(seq, up[i])
        value = unpack(seq, msg)
        check(value == up[i], "incoming")
        up[i] = value
        charge[0] += len(msg)
        charge[2] += len(msg) == 1
    shared, _, *down = combine(base, up)
    for i in peers:
        msg = pack(seq, down[i])
        installed = provisional[i] ^ unpack(seq, msg)
        check(installed == shared, "outgoing")
        charge[1] += len(msg)
        charge[3] += len(msg) == 1
    return shared, charge


def settle(amounts, totals, ledger):
    for root, peer in ledger:
        check(peer.summary() == [144, 144, 144, 0, 0], "complete upstream")
        check(root.summary() == [144, 144, 143, 1, 0], "pending final")
        root.finish(terminal(144))
        check(not root.pending, "terminal echo")
    out = {}
    for mode, (up, down, tiny_up, tiny_down) in amounts.items():
        down += 7*len(terminal(144) if mode == "rank" else END)
        out[mode] = [up, down, tiny_up, tiny_down, COMMON+up+down]
    check(out["rank"][-1]+7*(4*144-2) <= totals[9], "no larger than ranked budget")
    check(out["rank"][-1]-out["full"][-1] == 14*144, "one byte saving per frame")
    check([out[k][-1] for k in MODES] == sorted((r[-1] for r in out.values()), reverse=True),
          "monotone lengths")
    return out


def replay(src, days, calendars, reverse, clocks):
    sequence = 0
    amounts = {k: [0]*4 for k in MODES}
    ledger = [(Ledger(True, 144), Ledger(False, 144)) for _ in range(7)]
    control = [0]*6
    order = MODES[::-1] if reverse else MODES
    for day, batches in zip(days, calendars, strict=True):
        base = day.start
        local = [base]*8
        seen, dirty = [{} for _ in range(8)], [set() for _ in range(8)]
        for step, batch in enumerate(batches):
            for i, (q, slot, k) in enumerate(batch):
                j = 8*step+k
                arm = day.choice[j]
                check(arm == 1-((local[i] >> slot) & 1), "same action")
                facts = src.selected(q, arm).facts
                if day.flags[j]:
                    facts = merge((facts, src.selected(q, 1-arm).facts))
                local[i] = update(local[i], facts)
                accumulate(seen[i], dirty[i], facts)
            if (step+1) % 4:
                continue
            sequence += 1
            target, u, d = day.publication[step//4]
            rebuilt, costs = exchange(base, local, list(map(len, dirty)), 4*sequence, reverse)
            check(rebuilt == target and costs[:2] == (u+35, d+35), "ten-bit control")
            control = [a+b for a, b in zip(control, costs, strict=True)]
            for mode in order:
                t = tick()
                new, row = cycle(mode, sequence, base, local, reverse)
                clocks[mode] = [a+b for a, b in zip(clocks[mode], elapsed(t), strict=True)]
                check(new == target, "same broadcast table")
                amounts[mode] = [a+b for a, b in zip(amounts[mode], row, strict=True)]
            # One identical clean sequence covers all five verified deliveries.
            for root, peer in ledger:
                peer.propose(sequence)
                root.accept(sequence)
                root.propose(sequence)
                peer.accept(sequence)
            base, local = target, [target]*8
            dirty = [set() for _ in range(8)]
        check(day.end == base, "day-end table")
    check(sequence == 144, "session length")
    totals = bill(control)
    return totals, settle(amounts, totals, ledger)


def perform(src, reverse, prior, old, clocks):
    t = tick()
    orders = [assignment(s)[0] for s in SEEDS]
    roster = [schedule(src.world.held, d) for d in DAYS]
    stats = {k: [0, 0] for k in MODES}
    results = []
    previous = [old["old_order"]]+old["new_orders"]
    for j, order in enumerate(ORDERS):
        tasks = [reorder(qs, order, d) for qs, d in zip(roster, DAYS, strict=True)]
        panels = []
        for k, placement in enumerate(orders):
            calendars = [round_schedule(qs, plan, src.roster) for qs, plan in zip(tasks, placement, strict=True)]
            days, state = [], src.initial
            for i, batches in enumerate(calendars):
                day = deploy(src, batches, i, state, "11", reverse, None, None)
                state = day.end
                days.append(day)
            anchor(src, days, prior["panels"][j][k]["11"])
            count = len(src.cache)
            amounts, data = replay(src, days, calendars, reverse, stats)
            check(count == len(src.cache) and previous[j][k] == amounts, "same searches and costs")
            panels.append(data)
        results.append(panels)
    clocks["cycles"] = stats
    clocks["rollout"] = elapsed(t)
    return dict(fields=["up", "down", "empty_one_byte_up", "empty_one_byte_down", "total"],
                original=results[0], reordered=results[1:])


def run(repo, order, clock):
    t = tick()
    source = lock()
    check(source == json.loads((HERE/"replay_source.json").read_bytes()) and order in ("0", "1"), "source")
    dependencies()
    check(rank_lock() == json.loads((RANK/"source.json").read_bytes()), "rank source")
    check(retry_lock() == json.loads((RETRY/"source.json").read_bytes()), "retry")
    prior = json.loads((FACTOR/"selection.json").read_bytes())
    saved = json.loads((DELTA/"results.json").read_bytes())
    check(factor_lock() == prior["source"] and saved["selection"] == digest(prior), "prior selected")
    check(saved["source"] == delta_lock() and mux_lock() == json.loads((HERE/"source.json").read_bytes()),
          "previous sources")
    reverse = bool(int(order))
    result = dict(source=source, prior=digest(saved))
    times = dict(reverse=int(reverse), units="ns [wall,cpu]")
    for name in ("original", "exchanged"):
        clocks = times.setdefault(name, {})
        src = provider(repo, name, reverse, False, clocks.setdefault("harness", {}))
        report = perform(src, reverse, prior[name]["observed"], saved[name]["report"], clocks)
        actual = src.accounting()
        check(actual == saved[name]["physical"], "same physical searches")
        result[name] = dict(physical=actual, report=report)
    times["total"] = elapsed(t)
    Path(clock).write_bytes(encode(times)+bytes([10]))
    return result


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
