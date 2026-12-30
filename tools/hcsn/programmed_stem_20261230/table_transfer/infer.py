"""Frozen table proposal comparison. Parsing and scoring are outside this file."""
from collections import Counter
from fractions import Fraction
from pathlib import Path
import sys,json,tempfile
from hashlib import sha256

HERE=Path(__file__).resolve().parent
ENGINE=HERE.parent
LOCK=(HERE/'FROZEN.json').read_bytes()
for filename,pin in json.loads(LOCK).items():
    if sha256((HERE/filename).read_bytes()).hexdigest()!=pin:
        raise ValueError('frozen artifact changed')
sys.path.insert(0,str(ENGINE/'table_impact'))
from impact import Joint,Visible,need,ARMS as JOINT
from compare import Displaced
from finite import Values,cast,Ineligible,synthetic
from answer import exact_set,canon_set,loose,selftest
tempfile.tempdir=str(HERE)

ARMS=('one','row_count','top_left','prior_no_conditions','all_text','typed','no_conditions',
      'static','no_theta','rotated',*JOINT)


def infer_types(rows):
    def kind(col):
        try:
            for x in col:
                cast(x,'real')
        except Ineligible:
            return 'text'
        return 'real'
    return [kind(c) for c in zip(*rows,strict=True)]


def compute(m,q,h,t,index):
    # The all-text condition proposal never receives derived column types.
    schema=m.reader.propose(q,h,['text']*len(h))
    typed=m.reader.propose(q,h,t)
    prior,on,step,ops=m.operators(q,h,t)
    v=dict(zip(JOINT,m.join(q,h,t,prior,ops,index),strict=True))
    a,j,c=v['parent']
    need(a==typed[0])
    return dict(v,all_text=schema,typed=typed,no_conditions=(a,j,()),
                prior_no_conditions=(a,prior,()),
                static=m.reader.propose(q,h,t,index,'static'),
                no_theta=m.reader.propose(q,h,t,index,'no_theta'),
                rotated=m.reader.extract(q,h,t,a,prior,Displaced(index),'hia48')),on,step


def digest(x):
    return sha256(json.dumps(x,default=str,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def forward(prompts,tables):
    joint=Joint()
    active=Counter()
    prepared={}
    structural={a:[] for a in ARMS}
    replies={a:[] for a in ARMS}
    exclusions={a:Counter() for a in ARMS}
    def send(arm,proposal,items,why=None):
        if why is None and (not items or any(v=='' for v in items)):
            why='blank_answer'
        if why:
            exclusions[arm][why]+=1
        structural[arm].append(proposal)
        replies[arm].append(None if why else items)
    for q,k in prompts:
        send('one',None,[Fraction(1)])
        issue,h,rows=tables[k]
        if issue:
            for a in ARMS[1:]:send(a,None,None,issue)
            continue
        send('row_count',None,[Fraction(len(rows))])
        send('top_left',None,[rows[0][0]])
        if k not in prepared:
            t=infer_types(rows)
            prepared[k]=t,Visible(h,t,rows),Values(t,rows)
        t,index,values=prepared[k]
        proposals,flag,n=compute(joint,q,h,t,index)
        if flag:active[n]+=1
        for a,z in proposals.items():
            if z[0]<0 or z[1]<0:
                send(a,z,None,'proposal')
                continue
            val,reason=values.attempt(z)
            if reason:
                send(a,z,None,reason)
            else:
                send(a,z,[val[1]] if val[0]=='scalar' else list(val[2]))
    need(all(len(x)==len(prompts) for x in replies.values()))
    notes=dict(proposals={k:digest(x) for k,x in structural.items() if k not in ARMS[:3]},
               answers={k:digest(x) for k,x in replies.items()},active=sum(active.values()),
               boosts=active,matrix=joint.matrix,base_calls=joint.reader.base.calls,
               alignment_calls=joint.reader.calls,
               shape={k:sum(e[0]==k for e in tables.values()) for k in ('missing','empty','shape','oversize')})
    print('predictions',digest(notes),file=sys.stderr,flush=True)
    return replies,exclusions,notes


def score(replies,excluded,truth):
    exact={}
    relaxed={}
    groups=Counter()
    all_canonical=all(c is not None for _,c in truth)
    targets=[]
    for values,canonical in truth:
        target=exact_set(values)
        if not target or '' in target:kind='missing'
        elif len(target)>1:kind='multiple'
        elif isinstance(next(iter(target)),Fraction):kind='numeric'
        else:kind='other'
        groups[kind]+=1
        targets.append((kind,target,canon_set(*canonical) if all_canonical else None))
    results={}
    for k,items in replies.items():
        hits=Counter()
        mask=[]
        soft=[]
        for out,(cat,target,canon) in zip(items,targets,strict=True):
            ok=bool(out) and cat!='missing' and exact_set(out)==target
            mask.append(ok)
            if ok:hits[cat]+=1
            if all_canonical:soft.append(bool(out) and cat!='missing' and loose(canon,canon_set(out)))
        exact[k]=mask
        if all_canonical:relaxed[k]=soft
        results[k]=dict(generated=sum(v is not None for v in items),strict=sum(mask),by_group=hits,
                        approximate=sum(soft) if all_canonical else None,excluded=excluded[k])
        need(results[k]['generated']+sum(excluded[k].values())==len(targets))
    edges={}
    def change(a,b,bank):
        gain=sum(v and not u for u,v in zip(bank[a],bank[b],strict=True))
        loss=sum(u and not v for u,v in zip(bank[a],bank[b],strict=True))
        return [gain,loss]
    for a,b in [('parent',a) for a in ARMS if a!='parent']+[('edit','force')]:
        diff=change(a,b,exact)
        edges[a+'_to_'+b]=dict(strict=diff,approximate=change(a,b,relaxed) if all_canonical else None,
                             strict_progress=diff[0]>0 and diff[1]==0)
    return dict(arms=results,groups=groups,changes=edges,canonical_available=all_canonical)
