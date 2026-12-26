"""Greedy whole-record deliveries with constraints on future opening reads."""
from ..direct_flight.simulator import check


def script(day, opening, actions, placement, broadcast):
    changes = opening ^ day.target
    rounds, forbidden, offset = [], [0]*len(placement[0]), 0
    for queries, order in zip(day.rounds, placement, strict=True):
        recipient = [0]*len(queries)
        for i, position in enumerate(order):
            recipient[position] = 0 if broadcast else i
        row = []
        for item, who in zip(queries, recipient, strict=True):
            bit = 1 << item.slot
            a = actions[offset]
            wants = a != int(not opening & bit)
            if not wants and bit & changes:
                forbidden[who] |= bit
            row.append((who, bit, wants, item.coverage[a]))
            offset += 1
        rounds.append(row)
    check(offset == len(actions), "script length")
    return rounds, forbidden


def realize(day, opening, actions, placement, broadcast=False, local=False):
    check(not (local and broadcast), "retention model")
    rows, avoid = script(day, opening, actions, placement, broadcast)
    known, emitted, schedule = [0]*len(avoid), [], []
    for row in rows:
        plan = []
        for who, bit, wants, _ in row:
            if not wants or known[who] & bit:
                continue
            origin = next((i for i, record in enumerate(emitted)
                           if bit & record and not record & avoid[who]), None)
            if origin is None:
                return None
            known[who] |= emitted[origin]
            plan.append((who, origin))
        schedule.append(plan)
        for who, bit, _, record in row:
            avoid[who] &= ~bit
            emitted.append(record)
        if local:
            for who, _, _, record in row:
                if record & avoid[who]:
                    return None
                known[who] |= record

    # Reconstruct values instead of trusting coverage-set bookkeeping.
    emitted = []
    current = [opening]*len(avoid)
    messages = 0
    for row, plan in zip(rows, schedule, strict=True):
        for who, key in plan:
            record = emitted[key]
            current[who] = (current[who] & ~record) | (day.target & record)
            messages += 1
        for who, bit, wants, record in row:
            check(bool((current[who] ^ opening) & bit) == wants, "persistent action")
            emitted.append(record)
        if local:
            for who, _, _, record in row:
                current[who] = (current[who] & ~record) | (day.target & record)
    return messages
