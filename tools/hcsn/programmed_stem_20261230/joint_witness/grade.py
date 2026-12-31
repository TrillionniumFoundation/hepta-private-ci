"""Only this separate process compares predictions to reconstructed inventory."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import numpy as np
import provider
from infer import HERE,digest


def require(x):
    if not x:
        raise RuntimeError('grade mismatch')


def sums(values):
    return [int(np.count_nonzero(v)) for v in values]


def reference(tag):
    frozen=json.loads((HERE/(tag.upper()+'_PREDICTIONS.json')).read_bytes())
    stored=json.loads((HERE/(tag.upper()+'_SOURCE.json')).read_bytes())
    with np.load(HERE/'.scratch'/(tag+'-decisions.npz'),allow_pickle=False) as f:
        decisions={k:f[k] for k in f.files}
    require(digest(decisions)==frozen['arms'])
    data,mask,altered,families=provider.create(tag)
    require(digest(data)==stored['sources']==frozen['source'])
    size=mask.sum(1)
    require(np.all(abs(size-altered.sum(1))==1))
    exact=[]
    for query,x in zip(data['query'],size):
        d,n,limit=map(int,re.findall(r'[0-9]+',query))
        expected=n*x+n*(n-1)*d//2 if '项和' in query else x+(n-1)*d
        exact.append((expected,expected<=limit))
    total,eligible=np.asarray(exact).T
    return decisions,size,total,eligible.astype(bool),families


def outcome(row,y,total,eligible):
    predicted,v,live,undo,bind=row.T
    require(np.array_equal(live,undo) and np.array_equal(live,bind))
    used=live.astype(bool)
    correct=used&(v==total)&(predicted==y)
    return sums((correct,used&eligible&~correct,used&~eligible,~used&eligible,~used&~eligible,
                 predicted<0,(predicted>=0)&(predicted!=y),used))


def run(tag):
    rows,y,total,eligible,faces=reference(tag)
    scores={k:outcome(v,y,total,eligible) for k,v in rows.items()}
    require(all(sum(t[:5])==len(y) for t in scores.values()))
    require(scores['copy']==scores['primary'])
    byface=[]
    for f in range(len(provider.FACES[tag])):
        sel=faces==f
        byface.append(dict(n=int(sel.sum()),eligible=int(eligible[sel].sum()),
                      scores={k:outcome(rows[k][sel],y[sel],total[sel],eligible[sel])
                              for k in ('primary','joint','pixel_joint','secondary')}))
    channel={}
    for k in ('secondary','rough_B'):
        a=rows['primary'][:,0]
        b=rows[k][:,0]
        linked=(a>=0)&(b>=0)
        channel[k]=sums((linked,linked&(a!=b),linked&(a==b)&(a!=y),
                         (a>=0)&(a!=y)&(b==y),(b>=0)&(b!=y)&(a==y)))
    return dict(split=tag,n=len(y),eligible=int(eligible.sum()),scores=scores,
                legend=['correct','wrong_value','ineligible_accepted','missed','ineligible_skipped',
                        'no_consensus_or_reject','wrong_digit','reserved_then_undone'],
                pair_order=['both_read','disagree','both_same_wrong','A_wrong_B_right','B_wrong_A_right'],
                pairing=channel,faces=byface)


if __name__=='__main__':
    print(json.dumps(run(sys.argv[1]),sort_keys=True,indent=1))
