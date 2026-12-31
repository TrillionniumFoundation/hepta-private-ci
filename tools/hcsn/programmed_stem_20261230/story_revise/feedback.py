"""Frozen binding, full candidate execution on readback scores, retrospective feedback."""
from pathlib import Path
from collections import Counter, defaultdict
from decimal import Decimal
import numpy as np
import json,sys,subprocess
D=Path(__file__).resolve().parent
T=D.parent/'story_tier'
M=D.parent/'story_math'
sys.path[:0]=[str(T),str(M),str(D.parent)]
from roles import Roles
from head import OPS
from split import capture,normalize,pack,h

MODES=('two','one','best')
def score_file(path):
    return np.fromfile(path,dtype='<f4').reshape(11,128,23)
def decode(v):
    z=v[:,:,:5]
    assert np.isfinite(v).all() and (abs(z)>=.90).all() and ((z>0).sum(-1)==1).all()
    return z.argmax(axis=-1)
def previous(s):
    assert h(s.read_bytes())==json.loads((T/'READ_10.json').read_bytes())['scores']
    return decode(score_file(s))
def run(commands,s):
    b=pack(dict(commands=commands,digest=h(s.read_bytes())))
    r=json.loads(subprocess.check_output(['node',str(T/'consume.mjs'),str(s)],input=b))
    assert len(r['answers'])==len(commands)
    return r
def prompt(raw,s):
    old=previous(s)
    inputs=capture(raw)
    roles=Roles()
    addresses=[];commands=[]
    for body,q in inputs:
        x=roles.choose(body,q,False,True)
        if not x.pair:continue
        ids=len(addresses)
        addresses.append((body,q,x.row,x.col))
        commands.extend([[]]+[[op,*x.pair] for op in OPS[1:]])
    replies=run(commands,s)
    # Only now is the numerical feedback produced.
    labels={}
    for row in json.loads(raw.read_bytes()):
        k=(row['Body'],row['Question'])
        y=Decimal(str(row['Answer']))
        assert labels.setdefault(k,y)==y
    groups=defaultdict(list)
    for k,(body,q,i,j) in enumerate(addresses):
        a=replies['answers'][5*k:5*k+5]
        score=tuple(0 if y is None else 1 if Decimal(y)==labels[body,q] else -4 for y in a)
        groups[i,j].append((normalize(body),score))
    return old,groups,dict(total=len(inputs),bound=len(addresses),distinct=len(groups),
       native=roles.calls,commands=h(pack(commands)),feedback_order=h(pack(replies['answers'])),
       digit_calls=replies['counts'])
def improve(old,groups,mode):
    assert mode in MODES
    new=old.copy()
    changes=[];why=Counter()
    for (i,j),rows in sorted(groups.items()):
        a=int(old[i,j])
        grades=np.array([y for _,y in rows])
        totals=grades.sum(axis=0)
        b=int(totals.argmax())
        if totals[b]<=totals[a]:why['no_gain']+=1;continue
        if (totals==totals[b]).sum()!=1:why['tie']+=1;continue
        better=len({x for x,y in rows if y[b]>y[a]})
        lost=int(((grades[:,a]==1)&(grades[:,b]!=1)).sum())
        regression=int(((grades[:,a]!=-4)&(grades[:,b]==-4)).sum())
        if mode!='best' and (lost or regression):why['risk']+=1;continue
        if mode=='two' and better<2:why['insufficient']+=1;continue
        changes.append(dict(i=i,j=j,was=OPS[a],target=OPS[b],rows=len(rows),improved_templates=better,
             lost=lost,new_errors=regression,delta=int(totals[b]-totals[a])))
        new[i,j]=b
    assert sum(why.values())+len(changes)==len(groups)
    return new,dict(changes=changes,reasons=why)
def stats(groups,map_,n):
    results=Counter(y[int(map_[k])] for k,v in groups.items() for _,y in v)
    return dict(right=results[1],wrong=results[-4],silent=n-results[1]-results[-4],
                utility=results[1]-4*results[-4])
def learn(raw,s):
    old,groups,r=prompt(raw,s)
    versions={'parent':old}
    report={}
    for k in MODES:
        versions[k],report[k]=improve(old,groups,k)
    return versions,dict(origin=r,versions=report,scores={k:stats(groups,x,r['total']) for k,x in versions.items()})
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    _,res=learn(*map(Path,sys.argv[1:]))
    print(json.dumps(res,indent=1,sort_keys=True))
