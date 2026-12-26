"""Exact enumeration for the declared stationary finite family."""
from collections import Counter
import json

from ...tree import answer
from .policy import ARMS, MAIN, MASKS, ORDERS, Policy, UNIVERSE, WORLDS, questions, restrict


def demos(environment):
    state = UNIVERSE
    data = []
    while questions()[state] is not None:
        x = questions()[state]
        y = answer(environment, x)
        data.append((x, y))
        state = restrict(state, x, y)
    return data


def rollout(mode, initial, lessons, online, skip=None):
    policy = Policy(mode, initial)
    actions = []
    for i, (x, y) in enumerate(lessons):
        actions.append(policy.predict(x))
        if online and i != skip:
            policy.update(x, y)
    return actions


def blocks(errors):
    return [sum(errors[i:i+10]) for i in (0, 10, 20)]+[sum(errors[30:])]


def credit(mode, initial, lessons, mistakes):
    final = sum(mistakes)
    labels = [y for _, y in lessons]
    no_service = rollout(mode, initial, lessons, False)
    comparison = sum(u != y for u, y in zip(no_service, labels, strict=True))-final
    result = Counter(frozen_minus_online=comparison)
    for i in range(len(lessons)):
        path = rollout(mode, initial, lessons, True, skip=i)
        misses = [u != y for u, y in zip(path, labels, strict=True)]
        if misses[:i+1] != mistakes[:i+1]:
            raise ValueError("credit changed the past")
        effect = sum(misses)-final
        result.update(["positive" if effect > 0 else "negative" if effect < 0 else "zero"])
        result.update(net=effect, gains=max(effect, 0), losses=max(-effect, 0))
    return result


def summary(arm, worlds, order, *, with_credit):
    agg = Counter()
    influence = Counter()
    for env in worlds:
        initial = demos(env) if arm.warm else []
        lessons = [(x, answer(env, x)) for x in order]
        path = rollout(arm.mode, initial, lessons, arm.online)
        misses = [a != y for a, (_, y) in zip(path, lessons, strict=True)]
        if with_credit and arm.online:
            influence.update(credit(arm.mode, initial, lessons, misses))
        teaching = sum(1+y for _, y in initial)
        service = len(order)+sum(misses)
        agg.update(worlds=1, demos=len(initial), teacher_reads=teaching,
                   service_reads=service, tasks=len(order), errors=sum(misses),
                   reads=teaching+service)
        agg.update({"block_"+str(i): count for i, count in enumerate(blocks(misses))})
        agg["worst_service"] = max(agg["worst_service"], service)
        agg["worst_total"] = max(agg["worst_total"], service+teaching)
    return dict(total=agg, influence=influence)


def run():
    data = {name: {arm.name: summary(arm, WORLDS, order, with_credit=name == "main")
                   for arm in ARMS} for name, order in ORDERS.items()}
    subset = [w for w in WORLDS if w[0] in MASKS[::5]]
    data["replica"] = {arm.name: summary(arm, subset, MAIN, with_credit=False) for arm in ARMS}
    return data


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
