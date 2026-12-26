"""Public training trials only. Count the first assistant parameter, never an authorization."""
from collections import Counter
import json
from pathlib import Path
import sys

from .......data import require
from .....simulator import REV, blob
from ..observation.fixture import extra
from ..transfer.history import archives, git


def amount(args):
    value = args.get("gb_amount") if isinstance(args, dict) else None
    if type(value) in (float, int) and value in (1, 2):
        return "one" if value == 1 else "two"
    return "other"


def audit(repo):
    train = frozenset(json.loads(extra(repo, "split_tasks.json"))["train"])
    tasks = [x for x in json.loads(blob(repo, "tasks.json")) if x["id"] in train]
    targets = [x["id"] for x in tasks for a in x["evaluation_criteria"]["actions"]
               if a["requestor"] == "assistant" and a["name"] == "refuel_data"]
    require(len(train) == len(tasks) == 74 and len(set(targets)) == len(targets) == 38, "old reference")
    files = archives(repo, REV)[0]
    require(len(files) == 18, "public archive inventory")
    table = {group: {outcome: Counter() for outcome in ("all", "full", "other")}
             for group in ("reference", "absent")}
    for oid in sorted(files):
        item = json.loads(git(repo, "cat-file", "blob", oid))
        trials = Counter()
        for trial in item["simulations"]:
            key = trial["task_id"]
            if key not in train:
                continue
            trials[key] += 1
            requests = [amount(c.get("arguments")) for m in trial["messages"] if m["role"] == "assistant"
                        for c in m.get("tool_calls") or () if c.get("name") == "refuel_data"]
            outcome = "full" if (trial.get("reward_info") or {}).get("reward") == 1 else "other"
            for group in ("all", outcome):
                stats = table["reference" if key in targets else "absent"][group]
                stats.update(trials=1, total_calls=len(requests), with_repeat=int(len(requests) > 1))
                stats[requests[0] if requests else "none"] += 1
        require(set(trials) == train and set(trials.values()) == {4}, "same four public trials")
        del item
    return dict(archives=len(files), training=len(train), target=len(targets), first=table)


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1])), sort_keys=True, indent=2))
