"""Conditional delivery lower bounds and first-competition checks on integer cuts."""
from itertools import combinations, product
from collections import Counter


def frontier(events, n, initial=0, reference=None, lag=0):
    """events contain (binding cut, delivered cut, credit), intervals [s,t)."""
    if lag < 0 or initial < 0:
        raise ValueError
    stop = [[] for _ in range(n+1)]
    for s, t, w in events:
        if not (0 <= s < t <= n and w > 0):
            raise ValueError
        stop[t].append((s, max(w-lag, 0)))
    floor = [initial]
    for t in range(1, n+1):
        val = floor[-1]
        if reference is not None and t == reference[0]:
            val = max(reference[1], val)
        for s, g in stop[t]:
            val = max(val, floor[s] + g)
        floor.append(val)
    return floor


def independent(events):
    s = sorted(events)
    return all(a[1] <= b[0] for a, b in zip(s, s[1:]))


def brute(events, n, lag=0):
    answer = [0]*(n+1)
    for k in range(1, len(events)+1):
        for group in combinations(events, k):
            if independent(group):
                score = sum(max(w-lag, 0) for _, _, w in group)
                end = max(t for _, t, _ in group)
                answer[end] = max(answer[end], score)
    for i in range(n):
        answer[i+1] = max(answer[i], answer[i+1])
    return answer


def check_coverage():
    # Each of the ten possible intervals is absent, worth two or worth seven.
    # Check every prefix using an exhaustive list of feasible disjoint groups.
    ends = list(combinations(range(5), 2))
    families = [(max(ends[j][1] for j in row), row)
                for k in range(1, 5) for row in combinations(range(len(ends)), k)
                if independent([ends[j] for j in row])]
    counts = Counter()
    for credits in product((0, 2, 7), repeat=len(ends)):
        events = [(s, t, w) for (s, t), w in zip(ends, credits) if w]
        exact = [0]*5
        for last, row in families:
            exact[last] = max(exact[last], sum(credits[j] for j in row))
        for i in range(4):
            exact[i+1] = max(exact[i+1], exact[i])
        assert frontier(events, 4) == exact
        counts["families"] += 1
        for c in range(1, 5):
            due = [(s,t,w) for s,t,w in events if t <= c]
            if not due:
                continue
            width = max(sum(s <= j < t for s,t,_ in due) for j in range(c))
            total = sum(w for _,_,w in due)
            assert exact[c] * width >= total
            counts["nonempty_prefixes"] += 1
            counts["sharp_at_width_gt_one"] += int(width > 1 and exact[c]*width == total)
            counts["width_gt_one"] += int(width > 1)
    # For positive lag, verify again with a brute force solver on repeated intervals.
    batch = [(0, 3, 2), (1, 4, 7), (1, 4, 7), (3, 5, 2), (4, 6, 7), (6, 8, 2)]
    for lag in range(9):
        assert frontier(batch, 8, lag=lag) == brute(batch, 8, lag)
    # A common-delivery observation after two high-value events have matured.
    weak = [(0, 3, 2), (1, 4, 7), (4, 7, 2), (5, 8, 7)]
    end_first = sum(w for _, _, w in [weak[0], weak[2]])
    optimal = frontier(weak, 8)[-1]
    assert optimal == 14 and end_first == 4
    return dict(counts, disjoint_subsets=len(families),
                finish_first=end_first, optimal=optimal, lag_trials=9)


def check_cut():
    """A finite abstract trace family with competition, entry debt and score lag.

    At cut 0 the parent of b scores 100, C0 scores 114. Four events are
    qualified, with distinct binding, ready and common-delivery cuts. At each
    binding, permit a competing parent whenever its score reaches the floor
    less the lag. A competitor gains credit also from all nonqualified events.
    No event is a native packet or a generated work transcript.
    """
    jobs = [(1, 3, 5, 2), (2, 4, 6, 7), (6, 7, 8, 2), (7, 8, 9, 7)]
    counts = Counter()
    for init, inventory, delay, parent_lag, view_lag in product(
            (100, 105, 110, 114), (0, 3, 8), (2, 5), (0, 1), (0, 2)):
        floor = frontier([(s,t,w) for s,_,t,w in jobs], 9, init,
                         reference=(delay, 114), lag=parent_lag)
        lag = max(parent_lag, view_lag)
        bound = init - 100 - inventory - lag
        for additions in product((0, 2, 5, 9), repeat=4):
            # An addition at a cut comes before any binding at that cut.
            changes = dict(zip((1, 3, 5, 7), additions))
            offbranch = 100 + inventory
            floor_actual = init
            pending, due = Counter(), Counter()
            first = None
            witnessed = False
            viewed = False
            charged = 0
            for c in range(10):
                charged += changes.get(c, 0)
                offbranch += changes.get(c, 0)
                if c == delay:
                    floor_actual = max(floor_actual, 114)
                floor_actual = max(floor_actual, due[c])
                offbranch = max(offbranch, pending[c])
                assert floor_actual >= floor[c]
                if first is None and offbranch >= floor[c] - lag:
                    first = c
                    assert offbranch <= 100 + inventory + charged
                    assert charged - (floor[c]-init) >= bound
                    witnessed = True
                if offbranch >= floor_actual - view_lag:
                    viewed = True
                    assert witnessed
                for s, ready, delivered, w in jobs:
                    if c != s:
                        continue
                    # An eligible parent can include or omit b after competition.
                    if offbranch >= floor_actual - parent_lag:
                        assert first is not None
                        pending[ready] = max(pending[ready], offbranch+w)
                        due[delivered] = max(due[delivered], offbranch+w)
                    else:
                        due[delivered] = max(due[delivered], floor_actual-parent_lag+w)
            counts["traces"] += 1
            counts["view_mismatch"] += int(viewed)
            counts["first_competition"] += int(witnessed)
            counts["positive_initial_gap"] += int(bound > 0)
            counts["early_competition"] += int(first is not None and first < delay)
            counts["positive_gap_and_mismatch"] += int(bound > 0 and viewed)
    assert counts["traces"] == 24576
    return dict(counts, missed=0)


def study():
    return {"intervals": check_coverage(), "cuts": check_cut()}
