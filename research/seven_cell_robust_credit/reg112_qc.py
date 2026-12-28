"""Check incidence, not performance. Only aggregate public metadata leaves the evaluator."""
from reg112_catalog import obtain
from collections import Counter,defaultdict
from lineage_source import check,digest,wire
import sys,json


def incidence():
    data=obtain()
    from hashlib import sha256
    check(sha256(data).hexdigest()=="609f904f4b6ae32129388da89d036e00bac511ad94223d2be1e58fc2b45b55cd")
    cases=[json.loads(line) for line in data.splitlines()]
    groups=defaultdict(set)
    out={}
    for a in sorted({row['alias'] for row in cases}):
        x=[r for r in cases if r['alias']==a]
        index=Counter()
        for r in x:
            groups[r['task_id']].add((r['task_family'],r['task_source'],r['task_version'],r['human_minutes']))
            index[r['task_id']]+=1
        out[a]=dict(tasks=len(index),count=len(x),duplicates=len(x)-len({r['run_id'] for r in x}),
                    clones=dict(Counter(str(r['cloned']) for r in x)),
                    sources=dict(Counter(str(r['task_source']) for r in x)),
                    versions=len({r['task_version'] for r in x}),
                    frameworks=len({r['scaffold'] for r in x}),caps=len({r['time_limit'] for r in x}))
    return dict(task_variants=dict(Counter(len(val) for val in groups.values())),models=out)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(incidence()))
