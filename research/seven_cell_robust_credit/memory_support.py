"""Inspect time support only, excluding prior households. Never parse readings."""
from collections import Counter
from hashlib import sha256
import hashlib
import json
from pathlib import Path
import sys

from london_index import ARCHIVE,assignment,eligible,frames
from meter_source import check,packed


def remaining(path):
    with path.open("rb") as f:
        check(hashlib.file_digest(f,"sha256").hexdigest()==ARCHIVE,"dataset")
    calendar = {}
    def stream():
        for key,start,raw in frames(path):
            calendar[key] = tuple(eligible(start,1+raw.count(b",")))
            yield key,start,raw
    used,_ = assignment(stream())
    free = {k:v for k,v in calendar.items() if k not in used}
    check(len(free)==4080,"holdback size")
    return free


def evaluate(path):
    free = remaining(path)
    counts = Counter("".join(map(str,h)) for h in free.values())
    return dict(counts=counts,exposure=sha256(packed(sorted(
        (k.decode("ascii"),list(value)) for k,value in free.items()
    ))).hexdigest(),eligible=[sum(i in r for r in free.values()) for i in range(4)])


if __name__=="__main__":
    print(json.dumps(evaluate(Path(sys.argv[1])),sort_keys=True,indent=2))
