"""Exact scalar checks, partial-observation tests and native boundary cases."""
import math
import struct
from collections import Counter
from decimal import Decimal, localcontext
from functools import lru_cache
from itertools import combinations, product
from native import CAP, EPS, Q, STATUS, WEIGHTS

TICK = Q // 16
HEADS = ('PERC','MEM','PRED','CTRL','VERIFY','ACT','LEARN','fee','permit')
ROLES = ('Representation','MemoryRead','Predictor','Value','Decision','Evaluator',
         'Planner','Router','ActionProposal','Plasticity','Communication')


def vectors(row):
    """Independent exhaustive comparison. HIA instead uses a top-two tournament."""
    x, mem, pred, ctrl, v, a, learn, fee, mask = [tuple(row[i:i+4]) for i in range(0,36,4)]
    eligible = tuple(int(mask[i] and v[i]>-EPS) for i in range(4))
    available = [i for i in range(4) if eligible[i] and a[i]>-EPS]
    certain = [i for i in available if v[i]>EPS and a[i]>EPS and
               all(i==j or not eligible[j] or a[i]-EPS>a[j]+EPS for j in range(4))]
    assert len(certain)<=1
    choice = certain[0]+1 if certain else -1 if available else 0
    plan = tuple(c-min(f,Q-f) for c,f in zip(ctrl,fee))
    return x+mem+pred+ctrl+(choice,0,0,0)+v+plan+eligible+a+learn


def role_results(model, rows):
    y = []
    for i in range(0,len(rows),2048):
        batch = rows[i:i+2048]
        outputs = model.roles(batch)
        assert outputs == list(map(vectors,batch))
        y.extend(outputs)
    return y


def limits(t):
    b, a = struct.unpack_from('<q24xq', WEIGHTS, 64*t)
    return a,b


def valid(row):
    q,r,lo,hi,spent,fee,budget,reserve,*flags = row
    return (0<=q<=Q and 0<=r<=Q and max(0,q+r-Q)<=lo<=hi<=min(q,r)
            and 0<=spent<=16 and 0<=fee<=16 and 0<=reserve<=budget<=CAP
            and all(x in (0,1) for x in flags))


def oracle(row):
    if not valid(row):
        return (-4,0,0,0)
    q,r,lo,hi,spent,fee,budget,reserve,permit,*flags = row
    a,b = limits(fee)
    low = Q*(r-hi)-b*(Q-q)
    high = Q*(r-lo)-a*(Q-q)
    assert -Q*Q<=low<=high<=Q*Q
    if not permit or spent+fee+reserve>budget:
        state = -2
    elif q==Q:
        state = -3
    else:
        state = 1 if low>0 else 0 if high<=0 else -1
    return state,int(state==1 and all(flags)),low,high


@lru_cache(None)
def moment(tick):
    with localcontext() as ctx:
        ctx.prec = 90
        k = Decimal(tick)/16
        return (k-1).exp(), k.exp()


def exact_gain_sign(n,d,tick):
    """90 significant digits, independent of the integer threshold representation."""
    with localcontext() as ctx:
        ctx.prec = 90
        yes,no = moment(tick)
        compare = d-(n*yes+(d-n)*no)
        return (compare>0)-(compare<0)


def retry_results(model, rows):
    y = []
    for i in range(0,len(rows),4096):
        batch = rows[i:i+4096]
        outputs = model.conditional(batch)
        assert outputs == list(map(oracle,batch))
        for row,(code,offer,x,z) in zip(batch,outputs,strict=True):
            q,r,lo,hi,spent,t = row[:6]
            if code==1:
                assert exact_gain_sign(r-hi,Q-q,t)>0
            if code==0:
                assert exact_gain_sign(r-lo,Q-q,t)<=0
        y.extend(outputs)
    return y


def counts(outputs):
    return dict(Counter(STATUS[x[0]] for x in outputs))


def legal(model):
    grid = []
    for q,r in product(range(0,Q+1,TICK),repeat=2):
        for j in range(max(0,q+r-Q),min(q,r)+1,TICK):
            for t in range(17):
                grid.append((q,r,j,j,0,t,17,1,1,1,1,1,1))
    yn = retry_results(model, grid)
    assert len(grid)==16473 and sum(x[1] for x in yn)==6956
    border = []
    for t in range(17):
        for d in [1,17,Q//3,Q//2,Q-1,Q]:
            loc = limits(t)[0]*d//Q
            for m in range(max(0,loc-2),min(d,loc+3)+1):
                border.append((Q-d,m,0,0,0,t,17,1,1,1,1,1,1))
    edge = retry_results(model,border)
    assert len(edge)==515 and counts(edge)['defer']==40
    # On one legal joint, conditional value crosses strictly once as fee increases.
    by_price = [(Q//2,Q//2,Q//8,Q//8,0,t,17,1,1,1,1,1,1) for t in range(17)]
    yp = retry_results(model,by_price)
    assert [z[0] for z in yp]==sorted((z[0] for z in yp),reverse=True)
    # Every permit/receipt combination, with hypothetical positive, negative and ambiguous values.
    flags = [(Q//2,Q//2,lo,hi,0,8,17,1,*bits) for bits in product([0,1],repeat=5)
             for lo,hi in [(0,0),(Q//2,Q//2),(0,Q//2)]]
    trials = retry_results(model,flags)
    assert sum(z[1] for z in trials)==1
    boundary = [(Q//2,Q//2,0,0,7,8,16,x,1,1,1,1,1) for x in range(3)]
    boundary += [(Q//2,Q//2,0,0,16,16,CAP,CAP,1,1,1,1,1)]
    assert [x[0] for x in retry_results(model,boundary)]==[1,1,-2,-2]
    return dict(grid=counts(yn),border=counts(edge),
                fee_sweep_0_to_16=[z[0] for z in yp],evidence_and_permit=counts(trials),
                synthetic_offers=sum(z[1] for z in trials),reserve_edges=len(boundary))


def replace(row,i,v):
    return row[:i]+(v,)+row[i+1:]


def rejection(model):
    positive = (Q//2,Q//2,0,0,0,8,16,1,1,1,1,1,1)
    invalid = []
    for i,maximum in enumerate([Q]*4+[16]*2+[CAP]*2+[1]*5):
        invalid.extend(replace(positive,i,v) for v in [-1,maximum+1,-(1<<63),(1<<63)-1])
    invalid += [replace(positive,2,1),replace(positive,3,Q//2+1),
                replace(positive,0,Q),replace(positive,7,17)]
    rows = [r for x in invalid for r in (positive,x,positive)]
    actual = retry_results(model,rows)
    assert all(actual[i]==(-4,0,0,0) for i in range(1,len(rows),3))
    assert all(x[1]==1 for i,x in enumerate(actual) if i%3!=1)
    empty = (0,)*36
    bad = [replace(empty,i,v) for i in range(36) for v in
           ((-8*Q-1,8*Q+1) if i<28 else (-1,Q+1) if i<32 else (-1,2))]
    bad.extend([empty+(1,),empty[:-1],replace(empty,0,True),replace(empty,1,0.0)])
    malformed = [positive[:-1],positive+(0,),replace(positive,1,0.5),
                 replace(positive,9,True),replace(positive,11,1<<63)]
    failures = 0
    for fn,cases,oversize in ((model.roles,bad,[empty]*3277),(model.conditional,malformed,[positive]*10083)):
        for inp in [[x] for x in cases]+[[],oversize]:
            try:
                fn(inp)
            except ValueError:
                failures += 1
            else:
                raise AssertionError('bad ABI accepted')
    return dict(native_invalid_rows=len(invalid),unaltered_neighbors=2*len(invalid),
                host_bad_role_rows=len(bad),host_bad_retry_rows=len(malformed),
                host_extent_rejections=4,total_host_rejected=failures)


def role_edges(model):
    rows = []
    # Every pair of competing lanes. Exact EPS, 2*EPS and one-unit neighborhoods.
    for i,j in combinations(range(4),2):
        for v in [-EPS-1,-EPS,-EPS+1,0,EPS,EPS+1,8*Q]:
            for a in [-8*Q,-EPS-1,-EPS,-EPS+1,0,EPS,EPS+1,8*Q]:
                for delta in [-2*EPS-1,-2*EPS,-2*EPS+1,0,2*EPS-1,2*EPS,2*EPS+1]:
                    for pi,pj in product([0,1],repeat=2):
                        x=[0]*36
                        x[16+i],x[16+j]=v,EPS+1
                        x[20+i],x[20+j]=a,min(8*Q,max(-8*Q,a-delta))
                        x[32+i],x[32+j]=pi,pj
                        rows.append(tuple(x))
    seen=Counter(y[16] for y in role_results(model,rows))
    assert set(seen)==set(range(-1,5))
    return {'cases':len(rows),'decision_codes':dict(seen)}


def missing_observations(model):
    # Exact finite roster. A has eight successes. B has eight successes known in aggregate.
    # Among A failures observe k B results, s of them successful. No missingness assumptions.
    rows = []
    detail = []
    completions = 0
    for k in range(9):
        for s in range(k+1):
            domain = set()
            for remaining_bits in product([0,1],repeat=8-k):
                fail_a_yes_b = s+sum(remaining_bits)
                joint = 8-fail_a_yes_b
                # Exactly C(8,joint) completions on the A=1 subpanel.
                completions += math.comb(8,joint)
                domain.add(joint)
            lo,hi = max(0,k-s),min(8,8-s)
            assert set(range(lo,hi+1))==domain
            rows.append((8*TICK,8*TICK,lo*TICK,hi*TICK,0,8,16,1,1,1,1,1,1))
            detail.append((k,s))
    states = retry_results(model,rows)
    breakdown = {}
    for k in range(9):
        examples=[x for (j,s),x in zip(detail,states) if k==j]
        breakdown[str(k)]=counts(examples)
    assert len(states)==45 and counts(states)=={'defer':20,'stop':15,'retry':10}
    return dict(roster=16,known_A_success=8,known_B_success=8,
                total_completions_over_nested_subproblems=completions,partial_cases=len(rows),
                by_observed_failure_count=breakdown,decision_totals=counts(states))
