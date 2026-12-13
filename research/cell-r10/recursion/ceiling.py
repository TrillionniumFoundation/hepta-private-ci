"""Exact downstream support of any ordered 3-of-32 challenger choice."""
from itertools import permutations
import numpy as np


def reachable(parent, intent, gate1, grade2):
    # Intent is N paths x (incumbent+32 authors) x 3 worker offers per author.
    n, m, count = intent.shape
    slates = np.concatenate([np.broadcast_to(parent[:, None, None], (n, m, 1)), intent], 2)
    first = gate1[slates].argmax(2)
    finalist = np.take_along_axis(slates, first[..., None], axis=2)[..., 0]
    score = grade2[finalist]
    result = np.where(score > grade2[parent, None], finalist, parent[:, None])
    eligible = score > score[:, :1]
    eligible[:, 0] = True
    # The incumbent (j=0) must not face any strictly higher score. A challenger
    # must beat it. Both need three challengers, counting self if a challenger.
    weaker = (score[:, None, 1:] <= score[:, :, None]).sum(2)
    eligible &= weaker >= count
    support = [np.unique(z[ok]) for z, ok in zip(result, eligible)]
    return support, result, eligible


def brute(parent, intent, g, h):
    """Independent brute force for one path, including all ties."""
    wins = []
    for offer in intent:
        tasks = [int(parent), *map(int, offer)]
        wins.append(max(tasks, key=lambda k: g[k]))
    ans = set()
    for ids in permutations(range(1, len(wins)), 3):
        nominated = [wins[j] for j in (0, *ids)]
        winner = max(nominated, key=lambda k: h[k])
        ans.add(int(winner if h[winner] > h[parent] else parent))
    return ans


def all_stages(logs, slates):
    self_log = logs["self"]
    for i in range(len(self_log["worker"])):
        worker = self_log["worker"][i]
        intent = self_log["intent"][i]
        allowed, result, valid = reachable(worker, intent, *slates[2*i:2*i+2])
        for method in ["self", "swap_frozen", "swap_external"]:
            for j, x in enumerate(logs[method]["new_worker"][i]):
                assert x in allowed[j], (method, i, j, x)
        yield allowed, result, valid


def limits(allowed, values, baseline):
    """values indexed by worker and project. One winner per path versus a project-specific oracle."""
    upper, lower, per_task = [], [], []
    for choices, ref in zip(allowed, baseline, strict=True):
        delta = values[choices] - values[ref]
        project_mean = delta.mean(1)
        upper.append(project_mean.max())
        lower.append(project_mean.min())
        per_task.append(delta.max(0).mean())
    return float(np.mean(upper)), float(np.mean(lower)), float(np.mean(per_task))
