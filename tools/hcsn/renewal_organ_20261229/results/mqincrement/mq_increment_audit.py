"""Synthetic falsification and brute force. No data inputs."""
from pathlib import Path
import sys,json,random
sys.path.insert(0,str(Path(__file__).resolve().parent))
from itertools import product,combinations_with_replacement
from mq_increment_verify import *
from mq_increment_cp import CP
from mq_increment_online import Snapshot

def brute(base,rows,k):
    best=None
    for c in product(range(k),repeat=len(rows)):
        values={}
        for i,r in enumerate(rows):
            if any(values.setdefault((c[i],key),v)!=v for key,v in r.items()):break
        else:
            cost=sum(v!=base.get(key) for (_,key),v in values.items())
            if best is None or cost<best:best=cost
    return best

def small():
    base={(0,0):1};rng=random.Random(1967)
    def row(vec):return {(j,0):v for j,v in enumerate(vec) if v!=-1}
    variants=[row(v) for v in product((-1,1,None),repeat=2)]
    suites=list(combinations_with_replacement(variants,4))
    suites.extend([[row(rng.choices((-1,1,None),k=4)) for _ in range(5)] for _ in range(160)])
    checks=Counter()
    for rows in suites:
        for k in (2,3):
            best=brute(base,rows,k)
            live,removed,offset=kernel(base,rows,k)
            audit_reduction(base,rows,k,live,removed,offset)
            sub=[rows[i] for i in live]
            reduced=brute(base,sub,k)
            b.check((None if reduced is None else reduced+offset)==best,'reduction')
            checks['instances']+=1
            if best is None:checks['infeasible']+=1;continue
            checks['feasible']+=1
            F=Floors(base,sub);floor=sum(map(F.weight,F.slots))
            gap=reduced-floor
            b.check(gap>=0,'lower bound')
            z=CP(F,k,gap).solve(500)
            b.check(z is not None,'optimum missed')
            restore=expand(rows,live,removed,z,k)
            b.check(sum(map(len,p.shadows(base,rows,restore).values()))==best,'expansion')
            if gap:
                q=CP(F,k,gap-1)
                b.check(q.solve(500) is None and not q.timeout,'false optimum')
                checks['strict_gap']+=1
    return dict(checks)

def must_reject(fn):
    try:fn()
    except (KeyError,ValueError,TypeError):return
    raise ValueError('accepted false witness')

def online():
    # Adversarial crown graph. Every pair A_i,B_i gets a new color online.
    n=8;common={('common',j):1 for j in range(16)}
    entries=[]
    for i in range(n):
        entries.append((2*i,{**common,**{(i,t):0 for t in range(n) if t!=i}},()))
        entries.append((2*i+1,{**common,**{(t,i):1 for t in range(n) if t!=i}},()))
    start=Snapshot.initial({})
    online,spent=start.append(entries)
    packed,less=start.append_colored(entries,[0,1]*n)
    b.check(len(online.branches)==n and len(packed.branches)==2 and spent>less,'order penalty')
    must_reject(lambda:start.append_colored(entries,[0]*len(entries)))
    # Distinct values force as many new branches as arrivals.
    fresh,count=start.append([(i,{('s','a'):i},{'s'}) for i in range(n)])
    b.check(len(fresh.branches)==count==n,'width upper tight')
    missing={('s',q):1 for q in range(5)}
    after,dirty=fresh.rebase(missing)
    b.check(dirty==n*len(missing) and after.cost==n+dirty,'tombstone cap tight')
    for i in range(n):
        b.check(all(after.lookup(i,key) is None for key in missing),'novel refusal lost')
    b.check(after.rollback() is fresh and fresh.rollback() is start,'withdrawal')
    again,touched=after.rebase({('s',0):5})
    b.check(touched==0 and again.lookup(0,('s',0)) is None,'tombstone replacement')
    back,touched=again.rebase({k:None for k in missing})
    b.check(touched==dirty and back.cost==fresh.cost,'remove extra tombstones')
    # A new departure from a protected default cannot enter the old branch.
    other,delta=back.append([('different',{('s',0):1},())])
    b.check(len(other.branches)==n+1 and delta==1,'protected missing key')
    must_reject(lambda:fresh.append([(1,{},())]))
    must_reject(lambda:fresh.append_colored([('new',{('s',0):1},())],list(range(n))+[0]))
    must_reject(lambda:fresh.append_colored([], [0]*n))
    must_reject(lambda:fresh.rollback().rollback())
    def mutate():fresh.base['s',0]=9
    must_reject(mutate)
    # Positive defaults remain protected even if the root later deletes them.
    st=Snapshot.initial({(2,'r'):9},[(0,{},[2])],[0])
    before,_=st.rebase({(2,'r'):None})
    b.check(before.lookup(0,(2,'r'))==9 and before.cost==1,'deleted positive')
    rigid=st.anchored_rows([(1,{(2,'r'):None},())])
    b.check(b.graph(rigid)[0]==[2,1],'implicit anchor conflict')
    # Invalid self-shared writes and nonbinary projections must fail closed.
    must_reject(lambda:encode({},[{0:1},{0:2}]))
    must_reject(lambda:b.union({0:1},{0:None}))
    return dict(crown_online=[n,spent],crown_batch=[2,less],fresh_branches=n,
                inserted_defaults=len(missing),required_tombstones=dirty,naive_changes=dirty,
                root_replacement_existing_tombstones=0,positive_deletion_saved=True)

def semantics():
    rng=random.Random(281)
    state=Snapshot.initial({});keys=tuple(product(range(3),range(3)))
    expected={};rebases=0;appends=0
    for t in range(100):
        r={k:rng.choice((None,1,2)) for k in keys if rng.randrange(3)==0}
        if t%4==3:
            nxt,modified=state.rebase(r);rebases+=1
            measured=sum((a.patch.get(k,-1)!=z.patch.get(k,-1)) for a,z in
                        zip(state.branches,nxt.branches,strict=True) for k in keys)
            b.check(modified==measured and modified<=len(state.branches)*len(r),'rebase')
        else:
            subjects={v for v in range(3) if rng.randrange(3)==0}
            actual={k:r.get(k,state.base.get(k)) for k in keys if k in r or k[0] in subjects}
            rows=[{} for _ in state.branches]
            for uid,old in expected.items():rows[state.route[uid]].update(old)
            candidates=[]
            for j,old in enumerate(rows):
                if all(k not in old or old[k]==v for k,v in actual.items()):
                    candidates.append((sum(k not in old and state.base.get(k)!=v
                                            for k,v in actual.items()),j))
            wanted=min(candidates) if candidates else (
                sum(state.base.get(k)!=v for k,v in actual.items()),len(rows))
            nxt,spent=state.append([(t,r,subjects)])
            b.check((spent,nxt.route[t])==wanted,'one-step optimum')
            expected[t]=actual;appends+=1
        b.check(nxt.rollback() is state,'lineage')
        state=nxt
        for uid,demand in expected.items():
            b.check(all(state.lookup(uid,k)==v for k,v in demand.items()),'cross-version drift')
    return dict(appends=appends,rebases=rebases,total=len(expected),branches=len(state.branches))

if __name__=='__main__':
    print(json.dumps(dict(exhaustive=small(),adversarial=online(),history=semantics()),
                     sort_keys=True,indent=1))
