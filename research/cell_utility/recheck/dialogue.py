"""File digests and lossless, split-qualified dialogue ID ranges only."""
import json
import re
from pathlib import Path
import sys

from transfer_domain.dialogue.events import REV,data
from transfer_domain.dialogue.fit import HERE as EXP
from .extension import HERE,digest
from prefix import root

NS = "hepta-sgd-exposure-v1"
NAME = re.compile(r"([1-9][0-9]*)_([0-9]{5})")


def collapse(keys):
    spans = []
    numbers = []
    for k in keys:
        m = NAME.fullmatch(k)
        if not m:
            raise ValueError("unexpected dialogue format")
        numbers.append(tuple(map(int,m.groups())))
    for a,b in sorted(numbers):
        if spans and spans[-1][0]==a and spans[-1][2]+1==b:
            spans[-1][2] = b
        else:
            spans.append([a,b,b])
    if len(set(keys))!=len(keys):
        raise ValueError("duplicate dialogue")
    return spans


def unit(split,printed):
    if split not in ("train","test") or not NAME.fullmatch(printed):
        raise ValueError("unqualified unit")
    return root([NS,REV,split,printed])


def export(repo):
    prior = (HERE/"transfer.json").read_bytes()
    summary = {}
    for split in ("train","test"):
        keys,files = [],{}
        for name,sha,dialogs in data(repo,split):
            files[name] = sha
            keys.extend(d["dialogue_id"] for d in dialogs)
        lock = json.loads((EXP/("frozen.json" if split=="train" else "results.json")).read_bytes())
        if files!=lock["files"] or root(sorted(keys))!=lock["identity" if split=="train" else "test_roster"]:
            raise ValueError("dialogue inventory drift")
        summary[split] = dict(assets=files,count=len(keys),ranges=collapse(keys),
            units=root(sorted(unit(split,k) for k in keys)))
    return dict(profile=NS,previous=digest(prior),revision=REV,splits=summary)


if __name__=="__main__":
    print(json.dumps(export(Path(sys.argv[1])),indent=2,sort_keys=True,allow_nan=False))
