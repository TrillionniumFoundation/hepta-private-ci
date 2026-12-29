"""Extract only eligible, previously unused series, keeping the original ordering."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys
from ..frequency_transfer_20261228.protocol import REPOS,select


def rest(raw,used):
    if tuple(raw)!=REPOS or select(raw)!=used:
        raise ValueError('unexpected source')
    seen = {(s['repo'],s['workflow']) for s in used}
    done = {i for s in used for i in s['run_ids']}
    result = []
    for repo in REPOS:
        by_id = {}
        for page in raw[repo]:
            for item in page:
                by_id.setdefault(item[0],item)
        groups = defaultdict(list)
        for i,key,t,flag in by_id.values():
            if flag in ('success','failure') and (repo,key) not in seen:
                groups[key].append((t,i,int(flag=='success')))
        series = []
        for key,rows in groups.items():
            times = Counter(r[0] for r in rows)
            valid = sorted(r for r in rows if times[r[0]]==1)
            if len(valid)>=48:
                series.append((-len(valid),key,valid))
        for _,key,rows in sorted(series):
            t,ids,y = zip(*rows[-128:])
            if not done.isdisjoint(ids):
                raise ValueError('run overlap')
            done.update(ids)
            result.append(dict(repo=repo,workflow=key,t=list(t),run_ids=list(ids),y=list(y)))
    return result


if __name__=='__main__':
    print(json.dumps(rest(*[json.loads(Path(p).read_bytes()) for p in sys.argv[1:]]),
                     separators=(',',':')))
