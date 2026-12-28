"""Read only materialized public blobs and derive the task solely from train counts."""
from collections import Counter, defaultdict
import json
import subprocess

from .. import clinc as c

REV = "8eb16545762be97ace75334109d73824217311f1"
BLOBS = {"train": "c7568b5661ea802c9e41204af3d30ef892dcd5c9",
         "test": "d98a6962767dd6a03cae20c31d03c7bf7e4c36af"}
THRESHOLDS = (60, 40, 25, 10, 3)


def read(repo, split):
    if split not in BLOBS:
        raise ValueError("unsupported split")
    git = ["git", "--no-lazy-fetch", "-C", str(repo)]
    name = REV+":dataset/slurp/"+split+".jsonl"
    if subprocess.check_output([*git, "rev-parse", name], text=True).strip() != BLOBS[split]:
        raise ValueError("different SLURP object")
    data = subprocess.check_output([*git, "cat-file", "blob", name])
    if subprocess.check_output([*git, "hash-object", "--stdin"], input=data).decode().strip() != BLOBS[split]:
        raise ValueError("damaged blob")
    return data


def parse(data):
    valid, excluded = [], 0
    for line in data.splitlines():
        record = json.loads(line)
        fields = [record.get(key) for key in ("sentence", "scenario", "action")]
        if any(not isinstance(s, str) or not s.strip() for s in fields):
            excluded += 1
            continue
        text, domain, action = fields
        if "/" in domain or "/" in action:
            raise ValueError("ambiguous intent key")
        valid.append((text, domain, domain+"/"+action))
    return valid, excluded


def partition(rows):
    counts = Counter((domain, label) for _, domain, label in rows)
    for threshold in THRESHOLDS:
        eligible = defaultdict(dict)
        for (domain, label), count in counts.items():
            if count >= threshold:
                eligible[domain][label] = count
        candidates = [d for d in eligible if len(eligible[d]) >= 2]
        if len(candidates) >= 10:
            break
    else:
        raise ValueError("fewer than ten eligible domains")
    names = sorted(candidates, key=lambda d: (-len(eligible[d]), -sum(eligible[d].values()), d))
    admitted = sorted(names[:10])
    summary, mapping, held = {}, {}, set()
    for domain_id, domain in enumerate(admitted):
        actions = sorted(eligible[domain], key=c.key)
        excluded = actions[:max(1, len(actions)//5)]
        held.update(excluded)
        mapping.update(dict.fromkeys(actions, domain_id))
        summary[domain] = dict(train_counts=eligible[domain], withheld=excluded)
    return mapping, held, dict(threshold=threshold, groups=summary)


def select(rows, labels, held, novel):
    return [(text, label) for text, _, label in rows
            if label in labels and ((label in held) == novel)]
