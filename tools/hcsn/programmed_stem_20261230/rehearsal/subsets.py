"""Exact post-hoc product of the 18 and 11 existing edit bits. No new weights."""
from pathlib import Path
from collections import defaultdict
from itertools import product
import sys,json
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from rehearsal import edit as E
from knowledge_distill.compress import D,compress,MODES,quant,need,sha
from sensor_tiers.scan import data_panels
from orbit_field import select_child as S


def switches(k):
    # Bit s represents edit subset s. For edit j the pattern is zeros then ones.
    width=1<<k
    allbits=(1<<width)-1
    select=[(allbits//((1<<(1<<j))+1))<<(1<<j) for j in range(k)]
    need(all(z.bit_count()==width//2 for z in select))
    return allbits,select


def states(s,x,y,allbits,select):
    old=int(s.max())
    winner=int(s.argmax())
    possible={winner:allbits} if np.sum(s==old)==1 else {}
    groups=defaultdict(lambda:defaultdict(int))
    for j in np.flatnonzero(x>=old):
        groups[int(x[j])][int(y[j])]|=select[int(j)]
    for val,blocks in sorted(groups.items()):
        if val==old:
            for d,bits in blocks.items():
                if d!=winner and winner in possible:
                    possible[winner]&=~bits
            continue
        anybit=0
        for bits in blocks.values():
            anybit|=bits
        possible={d:g&~anybit for d,g in possible.items() if g&~anybit}
        for d,bits in blocks.items():
            for e,other in blocks.items():
                if d!=e:
                    bits&=~other
            if bits:
                possible[d]=possible.get(d,0)|bits
    return possible


def condition(items,n,allbits,at_least):
    # Count bits at every aligned subset position, low planes first.
    counter=[]
    for mask in items:
        if not mask:
            continue
        if mask==allbits:
            n-=1
            continue
        j=0
        while mask:
            if j==len(counter):
                counter.append(mask)
                break
            carry=counter[j]&mask
            counter[j]^=mask
            mask=carry
            j+=1
    if not at_least:
        n+=1
    if n<=0:
        ge=allbits
    elif n>=1<<len(counter):
        ge=0
    else:
        ge=allbits
        for j,bits in enumerate(counter):
            ge=ge&bits if (n>>j)&1 else ge|bits
    return ge if at_least else allbits^ge


def extract(bits):
    seen=[]
    while bits:
        x=bits&-bits
        seen.append(x.bit_length()-1)
        bits^=x
    return seen


def build(data,weights):
    panels,_=data_panels(data)
    inputs=[r for rows,_ in panels for r in rows]
    truth=np.array([r[0] for _,meta in panels for r in meta])
    drives=(D.pen(np.stack([r.pen for r in inputs])/50.-1),
            D.optical(np.stack([r.optical for r in inputs])),
            D.voice([r.voice for r in inputs]))
    full,ids,_,_=compress(weights)
    chosen=json.loads((HERE/'CHILDREN.json').read_bytes())['result']['guarded']
    masks={}
    data0={}
    for name,u in zip(MODES,drives,strict=True):
        q=quant(D.field(u,'full'))
        base=E.scores(q,*E.table(full[name],ids[name],[]))
        rows=chosen[name]['add']
        w,y=full[name]
        scores=q@w[rows].T
        bits,edits=switches(len(rows))
        tables=[states(s,x,y[rows],bits,edits) for s,x in zip(base,scores,strict=True)]
        masks[name]=(bits,tables)
        data0[name]=(base,scores,y[rows])
    return [z for _,z in panels],truth,masks,data0

def prefilter(panels,truth,masks):
    candidates={}
    partial={}
    for key,(bits,values) in masks.items():
        ok=bits
        partial[key]=[]
        start=0
        for meta in panels:
            items=[values[j].get(int(truth[j]),0) for j in range(start,start+len(meta))]
            parent=sum(z&1 for z in items)
            ok&=condition(items,parent,bits,True)
            partial[key].append(ok.bit_count())
            start+=len(meta)
        candidates[key]=ok
    return partial,candidates


def compile_cases(panels,truth,masks):
    start=0
    out=[]
    for group,meta in enumerate(panels):
        for ctl in S.CONTROLS:
            perm=S.placement(meta,ctl)
            bucket={False:[],True:[]}
            for i in range(len(meta)):
                p,o,v=[start+perm[m][i] for m in MODES]
                chosen=next(iter(masks['voice'][1][v]),-1)
                if chosen<0:
                    continue
                pen=masks['pen'][1][p].get(chosen,0)
                opt=masks['optical'][1][o].get(chosen,0)
                if pen and opt:
                    good=bool(truth[p]==truth[o]==truth[v]==chosen)
                    bucket[good].append((pen,opt))
            for good,rows in bucket.items():
                if good and ctl!='aligned':
                    continue
                base=sum(p&o&1 for p,o in rows)
                out.append((group,ctl,good,base,rows))
        start+=len(meta)
    return out


def verify_basics():
    rng=np.random.default_rng(5309901)
    checked=0
    for k in range(7):
        full,switch=switches(k)
        for _ in range(80):
            base=rng.integers(-3,6,10)
            options=rng.integers(-3,9,k)
            targets=rng.integers(0,10,k)
            table=states(base,options,targets,full,switch)
            for idx in range(1<<k):
                row=base.copy()
                for j in range(k):
                    if idx>>j&1:
                        row[targets[j]]=max(row[targets[j]],options[j])
                found=[d for d,m in table.items() if m>>idx&1]
                need(found==([int(row.argmax())] if sum(row==row.max())==1 else []))
                checked+=1
            a=rng.integers(0,2,(29,1<<k))
            b=[sum(int(z)<<j for j,z in enumerate(row)) for row in a]
            for sign in (False,True):
                n=int(rng.integers(-1,31))
                got=condition(b,n,full,sign)
                value=(a.sum(0)>=n if sign else a.sum(0)<=n)
                need(got==sum(int(z)<<j for j,z in enumerate(value)))
    return checked

def direct(data0,p,o,panels):
    leaders={}
    for m,mask in zip(MODES,(p,o,0),strict=True):
        base,deltas,targets=data0[m]
        b=base.copy()
        for j in range(len(targets)):
            if (mask>>j)&1:
                b[:,targets[j]]=np.maximum(b[:,targets[j]],deltas[:,j])
        leaders[m]=E.leaders(b)
    from rehearsal.prefix_grid import grade
    idx=0
    report=[]
    for meta in panels:
        d=[leaders[k][None,idx:idx+len(meta)] for k in MODES]
        a,h,s,_=grade(d,meta)
        report.append([int(a[0,0]),h[0,0].tolist(),s[0,0].tolist()])
        idx+=len(meta)
    return report


def run(data,weights):
    checked=verify_basics()
    panels,truth,masks,data0=build(data,weights)
    partial,filtered=prefilter(panels,truth,masks)
    trials=compile_cases(panels,truth,masks)
    need(len(trials)==28 and filtered['voice']==1)
    # Order is immaterial for conjunction. Check the most restrictive empirical
    # panel first and defer positive counts until after harm filters.
    trials.sort(key=lambda x:(x[0]!=2,x[2],x[3]))
    pb=masks['pen'][0]
    cache=[{} for _ in trials]
    progress=[0]*len(trials)
    winners=[]
    count=0
    digest=__import__('hashlib').sha256()
    for o in extract(filtered['optical']):
        ok=filtered['pen']
        for j,(_,_,good,base,rows) in enumerate(trials):
            if not ok:
                break
            pick=bytes((v>>o)&1 for _,v in rows)
            if pick not in cache[j]:
                use=[a for (a,_),flag in zip(rows,pick,strict=True) if flag]
                if len(cache[j])>=64:
                    cache[j].clear()
                cache[j][pick]=condition(use,base+int(good),pb,good)
            ok&=cache[j][pick]
            progress[j]+=ok.bit_count()
        count+=ok.bit_count()
        digest.update(o.to_bytes(2,'little')+ok.to_bytes(32768,'little'))
        if ok:
            winners.append([o,ok.bit_count(),(ok&-ok).bit_length()-1])
    tested=0
    for o,_,p in winners[:16]:
        child=direct(data0,p,o,panels)
        parent=direct(data0,0,0,panels)
        for (a,h,s),(a0,h0,s0) in zip(child,parent,strict=True):
            need(a>a0 and np.all(np.array(h)<=h0) and np.all(np.array(s)>=s0))
        tested+=1
    prefixes=json.loads((HERE/'PREFIX.json').read_bytes())
    for p,o in product(range(19),range(12)):
        for j,(a,h,s) in enumerate(direct(data0,(1<<p)-1,(1<<o)-1,panels)):
            need(a==prefixes['aligned'][j][p][o] and sum(h)==prefixes['total_harms'][j][p][o])
    return dict(product=2**29,eligible_per_sensor=partial,
        after_sensor_requirements=filtered['pen'].bit_count()*filtered['optical'].bit_count(),
        tests=[dict(group=int(g),control=c,correct_instead_of_harm=target,
                   parent=base,remaining=progress[j]) for j,(g,c,target,base,_) in enumerate(trials)],
        passed=count,winning_optical_masks=len(winners),direct_sample_check=tested,
        surviving_bitmap_sha256=digest.hexdigest(),prefixes_rechecked=228,
        small_truth_tables=checked,external_actions=0,authority='DENY_ALL')


if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
