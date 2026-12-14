"""One clock controls raw observations, derived inputs and source-closed credit."""
import collections
import hashlib
import heapq
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "delayed_learning"))
from owner import Owner, packed
from native import Operations, build

MODES = ("observation_now", "both_delayed", "mixed")


def bits(series, index, kind):
    return hashlib.sha256(f"observation-v1/{series}/{index}/{kind}".encode()).digest()


def generate(series, size):
    values = [0]
    period = 8 * (1 + series % 3)
    for t in range(1, size + 1):
        drift = (t // 64 + series) % 3 - 1
        step = (3 if (t + series) % period < period // 2 else -3) + drift
        values.append(values[-1] + step + bits(series, t, "noise")[0] % 5 - 2)
    return values


def availability(series, size, mode):
    assert mode in MODES
    observations, labels = {0: 0}, {}
    for t in range(1, size + 1):
        a = bits(series, t, "observation")
        delay = 0 if mode == "observation_now" else 12
        if mode == "mixed":
            delay = None if a[0] < 26 else (40 if a[0] < 52 else a[1] % 11)
        observations[t] = None if delay is None else t + 1 + delay
    for t in range(1, size + 1):
        a = bits(series, t, "credit")
        nominal = None if mode == "mixed" and a[0] < 26 else t + 1 + (
            1 + a[1] % 24 if mode == "mixed" else 12)
        dependencies = (nominal, observations[t - 1], observations[t])
        labels[t] = None if None in dependencies else max(dependencies)
    return observations, labels


def features(observed, tick):
    recent = sorted(observed)[-8:]
    old, last = recent[0], recent[-1]
    previous = recent[-2] if len(recent) > 1 else last
    seasonal = (tick - 9, tick - 8)
    seasonal_ok = all(i in observed for i in seasonal)
    value = lambda i: observed[i][1]
    votes = [int(value(last) > value(previous)), int(value(last) > value(old)),
             int(sum(value(i) for i in recent) > len(recent) * value(last)),
             int(value(seasonal[1]) > value(seasonal[0])) if seasonal_ok else 0, 0, 1]
    used = sorted(set(recent) | (set(seasonal) if seasonal_ok else set()))
    sources = [[i, *observed[i]] for i in used]
    assert all(i < tick and arrived <= tick for i, arrived, _ in sources)
    return votes, sources


class Scalar:
    def __init__(self):
        self.calls = 0

    def choose(self, scores):
        self.calls += 1
        return scores.index(max(scores))

    def add(self, score, vote, label):
        self.calls += 1
        result = score + int(vote == label)
        assert 0 <= result <= 4096
        return result


def replay(values, series, mode, operations, emit=None):
    size = len(values) - 1
    times, label_times = availability(series, size, mode)
    queue = [(at, 0, i) for i, at in times.items() if at is not None]
    queue += [(at, 1, i) for i, at in label_times.items() if at is not None]
    heapq.heapify(queue)
    observed, rows, totals = {}, [], collections.Counter()
    scope = packed(["observation-v1", series, mode])
    owner = Owner(operations, scope, 1)

    def flush(now):
        while queue and queue[0][0] <= now:
            at, kind, i = heapq.heappop(queue)
            if kind == 0:
                observed[i] = (at, values[i])
                totals["observations"] += 1
            else:
                assert i in observed and i - 1 in observed
                assert max(observed[i][0], observed[i - 1][0]) <= at
                answer = int(observed[i][1] > observed[i - 1][1])
                status = owner.receive(scope, 1, str(i), at, answer)
                assert status in ("applied", "late")
                totals[status] += 1

    for tick in range(1, size + 1):
        flush(tick)
        votes, sources = features(observed, tick)
        scores = owner.scores()
        action, fresh = owner.issue(scope, 1, str(tick), tick, votes)
        assert fresh and max(observed) < tick
        row = dict(series=series, mode=mode, tick=tick, frontier=max(observed),
                   observed_count=len(observed), sources=sources, votes=votes,
                   scores=scores, action=action)
        rows.append(row)
        if emit:
            emit(row)
        # Offline evaluator only; no answer is passed to the feature or issue call.
        answer = int(values[tick] > values[tick - 1])
        totals["hits"] += int(action == answer)
        totals["last_direction_hits"] += int(votes[0] == answer)
        majority = int(sum(votes) > 3) if sum(votes) != 3 else votes[0]
        totals["majority_hits"] += int(majority == answer)
    flush(max([0] + [at for at, _, _ in queue]))
    assert not queue and owner.snapshot()["scores"] == owner.scores()
    totals.update(points=size, streams=1,
                  missing_observations=sum(t is None for t in times.values()),
                  missing_labels=sum(t is None for t in label_times.values()))
    assert totals["applied"] + totals["late"] + totals["missing_labels"] == size
    result = dict(totals=dict(totals), final_scores=owner.scores(),
                  decisions_sha256=hashlib.sha256(packed(rows).encode()).hexdigest())
    owner.close()
    return result, rows
