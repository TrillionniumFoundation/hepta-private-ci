"""Descriptive, post hoc checks of actual byte use. No workload execution."""
from pathlib import Path
import json,sys
from hashlib import sha256
def check(q,s):
    if not q:raise ValueError(s)
def run(path):
    raw=path.read_bytes()
    check(sha256(raw).hexdigest()=='7a6d15e5d441ab98685fb14bc844fabc10ee9ef4a2137bb0a0b331333fabf2f2','receipt')
    t=json.loads(raw)['transfer']
    result={}
    worlds={}
    for task,k,arm,x,trials in t['observations']:
        z=worlds.setdefault(task,{}).setdefault(k,{})
        check(arm not in z and len(trials)==5,'worlds')
        count=[1024*(k-r[1]) for r in trials]
        charge=1628*count[-1]+593*sum(count[:4])
        z[arm]=dict(byte_counts=count,weighted_4000=charge,sse=t['scores'][task][str(k)][arm])
    for task,rows in worlds.items():
        result[task]={}
        for arm in ('wait','early','saved','uniform','balanced'):
            cheaper,same,wins,strict_wins,loss=[],[],[],[],[]
            for k,r in rows.items():
                a=r['calibrated']
                b=r[arm]
                if a['weighted_4000']<=b['weighted_4000']:cheaper.append(k)
                if a['weighted_4000']==b['weighted_4000']:same.append(k)
                if a['sse']<b['sse']:
                    wins.append(k)
                    if all(x<=y for x,y in zip(a['byte_counts'],b['byte_counts'],strict=True)):
                        strict_wins.append(k)
                if a['sse']>b['sse']:loss.append(k)
            result[task][arm]=dict(expected_le=cheaper,expected_equal=same,losses=loss,
                    wins=wins,wins_expected_le=[k for k in wins if k in cheaper],wins_all_branches_le=strict_wins)
    return dict(post_hoc=True,qualification=False,units='payload bytes',rules=result,by_branch=worlds)
if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True))
