"""Incremental exact fixed-policy DAG recurrence; no model or law construction."""
import heapq


def build_reverse_index(law, after_actions, counts):
    n = law['n']
    if len(after_actions) != n:
        raise ValueError('complete fixed extent required')
    predecessors = [set() for _ in range(n)]
    for i, action in enumerate(after_actions):
        if type(action) is not int or not 0 <= action < 6 or not law['masks'][i][action]:
            raise ValueError('legal candidate action required')
        if action in (0, 4, 5):
            continue
        for probability, child, _fee in law['edges'][i][action]:
            if not i < child < n or probability < 0:
                raise ValueError('strict DAG and nonnegative dependency required')
            counts['candidate_policy_edges_scanned'] += 1
            if probability:
                predecessors[child].add(i)
    counts['reverse_indices_built'] += 1
    return predecessors


def incremental_with_index(law, before_actions, after_actions, before_values,
                           row, predecessors, counts):
    n = law['n']
    if not (len(before_actions) == len(after_actions) == len(before_values)
            == len(predecessors) == n):
        raise ValueError('complete fixed extent required')
    changed = [i for i in range(n) if before_actions[i] != after_actions[i]]
    queue = [-i for i in changed]
    heapq.heapify(queue)
    scheduled = set(changed)
    values = list(before_values)
    updated = []
    changed_values = []
    last = n
    counts['incremental_passes'] += 1
    if counts['incremental_passes'] > 64:
        raise ValueError('64 frozen incremental passes')
    while queue:
        i = -heapq.heappop(queue)
        if i >= last:
            raise ValueError('strictly decreasing one-update order')
        last = i
        counts['incremental_rows'] += 1
        if counts['incremental_rows'] > 28560:
            raise ValueError('frozen total recurrence row cap')
        value = row(law, after_actions, i, values)
        updated.append(i)
        if value != before_values[i]:
            values[i] = value
            changed_values.append(i)
            for parent in predecessors[i]:
                if parent not in scheduled:
                    scheduled.add(parent)
                    heapq.heappush(queue, -parent)
    return values, changed, updated, changed_values
