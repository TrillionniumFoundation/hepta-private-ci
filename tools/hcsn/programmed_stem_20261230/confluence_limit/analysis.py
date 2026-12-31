"""Replay the fixed program and compare it with a label-aware mathematical ceiling."""
from pathlib import Path
from collections import Counter
from decimal import Decimal
import sys,json,ast
sys.path.insert(0,str(Path(__file__).resolve().parent))
from model import (D,E,C,BASE,EXTRA,SLOT,d,pf,Readout,DecimalRead,h,OPS,need,bit,run,load)
import numpy as np
from oracle import Item,solve
from itertools import product

SIM_HASH='76ecf723389e2fc84d65ee0047f3530eabe41c31e2acd6d6b218bc1916195d93'

def witness():
    source=(E/'confluence_transfer/simulate.py').read_bytes()
    need(h(source)==SIM_HASH)
    node=next(x for x in ast.parse(source).body if isinstance(x,ast.Assign)
              and x.targets[0].id=='EXAMPLES')
    text,t=ast.literal_eval(node.value)[4]
    need(t=='18')
    return text,Decimal(t)

def tensor(plans,cell):
    cache={}
    rows=[]
    for p in plans:
        slots=d.token(p)
        values={}
        for combo in product(range(5),repeat=len(slots)):
            m=dict(zip(slots,combo,strict=True))
            values[combo]=pf.execute(cell,cache,p,m,'main')[0]
        rows.append((slots,values))
    return rows,len(cache)

def profile(source,path,texts,p,q,r):
    parser=pf.old.Roles()
    plans=[pf.f.shared(t,parser) for t in texts]
    cache,count=tensor(plans,DecimalRead(q))
    prev=run(p,texts,'old')
    base=run(q,texts,'old')
    repaired=run(r,texts)
    direct=run(q,texts,'algebra')
    constant=run(q,texts,'constant')
    blunt=run(r,texts,'always')
    need(d.pack(repaired)==d.pack(direct) and d.pack(blunt)==d.pack(constant))
    if source!='collision':
        frozen=json.loads((C/'PANELS.json').read_bytes())['effects'][source]
        need([h(d.pack(z)) for z in (prev,base)]==frozen['streams'])
        targets=d.reveal(source,path)
    else:
        targets=[witness()[1]]
    state=d.ag.state if source=='CO' else d.grade_new.state
    def value(y,t):
        return {'X':-4,'Y':1,'-':0}[state(y,t)]
    def score(stream):
        return np.array([value(z[0],t) for z,t in zip(stream,targets,strict=True)],dtype='i1')
    a,b,c,e=map(score,(prev,base,repaired,constant))
    evidence=[]
    records=[]
    for i,(slots,out) in enumerate(cache):
        observations={k:value(y,targets[i]) for k,y in out.items()}
        need(observations[tuple(int(q.decisions[z]) for z in slots)]==b[i])
        need(observations[tuple(int(p.decisions[z]) for z in slots)]==a[i])
        if SLOT in slots:
            need(slots==(SLOT,) and len(plans[i].events)==1)
            hist=[observations[(k,)] for k in range(5)]
            evidence.append(dict(source=source,flag=bit(texts[i]),arity=1,score_by_op=hist))
        else:
            need(base[i]==repaired[i]==constant[i])
        records.append(Item(slots,observations,int(b[i]),int(a[i]),source,len(plans[i].events)))
    summary=dict(source=source,n=len(texts),addresses=d.token(plans[0]) if source=='collision' else None,
                 readouts=dict(parent=d.score(a),joint=d.score(b),all_diff=d.score(e),split=d.score(c)),
                 streams={name:h(d.pack(stream)) for name,stream in
                          [('parent',prev),('joint',base),('all_diff',constant),('split',repaired)]},
                 transitions=dict(parent_split=d.flows(a,c),joint_split=d.flows(b,c),joint_all_diff=d.flows(b,e)),
                 action_changes=sum(u[2]!=v[2] for u,v in zip(base,repaired,strict=True)),
                 lost_old=int(((b==1)&(c!=1)).sum()),new_wrong=int(((b!=-4)&(c==-4)).sum()),
                 distinct_arithmetic=count,flagged=sum(map(bit,texts)),hits=evidence,
                 prior_correct_subset=bool((a<=b).all()),direct_exact=True)
    return records,summary

def credit(old,example):
    hits=[z for z in old if SLOT in z.slots]
    need(len(hits)==len(example)==1)
    target=example[0]
    paired=hits[0]
    need(paired.old==1 and target.old==-4)
    feasible=lambda v:{k for (k,),x in v.values.items() if x==1}
    need(feasible(paired)=={1} and feasible(target)=={2})
    lines=[]
    for k,action in enumerate(OPS):
        pair=np.array([v.values[(k,)] for v in (paired,target)])
        lines.append(dict(action=action,retains=bool(pair[0]==1),repairs=bool(pair[1]==1),
                          summary=d.score(pair)))
    return dict(cases=lines,min_bits=1,max_right_fixed=max(t['summary']['right'] for t in lines),
                max_utility_fixed=max(t['summary']['utility'] for t in lines),
                protected_old_right=sum(z.old==1 for z in old),
                best_if_repair_correct=sum(z.old==1 for z in old)-1,
                minimum_prior_loss_if_repaired=1,
                forced_old_utility_change=paired.values[(2,)]-paired.old)

def main(work):
    images=work/'confluence'
    p=Readout.open(images/'decoded.u8')
    q=Readout((images/'child.u8').read_bytes(),BASE)
    r=load(images)
    paths,_,views=d.inputs(work)
    groups={};panels={};all_items=[]
    for source,texts in views.items():
        data,audit=profile(source,paths[source],texts,p,q,r)
        groups[source]=solve(data)
        panels[source]=audit
        all_items+=data
    example,sample=profile('collision',None,[witness()[0]],p,q,r)
    pair=credit(all_items,example)
    all_bounds=solve(all_items,detail=True)
    by_group=all_bounds.pop('parts')
    old_by_source=sum(v['optimal']['best_right']['right'] for v in groups.values())
    net_by_source=sum(v['optimal']['best_net']['net'] for v in groups.values())
    cross=dict(right=old_by_source-all_bounds['optimal']['best_right']['right'],
               net=net_by_source-all_bounds['optimal']['best_net']['net'])
    need(min(cross.values())>=0)
    return dict(study='three reused sources and one synthetic event',
                parent=p.digest,child=q.digest,edited=r.digest,panels=panels,witness=sample,
                exact_pair=pair,old_bound=all_bounds,individual_sources=groups,
                source_known_oracle_gain=cross,plus_witness=solve(all_items+example),
                components=by_group)

if __name__=='__main__':
    if not __debug__:raise RuntimeError
    print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,separators=(',',':')))
