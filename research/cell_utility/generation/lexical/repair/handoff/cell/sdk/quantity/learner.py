"""The parameter proposal sees either a voluntary ceiling or a direct reply, never a fixture."""
from collections import Counter

ARMS = ("official", "local", "budget", "ceiling", "answer", "copy")
ASK_LIMIT = ("budget", "ceiling", "demo")
AFTER = ("answer", "copy", "demo")
LIMIT, COMMIT = 71, 72


def mode(values):
    c = Counter(values)
    return min(c, key=lambda x: (-c[x], x)) if c else 0


def fit(rows):
    def table(i):
        return [mode(row[2] for row in rows if row[i] == value) for value in range(3)]
    return dict(local=mode(y for _, _, y in rows), budget=table(0), answer=table(1))


def choose(arm, table, allowed):
    """A withheld or unavailable category is encoded as zero."""
    if arm == "official":
        return 2
    if arm == "local":
        return table["local"]
    if arm in ("ceiling", "copy", "demo"):
        return allowed
    if arm not in ("budget", "answer"):
        raise ValueError("unknown public arm")
    return table[arm][allowed]
