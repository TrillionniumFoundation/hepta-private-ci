"""Post-hoc pair identities from the committed six-by-six daily ledgers."""
from collections import Counter

from .report import read
from .score import utility, BILL, PAIRED


def display():
    rows = read("results")["experiment"]["rows"]
    totals, leaders = [], []
    for row in rows:
        if not row["ceilings"]:
            raise ValueError("common morning precondition")
        scores = [sum(utility(day[i]) for day in row["daily"])-BILL for i in range(len(PAIRED))]
        if max(scores) != row["ceilings"]["best_pair"]:
            raise ValueError("best fixed")
        totals.append(scores)
        leaders.append(PAIRED[scores.index(max(scores))])
    print("original winner", leaders[0])
    print("placement winners", Counter(leaders[1:]))
    print("shuffled average net, periods")
    for mean, pair in sorted(((sum(v)/160000, pair)
                             for v, pair in zip(zip(*totals[1:]), PAIRED, strict=True)), reverse=True):
        print(mean, pair)


if __name__ == "__main__":
    display()
