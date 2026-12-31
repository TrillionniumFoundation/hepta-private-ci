"""Independent ratio arithmetic and dual-TV validation. No source-specific information at inference time."""
from pathlib import Path
import json,sys,tempfile
from functools import lru_cache
from fractions import Fraction as F
from collections import Counter
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from domain import (prior,panels,inputs,NAMES,OPS,need,pf,h,pack,assign,run,score,sha)
from edit import Session
from risk import EPS,hist,lower,witness

def direct_decimal(op,x,y):
    a,b=F(x),F(y)
    if op=='add':w=a+b
    elif op=='mul':w=a*b
    elif op=='diff':w=abs(a-b)
    elif op=='div':
        if b==0:return None
        w=a/b
    else:raise ValueError('operator')
    for decimals in range(64):
        if w.denominator==1:
            digits=str(w.numerator).zfill(decimals+1)
            if len(digits)>64:return None
            return digits if not decimals else digits[:-decimals]+'.'+digits[-decimals:]
        w*=10
    return None

@lru_cache(maxsize=4000)
def dual(counts,radius):
    n=sum(c for _,c in counts)
    low=min(v for v,c in counts)
    opt=max(F(sum(min(v,s)*c for v,c in counts),n)-radius*(s-low) for s,_ in counts)
    need(opt==lower(counts,radius))
    return opt

def source_outline(p):
    # Enumerate program effects directly from candidate execution records ordered by address.
    groups={}
    for j,slots in enumerate(p.domains):
        for s in slots:groups.setdefault(s,[]).append(j)
    return {s:tuple(v) for s,v in groups.items()}

def alternative(p,ids,slot,op,which):
    rows=which.get(slot,())
    jumps=Counter({0:p.n-len(rows)})
    change_right=0
    change_wrong=0
    for i in rows:
        domain=p.domains[i]
        code=tuple(int(ids[a]) for a in domain)
        trial=list(code)
        trial[domain.index(slot)]=op
        a,b=p.cost[i][code],p.cost[i][tuple(trial)]
        jumps[b-a]+=1
        change_right+=int(b==1)-int(a==1)
        change_wrong+=int(b==-4)-int(a==-4)
    pattern=tuple(sorted((d,n) for d,n in jumps.items() if n))
    z=dual(pattern,EPS)
    return z,dual(pattern,F(0)),z>=0 and change_right>=0 and change_wrong<=0

def nominations(groups,images,main):
    p=images['final'][1].copy()
    index={s:source_outline(q) for s,q in groups.items()}
    reviewed=0
    for point in main['rounds']:
        held=point['check']
        two=[s for s in NAMES if s!=held]
        choices=[]
        for slot in set(index[two[0]])|set(index[two[1]]):
            for op in range(5):
                if int(p[slot])==op:continue
                reviewed+=1
                votes=[alternative(groups[s],p,slot,op,index[s]) for s in two]
                z=(votes[0][0]+votes[1][0])/2
                if all(x[2] for x in votes) and z>0:
                    choices.append((-z,-(votes[0][1]+votes[1][1])/2,slot,op))
        need(point['qualified']==len(choices))
        if not choices:
            need(point['decision']=='same')
            continue
        z,w,slot,op=sorted(choices)[0]
        need(str(-z)==point['rank'] and str(-w)==point['nominal'])
        need(list(slot)==point['edit']['slot'] and OPS[op]==point['edit']['next'])
        accept=alternative(groups[held],p,slot,op,index[held])[2]
        need(accept==(point['decision']=='commit'))
        if accept:p[slot]=op
    image=assign(p)
    need(sha(image.tobytes())==main['final'])
    return p,reviewed

def independent_support(p,a,b):
    # A paired vector has fixed numeric outputs. Consult only whether either branch could be correct.
    out=Counter()
    for slots,c in p.terms:
        x,y=[c[tuple(int(t[s]) for s in slots)] for t in (a,b)]
        if x==y:continue
        if x is None:out['new_response']+=1
        elif y is None:out['suppression']+=1
        elif abs(F(x)-F(y))>F(1,10**6):out['two_distinct']+=1
        else:out['two_close']+=1
    return out

def transfer(groups,images,ending):
    # Exact lower envelope at the nominal protected radius and a sharp hypothetical new-support attack.
    a=images['final'][1]
    source={}
    best=[]
    for s,p in groups.items():
        x,y=p.vector(a),p.vector(ending)
        counts=hist(y-x)
        need(counts[0][0]>=0)
        d=dual(counts,EPS)
        responses=independent_support(p,a,ending)
        need(responses['two_distinct']>0)
        critical=d/(5+d)
        tested={str(t):str((1-t)*d-5*t) for t in (F(1,1024),F(1,512))}
        best.append((d,s))
        source[s]=dict(fixed_answers=responses,lower=str(d),contamination_tie=str(critical),
                       lower_with_extra=tested,
                       old_support_assignment=witness(counts,EPS))
    d,s=min(best)
    need((1-F(1,1024))*d-F(5,1024)>0 and (1-F(1,512))*d-F(5,512)<0)
    # The fixed first -> final transition on CO improves nominally but can lose on the very same data support.
    co=groups['CO']
    delta=co.vector(a)-co.vector(images['first'][1])
    counts=hist(delta)
    need(dual(counts,EPS)<0<dual(counts,F(0)))
    nominal_flip=dict(pair='first_to_final',source='CO',radius=str(EPS),changes=dict(counts),
                     nominal=str(dual(counts,F(0))),adverse=witness(counts,EPS))
    return dict(minimum_source=s,minimum=str(d),cases=source,real_reweighting=nominal_flip)

def rebase(groups,images,main):
    x=Session(images['final'][0])
    live=main['ancestry']
    co=Counter(j for i,j,op in live)
    shared=[j for j,n in co.items() if n>1]
    need(shared)
    j=shared[0]
    edits=[e for e in live if e[1]==j]
    dst={}
    for i,col,op in live:
        if col==j and not dst:dst['column']=np.frombuffer(x.export(),'<f4').reshape(5,11,128)[:,:,col].copy()
        x.push(x.ticket(),(i,col),op)
    same=x.export()
    raw=np.frombuffer(same,'<f4').reshape(5,11,128).copy()
    raw[:,:,j]=dst['column']
    wrong,_=run(raw)
    wanted=x.ids.copy()
    addr=tuple(edits[0][:2])
    wanted[addr]=images['final'][1][addr]
    fixed=assign(wanted)
    actual,_=run(fixed)
    need(np.array_equal(actual,wanted) and not np.array_equal(wrong,wanted))
    rebuild=Session(images['final'][0])
    for i,col,op in live:
        if (i,col)!=addr:rebuild.push(rebuild.ticket(),(i,col),op)
    need(rebuild.export()==fixed.tobytes())
    return dict(shared_column=j,logical=edits,unintended=np.argwhere(wrong!=wanted).tolist(),
       affected_outside_target={s:int((p.vector(wrong)!=p.vector(wanted)).sum()) for s,p in groups.items()},
       rebased=sha(fixed.tobytes()),matches_replay=True,
       unique_f32=int((images['final'][0].view('u4')!=np.frombuffer(same,'<u4').reshape(5,11,128)).sum()))

def subsets(groups,images,main,cell):
    # Diagnostic after the chosen path. Check every semantic subset on the complete physical domain.
    edits=main['ancestry']
    k=len(edits)
    need(0<k<=9)
    initial=images['final'][1]
    words=[]
    values=[]
    mins=[]
    max_hits={s:max(sum((i,j) in set(plan) for i,j,_ in edits) for plan in p.domains)
              for s,p in groups.items()}
    for mask in range(1<<k):
        desired=initial.copy()
        for j,(r,t,op) in enumerate(edits):
            if mask>>j&1:desired[r,t]=op
        w=assign(desired)
        ids,meta=run(w)
        need(np.array_equal(ids,desired))
        mins.append(meta['min'])
        words.append(w)
        values.append({s:p.vector(ids) for s,p in groups.items()})
    transitions=Counter()
    parity=True
    for mask in range(1<<k):
        for s,p in groups.items():
            additive=values[0][s].copy()
            for j in range(k):
                if mask>>j&1:additive+=values[1<<j][s]-values[0][s]
            if not np.array_equal(values[mask][s],additive):parity=False
        for j in range(k):
            if mask>>j&1:continue
            dst=mask|(1<<j)
            need(all((values[dst][s]>=values[mask][s]).all() for s in NAMES))
            changed=words[mask].view('u4')!=words[dst].view('u4')
            need(np.flatnonzero(changed.any((0,1))).tolist()==[edits[j][1]])
            transitions[int(changed.sum())]+=1
    return dict(vertices=len(values),edges=sum(transitions.values()),min_margin=min(mins),
            changes=dict(transitions),max_joint_addresses=max_hits,additive=parity,
            pointwise_monotone=True)
def run_case(root):
    images=prior()
    from suite import stored
    data=stored()
    main=data['paths']['primary']
    with pf.DecimalCell(root/'deps') as cell:
        groups=panels(root,cell,images)
        tests=Counter()
        for s,x in groups.items():
            for (op,a,b),saved in x.cache.items():
                need(direct_decimal(op,a,b)==saved)
                tests[op]+=1
        p,n=nominations(groups,images,main)
        v=transfer(groups,images,p)
        rebased=rebase(groups,images,main)
        return dict(independent_numeric=tests,candidates=n,memoized_dual=dual.cache_info().currsize,
                    final_image=main['final'],new_support=v,rebase=rebased,
                    subsets=subsets(groups,images,main,cell))
if __name__=='__main__':
    need(__debug__ and len(sys.argv)==2)
    with tempfile.TemporaryDirectory(dir=D) as tmp:
        tempfile.tempdir=tmp
        print(json.dumps(run_case(Path(sys.argv[1])),sort_keys=True,indent=1))
