"""After disclosure, correct the group count while retaining the original frozen study."""
from collections import Counter
from hashlib import sha256
import json
import sys

from ..model import check
from .freeze import HERE,read
from .targets import align,archive,waves


def audit(repo):
    records,meta = archive(repo)
    data = read("results.json")
    check(data["metadata"]==meta,"input")
    matched,summary = align(records["gpt"],records["o4"])
    check(data["match"]==summary,"allocation")
    counts = None
    for k,items in matched.items():
        per_task = Counter(i for x,y,i in items)
        per_owner = Counter(i%8 for x,y,i in items)
        matrix = [[len(y) for _,y,_ in block] for block in waves(items)]
        actual = [per_owner[i] for i in range(8)]
        check(list(map(sum,zip(*matrix,strict=True)))==actual,"wave ledger")
        check(sum(actual)==summary["used"] and max(actual)<=512,"owner support")
        check(max(per_task.values())==summary["owner_max"],"original task peak")
        for label,source in (("forward",matrix),("reverse",matrix[::-1])):
            for arm in data["updated"][k][label].values():
                check([sum(v) for v in source]==[w["events"] for w in arm["waves"]],"row count")
        corrected = dict(tasks=summary["tasks"],task_max_rows=max(per_task.values()),
                         owner_rows=actual,owner_max_rows=max(actual),forward=matrix)
        check(counts in (None,corrected),"same frequencies")
        counts = corrected
    return dict(source=sha256((HERE/"results.json").read_bytes()).hexdigest(),counts=counts)


if __name__=="__main__":
    print(json.dumps(audit(sys.argv[1]),sort_keys=True,indent=1))
