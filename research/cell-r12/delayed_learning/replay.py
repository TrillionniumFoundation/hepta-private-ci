"""The scheduler/scorer owns labels; the learner receives only votes and arrived receipts."""
import collections
import hashlib
import heapq

from owner import Owner, packed

MODES = ("immediate", "delay12", "mixed")


def deliveries(scope, tick, mode):
    if mode != "mixed":
        return [(0 if mode == "immediate" else 12, "truth")]
    bits = hashlib.sha256(f"cell-r12/{scope}/{tick}".encode()).digest()
    if bits[0] < 26:
        return []
    delay = 40 if bits[0] < 52 else 1 + bits[1] % 24
    events = [(delay, "truth")]
    if bits[2] < 85:
        events.append((delay + 3, "repeat"))
    if bits[3] < 16:
        events.append((delay + 5, "conflict"))
    return events


def window(operations, scope, generation, calibration, records, mode, *, keep_trace=False):
    """No history-direction feature is passed through the six-bit observation port."""
    owner = Owner(operations, scope, generation)
    queue, stats, actions = [], collections.Counter(), []
    transcript = hashlib.sha256()
    gate = None

    def flush(now):
        while queue and queue[0][0] <= now:
            arrived, tick, event = heapq.heappop(queue)
            outcome = (records[tick - 1] >> 7) ^ int(event == "conflict")
            status = owner.receive(scope, generation, str(tick), arrived, outcome)
            stats[status] += 1
            transcript.update(packed(["receipt", tick, arrived, status]).encode())

    for tick, raw in enumerate(records, 1):
        flush(tick)
        votes = tuple((raw >> i) & 1 for i in range(6))
        if tick == calibration + 1:
            gate = operations.choose(owner.scores())
        action, fresh = owner.issue(scope, generation, str(tick), tick, votes)
        assert fresh
        actions.append(action)
        transcript.update(packed(["decision", tick, action, owner.scores()]).encode())
        if tick > calibration:
            # This is an offline scorer, after issuance, never a learner argument.
            label = raw >> 7
            stats["test_points"] += 1
            stats["online_hits"] += int(action == label)
            stats["frozen_hits"] += int(votes[gate] == label)
            stats["online_frozen_disagree"] += int(action != votes[gate])
        events = deliveries(scope, tick, mode)
        stats["missing"] += int(not events)
        for delay, event in events:
            heapq.heappush(queue, (tick + delay, tick, event))
        # Even zero-delay feedback is delivered only after this prediction.
        flush(tick)
    flush(len(records) + 64)
    assert not queue
    snapshot = owner.snapshot()
    assert snapshot["scores"] == owner.scores()
    learned = owner.db.execute("SELECT count(*) FROM receipts").fetchone()[0]
    assert learned + stats["missing"] == len(records)
    assert learned == stats["applied"] + stats["late"]
    stats.update(events=len(records), calibration=calibration, learned=learned, windows=1)
    owner.close()
    result = dict(counts=dict(stats), final_scores=snapshot["scores"],
                  transcript_sha256=transcript.hexdigest(), action_sha256=hashlib.sha256(bytes(actions)).hexdigest())
    return (result, actions) if keep_trace else result
