"""Deterministic old-task preservation under immutable state separation."""
from collections import deque
from copy import deepcopy

from protocol import digest


def task_snapshot(snapshot, task):
    # All possible shared influences on execution must be included here.
    required = ("schema", "engine", "environment", "rng_rule", "resource_rule", "tasks")
    if set(snapshot) != set(required):
        raise ValueError("snapshot includes an undeclared shared influence")
    if task not in snapshot["tasks"]:
        raise ValueError("protected external task is absent")
    return [snapshot[k] for k in required[:-1]] + [snapshot["tasks"][task]]


def preserve(old, new, tasks):
    result = {}
    for task in tasks:
        before = digest(task_snapshot(old, task))
        after = digest(task_snapshot(new, task))
        result[task] = dict(equal=before == after, before=before, after=after)
    return result


def fork_task(snapshot, task, replacement):
    if task not in snapshot["tasks"]:
        raise ValueError("only an existing declared task can be rewritten")
    child = deepcopy(snapshot)
    child["tasks"][task] = deepcopy(replacement)
    return child


def equivalent(left_start, right_start, alphabet, left_step, right_step, limit=100000):
    """Explore the finite product automaton for every allowed input event.

    The step output must include the action, external query and cost effects.
    States and input events must be immutable hashable values.
    """
    if not isinstance(alphabet, tuple) or not alphabet:
        raise ValueError("supply a finite frozen input alphabet")
    start = (left_start, right_start)
    parent = {start: None}
    queue = deque([start])
    while queue:
        pair = queue.popleft()
        for event in alphabet:
            left_out, left = left_step(pair[0], event)
            right_out, right = right_step(pair[1], event)
            if left_out != right_out:
                witness = [event]
                p = pair
                while parent[p] is not None:
                    p, e = parent[p]
                    witness.append(e)
                return dict(equal=False, explored=len(parent), trace=tuple(reversed(witness)),
                            left_output=left_out, right_output=right_out)
            new = (left, right)
            if new not in parent:
                if len(parent) == limit:
                    return dict(equal=None, explored=len(parent), trace=None)
                parent[new] = (pair, event)
                queue.append(new)
    return dict(equal=True, explored=len(parent), trace=None)
