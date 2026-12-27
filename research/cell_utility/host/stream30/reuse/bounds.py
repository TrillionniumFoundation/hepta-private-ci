"""Admission upper bounds computed only from confirmed public search batches."""
from collections import Counter
from pathlib import Path
import json
import sys

from stream_owner import require
from ..connection.public import CONNECTION, answer, schedule
from .projection import panels


def bounds(trials, empty):
    sums = Counter()

    def add(category, key):
        sums[category] += 1
        sums[category+("_connect" if key[0] == CONNECTION else "_direct")] += 1
        sums[category+"_empty"] += int(empty(key))

    for episodes in trials:
        seen_in_trial = set()
        for stages in episodes:
            sums["stages"] += 1
            seen, recent = set(), []
            for group in stages:
                sums["batches"] += 1
                sums["parallel"] += len(group) > 1
                local = set()
                for key in group:
                    add("n", key)
                    if key in local:
                        add("same", key)
                        continue
                    local.add(key)
                    add("b", key)
                    if key in seen:
                        add("prior", key)
                    else:
                        add("u", key)
                        if key in seen_in_trial:
                            add("blocked", key)
                    for count in (1, 4):
                        if key in recent[-count:]:
                            add("lru"+str(count), key)
                seen.update(local)
                seen_in_trial.update(local)
                for key in group:
                    if key in recent:
                        recent.remove(key)
                    recent.append(key)
                    recent = recent[-4:]
            require(len(seen) == len({k for g in stages for k in g}), "scope keys")
    for kind in ("", "_connect", "_direct", "_empty"):
        n, b, u, m, h, x, y = (sums[k+kind] for k in ("n", "b", "u", "same", "prior", "lru1", "lru4"))
        require(n == b+m and b == u+h and 0 <= x <= y <= h, "cache bounds")
    return sums


def measure(root):
    data = panels(root)
    flights = schedule(root)
    out = {}

    def no_options(key):
        return not answer(flights, key[1:], connect=key[0] == CONNECTION)

    for k, (trials, coverage) in data.items():
        require(len(trials) == int(k[-2:])*(3 if k.startswith("first") else 9), "denominator")
        out[k] = dict(coverage=coverage, bounds=bounds(trials, no_options))
    return out


if __name__ == "__main__":
    print(json.dumps(measure(Path(sys.argv[1])), sort_keys=True))
