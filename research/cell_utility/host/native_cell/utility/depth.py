"""Post hoc diagnostic only. Recompute projected moments by depth without SDK or IPC."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

import numpy as np

from prefix import ACTIONS, DOMAINS, Prefix
from stream_owner import heads, require
from .reader import catalog
from .windows import load


def features(batches, alias):
    prefix = Prefix()
    for i, batch in enumerate((*batches, 0)):
        x = np.array((*prefix.before("tool" if i else "user"), 1), dtype=np.int64)
        state = 0 if i == 0 else batches[i-1]+2*int(i > 1)
        yield i, state, x, int(batch > 0)
        prefix.observe_action(alias if batch else 0, batch > 1)


def diagnosis(archive, domain, result):
    alias = ACTIONS[domain].index(next(iter(catalog(domain).values())))
    stats = np.zeros((2, 65, 65+len(ACTIONS[domain])), dtype=np.int64)
    counts = np.zeros((5, 2), dtype=np.int64)
    roster = None
    for source in ("gpt", "claude"):
        roster, _, groups = load(archive, domain, source, roster)
        for group in groups:
            for windows in group:
                for batches in windows:
                    for depth, state, x, y in features(batches, alias):
                        m = stats[int(depth > 0)]
                        m[:, :65] += np.outer(x, x)
                        m[:, 65+alias*y] += x
                        counts[state, y] += 1
    require(counts.tolist() == result["checks"][domain]["training_counts"], "recomputed training")
    weights = heads(stats)
    report = defaultdict(Counter)
    _, _, groups = load(archive, domain, "o4", roster)
    for group in groups:
        for windows in group:
            for batches in windows:
                for depth, state, x, y in features(batches, alias):
                    scores = np.asarray(weights["after_tool" if depth else "after_user"])@x
                    require((scores == scores.max()).sum() == 1, "unexpected tie")
                    host = int(scores.argmax() == alias)
                    cell = int(counts[state, 1] > counts[state, 0])
                    report[depth].update(dict(n=1, calls=y, cell=cell, host=host,
                        different=int(host != cell), host_errors=int(host != y), cell_errors=int(cell != y)))
    all_rows = sum(report.values(), Counter())
    expected = result["results"][domain]["total"]
    require(expected["abstained"] == 0 and expected["decisions"] == all_rows["n"]
            and expected["calls"] == all_rows["calls"] and all(
                expected["errors"][k] == all_rows[k+"_errors"] for k in ("cell","host")), "main totals")
    return report


if __name__ == "__main__":
    result = json.loads(Path(__file__).with_name("result.json").read_bytes())
    print(json.dumps({k: diagnosis(sys.argv[1], k, result) for k in DOMAINS}, sort_keys=True, indent=1))
