"""Fractional search for integer-verifiable set-cover bounds.
Numerical iteration alone never certifies feasibility or optimality.
"""
from film_guard_exact import *
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[key]='1'
import numpy as np

def incidence(rows):
    names=sorted(rows);terms=sorted({j for i in names for j in rows[i]})
    rev={j:q for q,j in enumerate(terms)}
    deg=np.array([len(rows[i]) for i in names],dtype=np.int32)
    row=np.cumsum(deg,dtype=np.int32)-deg
    fwd=np.fromiter((rev[j] for i in names for j in rows[i]),dtype=np.int32,count=int(deg.sum()))
    coldeg=np.bincount(fwd).astype(np.int32)
    col=np.cumsum(coldeg,dtype=np.int32)-coldeg
    inv=np.repeat(np.arange(len(names),dtype=np.int32),deg)[np.argsort(fwd,kind='stable')]
    return names,terms,deg,row,fwd,coldeg,col,inv

def frac(rows,iter_limit,watch=None):
    names,terms,deg,row,fwd,coldeg,col,inv=incidence(rows)
    fwd=fwd.astype(np.intp);inv=inv.astype(np.intp)
    def measure(x,y):
        v=np.rint(y*1000000).astype(np.int64)
        cost=int(v.sum())-int(np.maximum(np.add.reduceat(v[fwd],row)-1000000,0).sum())
        return cost,v
    y=np.add.reduceat(np.zeros(len(inv)),col)
    y[:]=1/np.maximum.reduceat(deg[inv],col)
    tau=(.97/deg).astype(np.float32);sigma=(.97/coldeg).astype(np.float32)
    x=1/np.maximum.reduceat(coldeg[fwd],row)
    y=y.astype(np.float32);x=x.astype(np.float32)
    record=0;best=None;avg=0.;samples=0;dual_sum=np.zeros(len(y))
    for step in range(1,iter_limit+1):
        z=np.clip(x+tau*(np.add.reduceat(y[fwd],row)-1.),0.,1.)
        pred=2*z-x
        y=np.maximum(y+sigma*(1.-np.add.reduceat(pred[inv],col)),0.)
        x=z
        if step>iter_limit//2:
            avg=avg+x;samples+=1;dual_sum+=y
        if step in (1,5,10,20,40,80,160,320,640,1280,2560,5120) or step%100==0 or step==iter_limit:
            value,v=measure(x,y)
            if value>record:record=value;best=v
            if watch:watch(step,value/1e6,round(x.sum()),int((x>.99).sum()),int((x>.01).sum()))
    value,v=measure(x,dual_sum/samples)
    return dict(zip(names,(avg/samples).tolist())),dict(zip(terms,best.tolist())),record,dict(zip(terms,v.tolist())),value

def dual_check(rows,prices,scale=1000000):
    check(all(type(v)==int and v>=0 for v in prices.values()),'nonnegative integer prices')
    check(set(prices)==set(transpose(rows)),'price scope')
    total=sum(prices.values())
    for group in rows.values():total-=max(sum(prices[e] for e in group)-scale,0)
    return (total+scale-1)//scale,total

def round_cover(rows,cols,scores,units,alpha=1.):
    w={i:(scores[i]+.05)**alpha for i in rows}
    sizes={i:sum(units[e] for e in row) for i,row in rows.items()};todo=set(cols);chosen=[]
    q=[(-sizes[i]*w[i],i) for i in rows];heapq.heapify(q)
    while todo:
        score,i=heapq.heappop(q)
        if score!=-sizes[i]*w[i]:
            if sizes[i]:heapq.heappush(q,(-sizes[i]*w[i],i))
            continue
        chosen.append(i)
        for j in rows[i]:
            if j in todo:
                todo.remove(j)
                for t in cols[j]:sizes[t]-=units[j]
    count=Counter(e for i in chosen for e in rows[i])
    keep=set(chosen)
    for i in reversed(chosen):
        if all(count[e]>1 for e in rows[i]):
            keep.remove(i)
            for e in rows[i]:count[e]-=1
    return keep

def residual(probes,items,words):
    from film_guard_direct import cover
    full={i:r for i,r in probes.items() if words[i%len(words)] not in ('T','t')}
    tags=defaultdict(list)
    for x,r,y in items:
        if r=='T' and x!=y:tags[x].append(y)
    a,b=cover(tags)
    fixed={x*len(words)+words.index('T') for x in a}|{y*len(words)+words.index('t') for y in b}
    cols=transpose(full)
    forced={s[0] for s in cols.values() if len(s)==1}
    keep=cols.keys()-set(e for i in forced for e in full[i])
    reduced=project(full,keep)
    return reduced,fixed|forced,len(fixed)

def simplify(rows,fixed,rounds=1):
    for _ in range(rounds):
        cols=transpose(rows)
        gone=lighter(rows,cols,True)
        rows={i:r for i,r in rows.items() if i not in gone}
        del cols
        cols=transpose(rows)
        extra=lighter(cols,rows,False)
        mandatory={v[0] for j,v in cols.items() if j not in extra and len(v)==1}
        covered={j for i in mandatory for j in rows[i]}
        keep=cols.keys()-extra-covered;del cols
        fixed.update(mandatory)
        rows=project(rows,keep)
    return rows

def local(rows,cols,panel,limit=12):
    chosen=set(panel)
    count=Counter(e for i in panel for e in rows[i])
    for _ in range(limit):
        before=len(chosen)
        options=defaultdict(list)
        private={}
        for i in sorted(chosen):
            needs=[e for e in rows[i] if count[e]==1]
            if not needs:
                chosen.remove(i)
                for e in rows[i]:count[e]-=1
                continue
            rare=min(needs,key=lambda e:len(cols[e]))
            private[i]=set(needs)
            for j in cols[rare]:
                if j!=i:options[j].append(i)
        for j in sorted(options,key=lambda j:(-len(options[j]),j)):
            if len(options[j])<2 or j in chosen:continue
            possible=[]
            terms=frozenset(rows[j])
            for i in options[j]:
                if i not in chosen or not private[i]<=terms:continue
                if all(e in terms or count[e]>1 for e in rows[i]):
                    possible.append(i)
                    for e in rows[i]:count[e]-=1
            if len(possible)>1:
                chosen.add(j);chosen.difference_update(possible)
                for e in terms:count[e]+=1
            elif possible:
                for e in rows[possible[0]]:count[e]+=1
        if len(chosen)==before:break
    check(all(v>=1 for v in count.values()),'exchange lost witness')
    return chosen
def triples(rows,cols,panel,rounds=4):
    """Find 3-to-2 exchanges aided by precomputed singly-covered rows."""
    chosen=set(panel)
    for _ in range(rounds):
        before=len(chosen)
        mult=Counter(j for i in chosen for j in rows[i])
        unique={i:[e for e in rows[i] if mult[e]==1] for i in sorted(chosen)}
        # Leaf choices: an unselected row able to replace all private
        # incidences of a selected row on its own.
        leaves=defaultdict(list)
        for i,need in unique.items():
            if not need:continue
            e=min(need,key=lambda x:len(cols[x]))
            for j in cols[e]:
                if j!=i and all(v in rows[j] for v in need):leaves[j].append(i)
        def exchange(c):
            needs=unique[c]
            if len(needs)<2:return False
            pivot=min(needs,key=lambda x:len(cols[x]))
            for i in cols[pivot]:
                if i not in leaves or i in chosen:continue
                missing=[e for e in needs if e not in rows[i]]
                if not missing:continue
                q=min(missing,key=lambda x:len(cols[x]))
                take=[j for j in leaves[i] if j!=c and j in chosen]
                if not take:continue
                for j in cols[q]:
                    if j not in leaves or j in chosen or not all(e in rows[j] for e in missing):continue
                    for x in take:
                        for y in leaves[j]:
                            if x==y or y==c or y not in chosen:continue
                            diff=Counter(rows[x]);diff.update(rows[y]);diff.update(rows[c])
                            if any(mult[e]<=n and e not in rows[i] and e not in rows[j] for e,n in diff.items()):
                                continue
                            chosen.difference_update((c,x,y));chosen.update((i,j))
                            mult.subtract(diff);mult.update(rows[i]);mult.update(rows[j])
                            return True
            return False
        for c in unique:
            if c in chosen:exchange(c)
        if len(chosen)==before:break
        chosen=local(rows,cols,chosen)
    return chosen

def neighborhoods(rows,cols,panel,scores,passes=2):
    """Local exact replacements on small neighborhoods; upper witnesses only."""
    chosen=set(panel)
    owners=defaultdict(set)
    for i in chosen:
        for e in rows[i]:owners[e].add(i)
    def private(i):return [e for e in rows[i] if len(owners[e])==1]
    def replace(group):
        need={e for i in group for e in rows[i] if owners[e]<=group}
        if len(need)>24:return False
        items=sorted(need,key=lambda e:(len(cols[e]),e))
        choices=defaultdict(int)
        for k,e in enumerate(items):
            flag=1<<k
            for i in cols[e]:choices[i]|=flag
        names={mask:i for i,mask in choices.items()}
        groups=[[] for _ in items];retained=[]
        for m in sorted(names,key=lambda m:-m.bit_count()):
            if any(m&v==m for v in retained):continue
            retained.append(m)
            for k in range(len(items)):
                if m>>k&1:groups[k].append(m)
        nodes=0
        def search(left,budget):
            nonlocal nodes
            if not left:return []
            if not budget or nodes>=96:return None
            nodes+=1
            e=min((k for k in range(len(items)) if left>>k&1),key=lambda k:len(groups[k]))
            options=sorted(groups[e],key=lambda m:-(m&left).bit_count())
            for m in options:
                a=search(left&~m,budget-1)
                if a is not None:return [names[m]]+a
            return None
        alt=search((1<<len(items))-1,len(group)-1)
        if alt is None:return False
        for i in group:
            chosen.remove(i)
            for e in rows[i]:owners[e].remove(i)
        for i in alt:
            chosen.add(i)
            for e in rows[i]:owners[e].add(i)
        check(all(owners[e] for e in need),'cluster replacement')
        return True
    for round_id in range(passes):
        for i in sorted(chosen,key=lambda j:(scores[j],j)):
            if i not in chosen:continue
            private_i=private(i)
            if not private_i:replace({i});continue
            if len(private_i)>7:continue
            shared=Counter()
            for e in private_i:
                alternatives=sorted((j for j in cols[e] if j!=i),key=lambda j:(-scores[j],j))[:6]
                for j in alternatives:
                    for k in rows[j]:
                        if k!=e and len(owners[k])==1:
                            v=next(iter(owners[k]))
                            if v!=i:shared[v]+=1
            if len(shared)<2:continue
            neighbors=sorted(shared,key=lambda j:(-(shared[j]/(1+len(private(j)))),j))
            group={i,*neighbors[:6]}
            if round_id and len(group)<8:
                for j in neighbors[:2]:
                    for e in private(j)[:2]:
                        extra=sorted((q for q in cols[e] if q!=j),key=lambda q:(-scores[q],q))[:3]
                        for x in extra:
                            for k in rows[x]:
                                if len(owners[k])==1:group.add(next(iter(owners[k])))
                                if len(group)>=8:break
                            if len(group)>=8:break
                        if len(group)>=8:break
                    if len(group)>=8:break
            replace(group)
    check(all(owners[e] for e in cols),'all private terms')
    return chosen
