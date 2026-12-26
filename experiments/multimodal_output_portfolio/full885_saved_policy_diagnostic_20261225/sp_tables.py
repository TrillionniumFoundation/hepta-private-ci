"""Fixed ordinals, information-equivalence constraints, and finite selection."""
import itertools
import math
from fractions import Fraction
from sp_contract import INTERNAL, FLOOR, INTERIOR

def deterministic_tables():
    result = [(0, 0, 0, 0, 0)]
    for root in (1, 2):
        for minus, plus in itertools.product(range(3), repeat=2):
            table = [root, 0, 0, 0, 0]
            start = 1 if root == 1 else 3
            table[start:start + 2] = [minus, plus]
            result.append(tuple(table))
    return tuple(result)

def corner_tables():
    return tuple(itertools.product(range(3), repeat=5))

def admit_table(table):
    if (type(table) is not tuple or len(table) != 5
            or any(type(x) is not int or x not in (0, 1, 2) for x in table)):
        raise ValueError("Exactly five ordered action indices are required")
    return table

def policy_for(table, floor):
    admit_table(table)
    if type(floor) is not bool:
        raise ValueError("The floor mode is explicit")
    rows = []
    for chosen in table:
        probabilities = tuple((FLOOR + INTERIOR * (a == chosen)) if floor
                              else float(a == chosen) for a in range(3))
        logs = tuple(math.log(x) if x > 0 else -math.inf for x in probabilities)
        rows.append((probabilities, logs))
    return tuple(rows)

def collision_groups(contexts):
    """No hidden path key. Full public state includes encoded input and clock.

    The inherited actor reads only actor15; equal actor15 is therefore a
    constraint even if the remaining full400 words differ. Full400 alone is
    also reported, but it omits the inherited encoded input and public clock.
    """
    domains = {"actor15": {}, "full_public": {}, "full400_only": {}}
    for context in contexts:
        for node in context["internal"]:
            index = INTERNAL.index(node["history"])
            actor_key = node["actor_key"]
            state_key = node["state_key"]
            public_key = state_key + actor_key[8 * 16:]
            for kind, key in (("actor15", actor_key), ("full_public", public_key),
                              ("full400_only", state_key)):
                domains[kind].setdefault(key, []).append((context["context"], index))
    return {kind: [{"key": key, "rows": rows} for key, rows in sorted(groups.items())
                   if len(rows) > 1] for kind, groups in domains.items()}

def conflicts(table, groups):
    admit_table(table)
    result = []
    for kind in ("actor15", "full_public"):
        for group_index, group in enumerate(groups[kind]):
            actions = [table[index] for _, index in group["rows"]]
            if len(set(actions)) > 1:
                result.append({"kind": kind, "rows": group["rows"],
                               "actions": actions, "group_index": group_index})
    return result

def current_conflicts(contexts, groups):
    result = []
    for kind in ("actor15", "full_public"):
        for group in groups[kind]:
            words = []
            for context_id, index in group["rows"]:
                node = contexts[context_id]["nodes"][INTERNAL[index]]
                words.append(node["policy_words"])
            if len(set(words)) > 1:
                result.append({"kind": kind, "rows": group["rows"], "words": words})
    return result

def select(menu, baseline):
    if (not menu or type(baseline) is not float or not math.isfinite(baseline)
            or [x["index"] for x in menu] != list(range(len(menu)))):
        raise ValueError("A complete ordinal menu and finite fixed baseline are required")
    accepted = [x for x in menu if x["information_valid"] and x["ce"] >= baseline]
    if not accepted:
        raise ValueError("The independent fixed baseline must remain feasible")
    return min(accepted, key=lambda x: (-x["ndu"], x["index"]))

def rational_corner(chosen):
    if type(chosen) is not int or chosen not in range(3):
        raise ValueError("Invalid action")
    return tuple(Fraction(1, 16) + Fraction(13, 16) * (a == chosen)
                 for a in range(3))
