"""Reference-only inventory check after the strict initial-state assertion stopped the first run."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from stream_owner import require
from .contract import ALTER, FILES, HASHES, PINS


def load(path, expected):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == expected, "not pinned")
    return json.loads(raw)


def run(root):
    key = "data/tau2/domains/retail/db.json"
    db = load(root/key, HASHES[key])
    tasks = []
    for name in FILES.values():
        payload = load(root/"data/tau2/results/final"/name, PINS[name])
        tasks.append(payload["tasks"])
    require(tasks[0] == tasks[1] == tasks[2], "references")
    totals, pairs = Counter(), Counter()
    for row in tasks[0]:
        totals["tasks"] += 1
        acts = row["evaluation_criteria"]["actions"] or []
        seen = set()
        mismatch = eligible = False
        for call in acts:
            method, arg = call["name"], call["arguments"]
            order = arg.get("order_id")
            if method in ALTER:
                eligible = True
                needed = ALTER[method]
                actual = db["orders"][order]["status"]
                require(actual in ("pending", "delivered", "cancelled", "processed"), "status vocabulary")
                pairs[needed+"_requires__"+actual+"_found"] += 1
                if actual != needed:
                    mismatch = True
                    totals["mismatched_actions"] += 1
                    totals["mismatched_prior_same_order"] += int(order in seen)
            if order and not method.startswith("get_"):
                seen.add(order)
        totals["replacement_tasks"] += int(eligible)
        totals["bad_tasks"] += int(mismatch)
        totals["bad_with_initial_override"] += int(mismatch and row["initial_state"] is not None)
    return dict(tasks=totals, status=pairs)


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, separators=(",", ":")))
