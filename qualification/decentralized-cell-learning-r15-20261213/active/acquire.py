"""Allocate charged transitions using only released action names."""
from collections import Counter
from math import log, sqrt
import random


def select(rule, consumed, order, rng):
    n = len(consumed)
    history = [[], [], [], []]
    for src, name in consumed:
        history[src].append(name)
    if isinstance(rule, int):
        return rule
    if rule == 'uniform':
        return order[n % 4]
    if rule == 'pair':
        return order[n % 2]
    if rule == 'batch':
        return order[(n // 8) % 4]
    if rule == 'random':
        return rng.choice(order)
    if rule == 'wake':
        if n < 4 or len(set(name for _,name in consumed)) < 2:
            return order[n % 4]
        if len(set(name for _,name in consumed)) >= 4:
            return min(order, key=lambda j: len(history[j]))
        prefix = max(4, 1 + next(i for i,x in enumerate(consumed) if x[1] != consumed[0][1]))
        counts = Counter(name for _,name in consumed[:prefix])
        return min(consumed[:prefix], key=lambda item: counts[item[1]])[0]
    if rule == 'ucb':
        rare = Counter()
        seen = set()
        for src, name in consumed:
            rare[src] += name not in seen
            seen.add(name)

        def score(j):
            size = len(history[j])
            return rare[j]/size + sqrt(2*log(n+1)/size) if size else float('inf')
        return max(order, key=score)
    if not n:
        return order[0]
    current = consumed[-1][0]
    labels = history[current]
    if rule == 'retain':
        counts = Counter(labels)
        stay = len(counts) < 2 or min(counts.values()) < 2 or set(labels[-4:]) - set(labels[:-4])
    elif rule == 'stale':
        stay = set(labels[-3:]) - set(labels[:-3])
    else:
        raise ValueError(rule)
    return current if stay else min(order, key=lambda j: len(history[j]))


def schedule(rule, logs, repetition, domain):
    streams = [iter(s) for s in logs]
    consumed = []
    order = [(i + repetition) % 4 for i in range(4)]
    rng = random.Random(f'allocate/{domain}/{repetition}')
    for _ in range(64):
        j = select(rule, consumed, order, rng)
        (name, _), _, _ = next(streams[j])
        consumed.append((j, name))
    return [j for j, _ in consumed]


def central(domain, rep, tasks, env, pairs=False):
    # Privileged reference. Only this teacher inspects the legal training menu.
    from solver import ground, env_step, applicable
    rng = random.Random(f'menu/{domain}/{rep}')
    pools = [list(ground(env, obj, s)) for obj,s,_ in tasks]
    states = [s for _,s,_ in tasks]
    count, used, link = Counter(), Counter(), Counter()
    previous = [None]*4
    for _ in range(64):
        choices = []
        for j, pool in enumerate(pools):
            for key, rule in pool:
                if applicable(rule, states[j]):
                    end = env_step(rule, states[j])
                    if end != states[j]:
                        choices.append((j,key,end))
        def cost(item):
            j, (action, _), _ = item
            return (link[previous[j], action] if pairs else 0, count[action], used[j])
        best = min(map(cost,choices))
        j, key, end = rng.choice([item for item in choices if cost(item) == best])
        link[previous[j], key[0]] += 1
        previous[j] = key[0]
        count[key[0]] += 1
        used[j] += 1
        yield j, (key, states[j], end)
        states[j] = end
