"""Backward proof on a finite decision graph. The pass has no access to probabilities."""
from collections import Counter

TERMINAL = (0,4,5)


def compile_actions(actions, legal, branches):
    n = len(actions)
    if n == 0 or n != len(legal) or n != len(branches):
        raise ValueError("empty or incomplete graph")
    finish = [0]*n
    proposed = bytearray(actions)
    stats = Counter(states=n)
    for i in reversed(range(n)):
        a = actions[i]
        if len(legal[i]) != 6 or a not in range(6) or not legal[i][a]:
            raise ValueError("illegal decision")
        if a in TERMINAL:
            if branches[i]:
                raise ValueError("terminal has successors")
            finish[i] = 1<<a
            continue
        if not branches[i]:
            raise ValueError("continuation missing")
        union = 0
        for child, fee in branches[i]:
            if type(child) is not int or not i < child < n or not (0 <= fee <= 2):
                raise ValueError("invalid order or fee")
            union |= finish[child]
            stats["edges"] += 1
        finish[i] = union
        if union.bit_count() == 1:
            action = union.bit_length()-1
            if not legal[i][action]:
                raise ValueError("early terminal unavailable")
            proposed[i] = action
            stats["replaced"] += 1
            stats["old_"+str(a)] += 1
            stats["new_"+str(action)] += 1

    seen = {0}
    for i in range(n):
        if i in seen and actions[i] != proposed[i]:
            stats["reachable_shortcuts"] += 1
        elif i in seen:
            seen.update(child for child,_ in branches[i])
    stats["remaining_reachable"] = len(seen)
    stats["root_changed"] = int(actions[0] != proposed[0])
    return bytes(proposed), tuple(finish), stats


def structure(world, actions):
    """List all structural results, retaining failure edges even when probability is zero."""
    keys = world["augmented"]["keys"]
    rows = world["augmented"]["edges"]
    legal = [world["law"]["masks"][i] for i,_ in keys]
    branches = []
    for n, a in enumerate(actions):
        if a in TERMINAL:
            branches.append(())
        else:
            branches.append(tuple((child, fee) for _,child,fee in rows[n][a]))
    return legal, branches
