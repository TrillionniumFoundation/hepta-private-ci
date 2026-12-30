"""Local-only audit of edge_v1. No GUI, device process, or additional corpus."""
import argparse
from bisect import bisect_right
from fractions import Fraction
from hashlib import sha256
from itertools import combinations_with_replacement, product
import json
from math import gcd
from numbers import Integral
from pathlib import Path
import sqlite3
import sys
import numpy as np

Q,S=1<<24,1<<38
B=Q*S+S-Q//2+1
OFF=[0]
for k in range(25):
    OFF.append(OFF[-1]+(2 if k==24 else Q>>(k+1))*(S>>k))
A=OFF[-1]


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def capacity():
    # Every a=Q bucket is still represented because S-Q/2 >= S-Q.
    return dict(reachable_per_scalar=B,a_reduced=A,complete_bits=(B**42-1).bit_length(),
                terminal_bits=((B*A)**21-1).bit_length(),uncoupled_terminal_bits=(B**21-1).bit_length())


def prefix(y,r,q=Q,s=S):
    h,m=q//2,s//q
    check(0<=y<=q and 0<=r<s and (y<q or r<=s-h),"unreachable checkpoint")
    if y<=h:
        p=(0,m)
        u,d=r%q,y*m+r//q
    elif y<q:
        p=(0,s-m)
        w,u=divmod((q-y)*s-r,q)
        d=s-u-w
    else:
        p=(1,s-1)
        u=s-h-r
        d=s-u
    check(min(u,d)>=0 and u+d<=s,"prefix convexity")
    x,c=divmod(p[0]*h+p[1]*q,s)
    check(divmod(u*x+d*q+c,s)==(y,r),"reachability")
    return p,(u,d)


def canonical_rows(rows):
    check(len(rows)==21,"lane count")
    for row in rows:
        check(len(row)==4 and all(isinstance(u,Integral) and not isinstance(u,bool)
                                  for u in row),"integer checkpoint")
        b,a,rb,ra=map(int,row)
        check(0<=rb<S and 0<=ra<S and 0<=b*S+rb<B and 0<=a*S+ra<B,"state alphabet")
        yield b,a,rb,ra


def b_store(rows):
    v=0
    for b,_,rb,_ in canonical_rows(rows):
        v=v*B+b*S+rb
    return v.to_bytes(163,"little")


def b_restore(blob):
    check(len(blob)==163,"uncoupled checkpoint length")
    v=int.from_bytes(blob,"little")
    rows=[]
    for _ in range(21):
        v,i=divmod(v,B)
        b,rb=divmod(i,S)
        rows.append((b,0,rb,0))
    check(v==0,"uncoupled padding")
    return rows[::-1]


def full_store(rows):
    v=0
    for b,a,rb,ra in canonical_rows(rows):
        for x,r in ((b,rb),(a,ra)):
            check(0<=x*S+r<B and 0<=r<S,"full checkpoint alphabet")
            v=v*B+x*S+r
    return v.to_bytes(326,"little")


def full_restore(blob):
    check(len(blob)==326,"full checkpoint length")
    v=int.from_bytes(blob,"little")
    rows=[]
    for _ in range(21):
        v,i=divmod(v,B)
        v,j=divmod(v,B)
        b,rb=divmod(j,S)
        a,ra=divmod(i,S)
        rows.append((b,a,rb,ra))
    check(v==0,"full padding")
    return rows[::-1]


def store(rows):
    v=0
    for b,a,rb,ra in canonical_rows(rows):
        k=gcd(a,Q).bit_length()-1
        i=a//Q if k==24 else a>>(k+1)
        code=OFF[k]+i*(S>>k)+(ra>>k)
        v=v*(B*A)+(b*S+rb)*A+code
    return v.to_bytes(324,"little")


def restore(blob):
    check(len(blob)==324,"checkpoint length")
    v=int.from_bytes(blob,"little")
    rows=[]
    for _ in range(21):
        v,x=divmod(v,B*A)
        z,y=divmod(x,A)
        b,rb=divmod(z,S)
        k=bisect_right(OFF,y)-1
        i,j=divmod(y-OFF[k],S>>k)
        a=i*Q if k==24 else (2*i+1)<<k
        rows.append((b,a,rb,j<<k))
    check(v==0,"noncanonical checkpoint")
    return rows[::-1]


def small_exhaustive():
    # Full single-lane grid. This separating family is a subset of all legal suffixes.
    q,s=4,8
    def step(states):
        return {divmod(u*x+d*q+r,s) for x,r in states
                for u in range(s+1) for d in range(s-u+1)}
    reached=step(step({(q//2,0)}))
    check(reached=={divmod(x,s) for x in range(q*s+s-q//2+1)},"tiny reachability")
    for y,r in reached:
        prefix(y,r,q,s)
    groups={}; patterns={}; reachable=set()
    for b,a,rb,ra in product(range(q+1),range(q+1),range(s),range(s)):
        # Identity, then reset b to 1 before testing its residue, then reveal a3 via g=S.
        sig=(b,)+tuple((u+rb)//s for u in range(s+1))+tuple(
            (u*a+d*q+ra)//s for u in range(s+1) for d in range(s-u+1))
        key=(b,rb,a,ra//gcd(a,q))
        check(groups.setdefault(key,sig)==sig and patterns.setdefault(sig,key)==key,"tiny classes")
        if (b,rb) in reached and (a,ra) in reached:
            reachable.add(key)
    return dict(q=q,s=s,states=(q+1)**2*s**2,classes=len(groups),tests=len(sig),
                reachable_states=len(reached)**2,reachable_classes=len(reachable))


def grid(engines):
    # Direct SQL scalar expression, Python unbounded integers, and the locked HIA program.
    z=(0,1,2,S//2-1,S//2,S//2+1,S-2,S-1,S)
    weights=[(u,v-u,d-v) for u,v,d in combinations_with_replacement(z,3)]
    xs=(0,1,Q//2-1,Q//2,Q//2+1,Q-1,Q)
    rs=(0,1,S//2-1,S//2,S//2+1,S-2,S-1)
    seq=[(*w,r) for w in weights for r in rs]
    count=0
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE cases(id INTEGER PRIMARY KEY,u,v,d,r)")
        db.executemany("INSERT INTO cases(u,v,d,r) VALUES(?,?,?,?)",seq)
        for x,y in product(xs,repeat=2):
            expected=[divmod(u*x+v*y+d*Q+r,S) for u,v,d,r in seq]
            got=db.execute("SELECT n/?1,n%?1 FROM (SELECT id,u*?2+v*?3+d*?4+r AS n "
                           "FROM cases) ORDER BY id",(S,x,y,Q)).fetchall()
            check(got==expected and all(type(t)==int for row in got for t in row),"SQL scalar")
            for start in range(0,len(seq),20):
                part=seq[start:start+20]
                rows=[(0,1,u,v,d) for u,v,d,r in part]+[(0,)*5]*(20-len(part))
                carry=[r for u,v,d,r in part]+[0]*(20-len(part))
                for engine in engines:
                    t,r=engine.step([x,y]+[0]*30,rows,carry)
                    check(list(zip(t,r))[:len(part)]==expected[start:start+20],"HIA scalar")
            count+=len(seq)
    return dict(count=count,weights=len(weights),max_numerator=Q*S+S-1)


def fixture(rng,n):
    co=np.empty((5,n,4,21),dtype="<i8")
    for l,h in ((0,3),(3,5)):
        vals=np.sort(rng.integers(0,S+1,size=(h-l,n,4,21)),axis=0)
        co[l:h]=np.diff(vals,axis=0,prepend=0)
    # All 25 gcd classes plus reachable endpoints and independent random residue pairs.
    for i in range(1,n):
        for j in range(21):
            a,b=(int(rng.integers(0,Q)) for _ in range(2))
            k=(i-1)*21+j
            if k<24:
                a=1<<k
            elif k<31:
                a=(0,Q-1,Q,Q,Q//2+1,Q,1)[k-24]
                b=(Q,Q,Q-1,Q//2,Q//2+1,Q,0)[k-24]
            rb,ra=(int(rng.integers(0,S)) for _ in range(2))
            if b==Q:
                rb=S-Q//2 if k!=25 else 0
            if a==Q:
                ra=S-Q//2 if k!=27 else 0
            for t,((u,d),(w,h)) in enumerate(zip(prefix(b,rb),prefix(a,ra))):
                co[:,i,t,j]=(u,0,d,w,h)
            if k<31:
                co[:,i,2,j]=(S,0,0,S-1,0)
                co[:,i,3,j]=(0,S,0,S,0)
    keep=(S,0,0,S,0)
    m=S//Q
    cases=[
      [(0,0,S,0,S-m),(S-1,1,0,S,0),(0,0,S,S,0),keep], # exact upper limit
      [(2*m-1,0,0,S,0),(0,0,1,S,0),keep,keep],           # dropped carry
      [(0,S,0,0,S),keep,keep,keep],                         # old vs new a
      [(1,0,0,S,0),(Q//2,0,0,S,0),keep,keep],               # two distinct histories
      [(0,0,m,S,0),(Q//2,0,0,S,0),keep,keep],
      [(2*m-1,0,0,2*m-1,0),(S,0,0,0,S-m+1),(0,S-m+1,0,S,0),keep],
      [(0,0,0,4*m-1,0),(0,S-1,0,S,0),keep,keep],
    ]
    for j,seq in enumerate(cases):
        co[:,0,:,j]=np.array(seq,dtype="<i8").T
    return co


def oracle(co):
    expect=[]; lo=hi=dc=da_max=Fraction(0)
    for item in co.transpose(1,2,3,0).tolist():
        states=[(Q//2,Q//2,0,0)]*21
        ideal=[(Fraction(Q//2),Fraction(Q//2),False)]*21
        for t,step in enumerate(item,1):
            for j,(u,v,d,w,h) in enumerate(step):
                b,a,rb,ra=states[j]
                ib,ia,coupled=ideal[j]
                b1,c1=divmod(u*b+v*a+d*Q+rb,S)
                a1,c2=divmod(w*a+h*Q+ra,S)
                ib,ia=(u*ib+v*ia+d*Q)/S,(w*ia+h*Q)/S
                coupled=coupled or v!=0
                lo=min(lo,b1-ib); hi=max(hi,b1-ib)
                da_max=max(da_max,abs(a1-ia))
                if not coupled:
                    dc=max(dc,abs(b1-ib))
                check(0<=min(a1,b1)<=max(a1,b1)<=Q and 0<=min(c1,c2)<=max(c1,c2)<S,"range")
                states[j]=(b1,a1,c1,c2)
                ideal[j]=(ib,ia,coupled)
                expect.append(states[j])
    check(lo>-2 and hi<2 and da_max<1 and dc<1,"rational envelope")
    return np.asarray(expect,dtype="<i8").reshape(-1,4,21,4),dict(
        delta_b_min=float(lo),delta_b_max=float(hi),delta_a_abs_max=float(da_max),
        uncoupled_b_abs_max=float(dc))


def resume(engine,co,checkpoint,start):
    groups=[]
    for k in (0,7,14):
        b,a,rb,ra=zip(*checkpoint[k:k+7])
        groups.append((b+a,rb+ra+(0,)*6))
    for t in range(start,4):
        groups=demo.cell.advance(engine,co[:,t],groups)
    return [(x[k],x[k+7],r[k],r[k+7]) for x,r in groups for k in range(7)]


def recurrence(co,engines,synthetic):
    expected,error=oracle(co)
    rows=sq.run_local(sq.recurrence(co))
    check(all(type(t)==int for row in rows for t in row),"REAL in SQL state")
    check([r[:3] for r in rows]==list(product(range(len(expected)),range(1,5),range(21))),"SQL order")
    got=np.asarray([r[3:] for r in rows],dtype="<i8").reshape(expected.shape)
    check(np.array_equal(got,expected),"integer oracle")
    changed=0
    uncoupled=0
    for engine in engines:
        check(np.array_equal(demo.process(engine,co),expected),"HIA recurrence")
        for i,history in enumerate(got.tolist()):
            for t in (1,2,3):
                state=resume(engine,co[:,i],history[t-1],t)
                check(state==list(map(tuple,history[-1])),"full SQL-to-HIA restore")
            complete=full_store(got[i,1])
            check(full_restore(complete)==list(map(tuple,history[1])),"full 326-byte roundtrip")
            blob=store(got[i,1])
            compact=restore(blob)
            check(store(compact)==blob,"code roundtrip")
            if engine is engines[0]:
                changed+=sum(tuple(x)!=y for x,y in zip(history[1],compact))
            reduced=resume(engine,co[:,i],compact,2)
            check([r[0] for r in reduced]==[r[0] for r in history[-1]],"terminal b")
            if not co[1,i,2:].any():
                payload=b_store(got[i,1])
                uncoupled+=int(engine is engines[0])
                tail=resume(engine,co[:,i],b_restore(payload),2)
                check([r[0] for r in tail]==[r[0] for r in history[-1]],"uncoupled b")
    report=dict(items=len(expected),scalars=expected.size,sha256=demo.digest(expected),
                uncoupled_restarts_per_engine=uncoupled,
                reduced_residue_changes=changed,full_restarts_per_engine=3*len(expected),
                compact_restarts_per_engine=len(expected),zero_coupling=not co[1].any().item(),error=error)
    if synthetic:
        u=got[0].tolist()
        extreme=[u[t][0][0]*S+u[t][0][2] for t in (1,2)]
        check(extreme==[Q*S-1,Q*S+S-1],"reachable extremes")
        check(u[0][3]!=u[0][4] and all(s[3]==s[4] for s in u[1:]),"reverse collision")
        check(u[1][1][0]==1 and u[0][2][0]==Q//2,"carry/order")
        check(error["delta_b_min"]<-1.999 and error["delta_b_max"]>1.999,"coupling witnesses")
        report["witnesses"]=dict(exact=[divmod(x,S) for x in extreme],
            via_binary64=[divmod(int(float(x)),S) for x in extreme],different_prefix=u[0][3:5],
            identical_next=u[1][3],carry_kept_vs_discarded=[u[1][1][0],Q//S],
            old_a_vs_new_a=[u[0][2][0],u[0][2][1]])
    return report


def ballot(rng,engines,root):
    # Independent exhaustive scalar ballot; the generated ballot SQL is tested below.
    with sqlite3.connect(":memory:") as db:
        sql=f"""WITH RECURSIVE v(x) AS (VALUES(0) UNION ALL SELECT x+1 FROM v WHERE x<31),
        rows AS (SELECT a.x p,b.x q,c.x r,d.x s FROM v a,v b,v c,v d),
        h AS (SELECT p+q+r+s AS z,(p*{Q//32}*{S//2}+r*{Q//32}*{S//2})/{S} AS l,
        (q*{Q//32}*{S//2}+s*{Q//32}*{S//2})/{S} AS r2 FROM rows),
        score AS (SELECT z,(l*{S//2}+r2*{S//2})/{S} AS w FROM h)
        SELECT count(*),sum(w!=z*{Q//128} OR typeof(w)!='integer') FROM score"""
        n,wrong=db.execute(sql).fetchone()
    check(n==32**4 and wrong==0,"ballot scalar")
    x=rng.integers(0,32,size=(127,4,14),dtype="<i8")
    for i in range(127):
        x[i,:2,:]=0
        for j in range(7):
            x[i,0,j]=int(((i+1)>>j)&1)
    x[0,2:]=31
    scores=x.reshape(-1,2,2,7).sum(axis=(1,2))
    for k in range(7):
        p=np.roll(np.arange(7),k)
        truth=p[scores[:,p].argmax(axis=1)].reshape(-1,2).tolist()
        got=sq.run_local(sq.ballot(x,p))
        check(got==[(i,*v) for i,v in enumerate(truth)],"SQL priority")
        for engine in engines:
            check(demo.cell.route(engine,x,p,root).tolist()==truth,"HIA priority")
    p=np.arange(7,dtype=float)
    try:
        sq.ballot(x,p)
        accepted=True
    except ValueError:
        accepted=False
    try:
        demo.cell.route(demo.cell.h.CarryAssembly(),x[:1],p,root)
        rejected=False
    except (ValueError,IndexError,TypeError):
        rejected=True
    return dict(scalar_cases=n,errors=wrong,priority_cycles=7,tie_sets=127,
                pairs=7*len(x),float_priority_sql_accept=accepted,float_priority_route_reject=rejected)


def invalid_cases(engines):
    def rejected(thunk):
        try:
            thunk()
        except ValueError:
            return True
        return False
    x=np.zeros((5,1,4,21),dtype="<i8")
    x[0,0,0,0]=S
    x[1,0,0,0]=1
    check(rejected(lambda:sq.recurrence(x)),"convexity required")
    check(rejected(lambda:sq.recurrence(x.astype(float))),"integer coefficients required")
    bad=[(Q+1,S,0,0),(Q,S,1,0),(Q,S,0,S),(Q,-1,0,0)]
    for engine in engines:
        for value,u,v,r in bad:
            check(rejected(lambda:engine.step([value]*32,[(0,1,u,v,0)]*20,[r]*20)),"HIA input range")
    for load,n in ((restore,324),(full_restore,326),(b_restore,163)):
        check(rejected(lambda:load(bytes([255])*n)),"noncanonical code")
    return dict(sql_rejected=2,hia_rejected_per_engine=len(bad),checkpoint_rejected=3)


def main():
    global demo,sq
    parser=argparse.ArgumentParser()
    parser.add_argument("package",type=Path)
    parser.add_argument("--native",type=Path)
    parser.add_argument("--source",type=Path,help="compare repository SQL, demo and HIA source")
    args=parser.parse_args()
    root=args.package.resolve()
    sys.path.insert(0,str(root))
    import edge_demo as demo
    import edge_sql as sq
    demo.verify()
    engines=[demo.cell.h.CarryAssembly()]
    if args.native:
        engines.append(demo.cell.h.CarryNative(args.native))
    rng=np.random.default_rng(20261229)
    out=dict(sqlite=sqlite3.sqlite_version,numpy=np.__version__,
        manifest=sha256((root/"SHA256SUMS").read_bytes()).hexdigest(),
        capacity=capacity(),small=small_exhaustive())
    check(out["capacity"]["terminal_bits"]==2592 and out["capacity"]["complete_bits"]==2605,"capacity")
    if args.source:
        out["source_equal"]={name:(root/name).read_bytes()==(args.source/name).read_bytes()
                             for name in ("edge_demo.py","edge_sql.py","hia_q38.hepta")}
    out["invalid"]=invalid_cases(engines)
    out["scalar"]=grid(engines)
    out["fixture"]=recurrence(fixture(rng,64),engines,True)
    with np.load(root/"stable_clock.npz",allow_pickle=False) as z:
        p={k:z[k] for k in z.files}
    phrases=[s for pair in product(demo.PHRASES,repeat=2) for s in pair]
    co,_,_,_=demo.cell.encode(phrases,root,p)
    out["demo"]=recurrence(co,engines,False)
    out["ballot"]=ballot(rng,engines,root)
    out["calls"]={e.backend:e.calls for e in engines}
    print(json.dumps(out,indent=2,sort_keys=True))


if __name__=="__main__":
    main()
