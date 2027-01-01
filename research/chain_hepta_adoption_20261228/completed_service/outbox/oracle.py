"""Finite, positive, two-task outbox model. No repository, I/O or external service is needed."""
from collections import Counter, deque
from itertools import permutations, product
from math import comb, factorial
from typing import NamedTuple
import json

FACTS = "DQFU"
BITS = {e: 1 << i for i, e in enumerate(FACTS)}
FULL = 15
KEYS = ("A", "B")
ACTIONS = tuple(FACTS) + ("cancel", "read", "submit", "save")
ALL = [(i, a) for i in range(2) for a in ACTIONS] + [(-1, "reopen")]


class Task(NamedTuple):
    facts: int = 0
    cancelled: bool = False
    outbox: int = 0
    ledger: int = 0
    receipt: int = 0
    local_count: int = 0
    observed: str = ""  # volatile only: empty, "missing" or the returned task key


START = (Task(), Task())


def require(ok, label):
    if not ok:
        raise ValueError(label)


def local(s, key, event):
    if event in BITS:
        if s.cancelled or s.facts & BITS[event]:
            return s
        facts = s.facts | BITS[event]
        # Atomic local storage of the final fact and its pending command.
        return s._replace(facts=facts, outbox=s.outbox + int(facts == FULL))
    if event == "cancel":
        return s._replace(cancelled=True) if s.facts != FULL else s
    if not s.outbox:
        return s
    if event == "read":
        return s._replace(observed=key if s.ledger else "missing")
    if event == "submit":
        # External contract, not a consequence of the local queue.
        # Insertion and recognition of an existing key are one ledger operation.
        if s.ledger:
            return s._replace(observed=key)
        return s._replace(ledger=s.ledger + 1, observed=key)
    if event == "save":
        if s.observed != key:
            return s
        # One local transaction. A later read sees the receipt and no pending row.
        return s._replace(receipt=s.receipt + 1, local_count=s.local_count + 1,
                          outbox=s.outbox - 1, observed="")
    raise ValueError(event)


def step(world, action):
    i, act = action
    if act == "reopen":
        return tuple(row._replace(observed="") for row in world)
    result = list(world)
    result[i] = local(world[i], KEYS[i], act)
    return tuple(result)


def phase(s):
    if s.cancelled:
        return "cancelled"
    if s.receipt:
        return "saved"
    if s.outbox:
        return "ledger_only" if s.ledger else "waiting"
    return "collecting"


def check_state(world):
    for key, s in zip(KEYS, world):
        require(0 <= s.facts <= FULL, "known facts")
        require(s.outbox in (0, 1), "one pending row")
        require(0 <= s.local_count == s.receipt <= s.ledger <= 1, "counts and receipt")
        require(s.outbox + s.receipt == int(s.facts == FULL), "all and only four facts")
        require(not s.cancelled or (s.facts != FULL and s.ledger == 0), "cancellation boundary")
        require(not s.observed or bool(s.outbox), "volatile scope")
        if s.observed:
            require(s.observed == (key if s.ledger else "missing"), "matching observation")


def rank(s):
    if s.cancelled or s.receipt:
        return 0
    if s.facts != FULL:
        return 4 - s.facts.bit_count() + 3
    if s.observed:
        return 1 if s.ledger else 2
    return 2 if s.ledger else 3


def total(world):
    return sum(map(rank, world))


def progress(world):
    # Any missing positive input in any order, then read before submitting.
    for i, s in enumerate(world):
        if s.cancelled or s.receipt:
            continue
        if s.facts != FULL:
            for event, bit in BITS.items():
                if not s.facts & bit:
                    yield i, event
        elif not s.observed:
            yield i, "read"
        else:
            yield i, "submit" if s.observed == "missing" else "save"


def edge(before, action, after):
    i, op = action
    require(step(after, action) == after, "immediate repeat")
    if op == "reopen":
        require(all(a[:-1] == b[:-1] and b.observed == "" for a, b in zip(before, after)),
                "persistent views unchanged")
        return
    require(before[1-i] == after[1-i], "different tasks do not mix")
    a, b = before[i], after[i]
    require((a.facts & b.facts) == a.facts and a.cancelled <= b.cancelled, "retained facts")
    require(a.ledger <= b.ledger and a.local_count <= b.local_count, "monotone counts")
    require(int(a.facts != FULL and b.facts == FULL) ==
            b.outbox + b.receipt - a.outbox - a.receipt, "single enqueue")
    if a.facts != b.facts:
        require(op in BITS and a.facts ^ b.facts == BITS[op], "only named evidence")
    if b.ledger > a.ledger:
        require(op == "submit" and a.outbox == 1 and a.facts == FULL, "issuance gate")
    if b.local_count > a.local_count:
        require(op == "save" and a.observed == KEYS[i] and a.ledger == 1, "recognition gate")
    if a.cancelled or a.receipt or (op == "cancel" and a.facts == FULL):
        require(a == b, "stable terminal or late cancellation")
    require(total(after) <= total(before), "rank does not grow between restarts")


def enumerate_graph():
    queue = deque([START])
    reached = {START}
    counts = Counter()
    while queue:
        state = queue.popleft()
        check_state(state)
        for action in ALL:
            result = step(state, action)
            edge(state, action, result)
            counts["edges"] += 1
            counts["changed" if result != state else "self_loops"] += 1
            i, op = action
            if op == "submit" and state[i].outbox and state[i].ledger:
                require(result[i].ledger == 1, "same external key")
                counts["repeat_submissions"] += 1
            if op == "reopen":
                for slot, old in enumerate(state):
                    if old.outbox and old.ledger:
                        # Original ledger operation completed before local receipt publication.
                        viewed = step(result, (slot, "read"))
                        finished = step(viewed, (slot, "save"))
                        require(finished[slot].receipt == finished[slot].ledger == 1, "readback")
                        retried = step(result, (slot, "submit"))
                        require(retried == viewed, "read and duplicate submit agree")
                        counts["ledger_only_reopen_slots"] += 1
            if result not in reached:
                queue.append(result)
                reached.add(result)
    # Independent census from the protocol states, not the transition code.
    for i in range(2):
        expected = {Task(mask, flag) for mask in range(FULL) for flag in (False, True)}
        expected.update(Task(FULL, False, 1, exists, 0, 0, obs)
                        for exists in (0, 1) for obs in ("", KEYS[i] if exists else "missing"))
        expected.add(Task(FULL, False, 0, 1, 1, 1))
        require({s[i] for s in reached} == expected, "single task census")
    require(len(reached) == (2 * (2**4-1) + 4 + 1)**2, "complete Cartesian product")
    require(counts["edges"] == len(reached) * len(ALL), "transition denominator")
    require(counts["edges"] == counts["changed"] + counts["self_loops"], "edge accounting")
    return reached, dict(counts)


def stable_suffixes(states):
    # Count ALL paths obeying the drain policy by dynamic programming on rank.
    ways = {}
    moves = terminals = 0
    for state in sorted(states, key=total):
        next_states = [step(state, a) for a in progress(state)]
        if not next_states:
            require(total(state) == 0 and all(s.cancelled or s.receipt for s in state), "finish")
            ways[state] = 1
            terminals += 1
            continue
        for dest in next_states:
            require(dest in ways and total(dest) + 1 == total(state), "strict progress")
        ways[state] = sum(ways[s] for s in next_states)
        moves += len(next_states)
    require(ways[START] == factorial(4)**2 * comb(14, 7), "two orderings and an interleaving")
    require(all(v > 0 for v in ways.values()), "no open state without progress")
    return dict(states=len(ways), terminal_states=terminals, policy_edges=moves,
                max_productive_steps=max(map(total, states)), from_empty_paths=ways[START])


def scenario_checks():
    count = Counter()
    for order in permutations(FACTS):
        for owners in product(range(2), repeat=4):
            state = START
            for i, event in zip(owners, order):
                state = step(state, (i, event))
            if len(set(owners)) == 2:
                require(not any(s.outbox or s.receipt or s.ledger for s in state), "split inputs")
                count["split_assignment_sequences"] += 1
            else:
                require(state[owners[0]].outbox == 1, "one matching set")
                count["same_task_sequences"] += 1
        sequence = list(order) + ["read", "submit", "save"]
        for key in range(2):
            for cut in range(len(sequence)+1):
                state = START
                for offset in range(len(sequence)+1):
                    if offset == cut:
                        state = step(state, (key, "cancel"))
                        state = step(state, (-1, "reopen"))
                    if offset < len(sequence):
                        action = (key, sequence[offset])
                        state = step(step(state, action), action)
                # A restart just after submit can require another lookup.
                for event in ("read", "save"):
                    state = step(state, (key, event))
                row = state[key]
                require(row.cancelled == (cut < 4), "cancel schedule")
                require(row.local_count == row.ledger == int(cut >= 4), "stable after reopen")
                count["cancelled_before_seal" if cut < 4 else "sealed_before_cancel"] += 1
    return dict(count)


def main():
    states, metrics = enumerate_graph()
    answer = {
        "model": "two-task-positive-outbox-v1",
        "task_ids": list(KEYS),
        "evidence_orderings_per_task": factorial(len(FACTS)),
        "action_labels_per_state": len(ALL),
        "states": len(states),
        "single_task_phases": dict(Counter(phase(s) for s in {w[0] for w in states})),
        "transitions": metrics,
        "immediate_repeat_checks": metrics["edges"],
        "stable_suffix": stable_suffixes(states),
        "ordered_examples": scenario_checks(),
        "ledger_once_and_readback": "assumed",
        "production_qualification": False,
        "p206_external_contract_verified": False,
    }
    print(json.dumps(answer, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
