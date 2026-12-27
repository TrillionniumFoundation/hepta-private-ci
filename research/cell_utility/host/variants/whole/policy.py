"""Whole-list choices and three visible bits. No access to raw tasks or account IDs."""
from stream_owner import require
from ..follow.policy import unique
from ..model import Model

ARMS = tuple(k+c+w for w in "01" for c in "12" for k in "RFUSP")
POLICIES = ("N", "H", "B", "C", "G", "J")+ARMS
RULE = Model({})


def choose(fit, label, cell):
    require(label in POLICIES and cell in range(-1, 8), "menu")
    if label == "N" or cell == -1:
        return "N"
    if label == "H":
        return "P20" if cell % 4 else "N"
    if label in ARMS:
        return label
    folds = fit.values() if label in ("J", "B") else [fit[label]]
    votes = [0]*len(ARMS)
    for value in folds:
        for i in (range(8) if label == "B" else [cell]):
            for j, amount in enumerate(value[i]):
                votes[j] += amount
    return ARMS[votes.index(max(votes))] if max(votes) > 0 else "N"


def select(action, rows):
    return RULE.order("R", rows, int(action[1]))[1]


def pick(kind, rows, options):
    if kind == "F":
        return unique(rows, options)
    ranks, raw = RULE.finish("R", rows, [], options)
    if kind == "R":
        return raw
    mentioned = {i for i, (_, x) in enumerate(rows) if x[2] or x[3]}
    if kind == "P" and len(mentioned) != 1:
        return []
    found = []
    for (i, variants), values in zip(options, ranks, strict=True):
        if i not in mentioned or not values:
            continue
        x = rows[i][1]
        if kind == "U":
            good = [j for j, v in enumerate(variants) if v[9]]
            if len(good) > 1:
                return []
            if good:
                found.append([i, good[0]])
        elif kind == "P" and x[8]:
            lows = [j for j, v in enumerate(variants) if v[6]]
            if len(lows) == 1 and variants[lows[0]][7]:
                found.append([i, lows[0]])
        elif x[7] and values.count(max(values)) == 1:
            j = values.index(max(values))
            v = variants[j]
            if v[9] or v[3] and v[4] and not v[10]:
                found.append([i, j])
    return found
