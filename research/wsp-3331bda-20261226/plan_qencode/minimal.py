"""Check real-valued score inequalities and lower bounds for a static readout."""
from cases import *
from geometry import (Geometry,columns,GAMMAS,CAP,NOISE,sq_interval,dot,vector,stringify)
from itertools import combinations
from math import sqrt
from scipy.optimize import linprog
import argparse

TARGET=(675,1731)
# Zero-based flattening of [3,85]. The fourth position is the extra REPAIR link.
EXTRA={675:(80,162,165),1731:(171,)}
UNION=EXTRA[675]+EXTRA[1731]


def certificate(g,i):
    # Throw away every row that uses a continuation outside the block under
    # examination. Impose no margin, and even give the candidate a noise allowance.
    allowed={1,2} if i==675 else {3}
    rows=[h for h,(_,a,j) in enumerate(g.meta) if {a,j}.intersection({1,2,3}).issubset(allowed)]
    excluded=[k for k in range(255) if k//85+1 not in allowed]
    missing=list(combinations(range(170),2)) if i==675 else [()]
    initial=len(missing)
    proof=[]
    choice=()
    while missing:
        cut=g.cut(columns(choice),-NOISE,rows)
        require(cut.rules_out(choice) and all(cut.extra[k]==0 for k in excluded),'nonlocal')
        unresolved=[q for q in missing if not cut.rules_out(q)]
        require(len(unresolved)<len(missing),'progress')
        proof.append(dict(training_columns=choice,dual=cut.y,eliminated=len(missing)-len(unresolved)))
        missing=unresolved
        if missing:
            choice=max(missing,key=lambda q:sum(cut.extra[j] for j in q))
    return dict(allowed=sorted(allowed),reduced_rows=len(rows),coverage=initial,
                witnesses=proof,dual_lower=verify_cuts(g,i,proof))


def verify_cuts(g,i,proof):
    # Rebuild every cut directly from its integer data, without an optimizer.
    cuts=[g.witness(z['dual'],-NOISE) for z in proof]
    excluded=range(170,255) if i==675 else range(170)
    require(all(not any(cut.extra[j] for j in excluded) for cut in cuts),'free rows')
    remaining=list(combinations(range(170),2)) if i==675 else [()]
    worst=None
    for cut,record in zip(cuts,proof,strict=True):
        left=[]
        bounds=[]
        for pair in remaining:
            squares=cut.base+sum(cut.extra[j] for j in pair)
            # Nonzero only on examples using a readout constraint.
            require(squares>0,'zero direction')
            if 64*cut.num**2>25*cut.den**2*squares:
                bounds.append(squares)
            else:
                left.append(pair)
        require(len(bounds)==record['eliminated'] and len(bounds)>0,'elimination count')
        norm2=F(cut.num**2,cut.den**2*max(bounds))
        worst=norm2 if worst is None else min(worst,norm2)
        remaining=left
    require(not remaining and worst>CAP**2,'lower bound')
    return sq_interval(worst)


def skip_only(g,extra):
    # Any one nonnegative linear combination is sufficient for exclusion.
    A=g.A[:,[j+147 for j in extra]]
    b=g.g-float(NOISE)
    eq=np.vstack([A.T,np.ones(len(A))])
    c=np.r_[np.zeros(len(extra)),1.]
    result=linprog(-b,A_eq=eq,b_eq=c,bounds=(0,None),method='highs',
                   options={'presolve':True})
    if result.success and -result.fun>1.e-8:
        weights=[(j,round(x*(1<<45))) for j,x in enumerate(result.x) if x>2**-45]
    else:
        m=np.linalg.norm(A,axis=1)
        k=int(np.argmax(b-float(CAP)*m))
        weights=[(k,1)]
    z=g.witness(weights,-NOISE)
    tot=sum(z.extra[j] for j in extra)
    require(64*z.num**2>25*z.den**2*tot,'skip-only bound')
    return dict(dual=weights,lower_norm=sq_interval(F(z.num**2,z.den**2*tot)) if tot else 'infeasible')


def minimal_origin(g):
    reports=[]
    for gap in (-NOISE,*GAMMAS):
        result=g.minimum(columns([]),gap)
        require(result.cost>CAP**2,'radius obstruction')
        rec=result.report()
        rec.update(requested=str(gap),interval=sq_interval(result.cost))
        reports.append(rec)
    return reports


def analyze(worlds,proposals):
    info={}
    for i in TARGET:
        p=worlds[i]
        route,table,audit,nodes=keys(p)
        require(route==proposals[i],'source')
        shape=sc.target(nodes,route)
        states,act,labels=na.check(p,shape)
        options=[k for k,row in audit.items() if row['lower'][1]>0 and table[3][k]>0]
        require(len(options)==1 and tuple(options)==route,'no alternative')
        require(all(table[3][k]>0 for k in states),'unreachable')
        g=Geometry(p,nodes,route)
        bi=sc.b.utility(sc.estimate(route,table))-sc.b.utility(table[0][()])
        guarantee=table[3][route[0]]*audit[route[0]]['lower'][1]
        require(bi>=guarantee>0,'gain')
        info[str(i)]=dict(states=len(states),actions=len(act),leaves=len(labels),reach=float(table[3][route[0]]),
          lower=float(guarantee),own_delta=float(bi),original=sc.digest(p),
          matrix=g.pin,linear_rows=len(g.meta),immutable_rows=len(g.fixed),immutable_min=float(g.immutable),
          policy_alternatives=len(options),origin=minimal_origin(g),necessary=certificate(g,i),
          extension=EXTRA[i],skip_only=skip_only(g,EXTRA[i]))
        print(i,info[str(i)]['necessary']['dual_lower'],info[str(i)]['skip_only'],flush=True)
    return dict(worlds=info,proposal=TV,noise=str(NOISE),
                sources={p:sha((HERE/p).read_bytes()) for p in ('geometry.py','cases.py','minimal.py')})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    opts=parser.parse_args()
    result=analyze(*routes())
    raw=pack(result)+b'\n'
    path=HERE/'proof.json'
    if opts.check:
        require(raw==path.read_bytes(),'counterexample changed')
    else:
        with path.open('xb') as f:
            f.write(raw)
    print(len(raw),sha(raw))
