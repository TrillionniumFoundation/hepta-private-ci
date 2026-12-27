"""Read only previously published diagnostics for the same structural projections."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from prefix import DOMAINS,encoded
from . import adapter as h,cell

FILES = ("actions.py","score.py","test_score.py","models.json")


def locked(models):
    for path,digest in models["sources"].items():
        h.check(sha256((h.HERE/path).read_bytes()).hexdigest()==digest)
    return {p:sha256((h.HERE/p).read_bytes()).hexdigest() for p in FILES}


def run(repo):
    tick = h.now()
    models = json.loads((h.HERE/"models.json").read_bytes())
    files = locked(models)
    metadata,staged,timing = {},{},{}
    for domain in DOMAINS:
        start = h.now()
        predictions = cell.forecast(models,domain)
        # Freeze response to each possible structural input, before reading any diagnosis.
        encoded_rows = [json.dumps(row,sort_keys=True,separators=(",",":"),default=str).encode()
                        for row in predictions]
        sealed = sha256(b"\n".join(encoded_rows)).hexdigest()
        groups,counts = h.replay(repo,domain,False,predictions.__getitem__)
        stream = sha256()
        account_set = set()
        by_method = Counter()
        records = []
        for ordinal,(key,owner,jobs) in enumerate(groups):
            account_set.add(owner)
            for teacher,job in enumerate(jobs):
                if job is None:
                    continue
                for i,(x,frozen) in enumerate(job.prefix):
                    h.check(frozen is predictions[x])
                    stream.update(encoded([ordinal,teacher,i,x]))
                    stream.update(encoded_rows[x])
                    by_method[x//6] += 1
                records.append((owner,teacher,key,job))
        h.check(sum(by_method.values())==counts["forecasts"])
        metadata[domain] = dict(complete_cases=len(records),accounts=len(account_set),counts=counts,
                                contexts=dict(by_method),response=sealed,forecasts=stream.hexdigest())
        staged[domain] = records
        timing[domain] = h.elapsed(start)
    h.check(files==locked(models))
    timing["total"] = h.elapsed(tick)
    return dict(files=files,summary=metadata),staged,timing


if __name__=="__main__":
    h.check(len(sys.argv)==3)
    result,_,times = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as file:
        print(json.dumps(times,sort_keys=True,indent=2),file=file)
    print(json.dumps(result,sort_keys=True,indent=2))
