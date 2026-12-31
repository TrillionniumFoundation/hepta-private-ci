"""Native chain, independent integer oracle, exact unrounded chain and fixed intervals."""
from pathlib import Path
import hashlib
import math
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from age_runtime import save,check
from age_native import build
from age_fields import Q,S,K,F,start,sources,ORIGIN,EDIT
from age_oracle import Bridge,exact_step,dot


def ceiling(z):
    return math.ceil(z*K)


def run_one(fn,meta,L,split,field,p,r,v,defects,saved,tag):
    m,n = len(p),len(p)-L-1
    origin = start(L,tag)
    check(saved["initial"]==tag and len(saved["rows"])==6*L)
    adapter = Bridge(fn,field,m,split)
    native = tuple(x*(Q//4) for x in origin)
    native_hi = native_lo = 0
    independent = list(native)
    stored = list(origin)
    stored_cnt = oracle_cnt = 0
    tv_budget = cnt_budget = 0
    denom = 4
    digest = hashlib.sha256()
    maxima = dict(local_tv=0,accumulated_tv_bound=0,tv=0,reward_error=0,reward_bound=0,
                  field_bits=0,spare=0)
    checkpoints = []
    ties = zero = changed = 0
    cap = F(1,50 if L==4 else 100)
    for k,record in enumerate(saved["rows"],1):
        check(k==record["k"])
        trace = adapter.activate(native,native_hi,native_lo)
        truth,moved,tied,bits = exact_step(independent,p,r,oracle_cnt)
        if trace!=truth:
            raise ArithmeticError((meta["key"],tag,k,"native and oracle differ"))
        digest.update(adapter.dst.raw)
        independent = list(truth[:m])
        oracle_cnt = truth[-2]*Q+truth[-1]
        # Change in R0 and R1 mass includes R0 aging. Subtract it before counting new hits.
        numer = lambda j:trace[m+j]*Q+trace[2*m+j]
        observed = numer(n)
        if split:
            observed += numer(n+1)-native[n]*Q
        check(observed==trace[-4]*Q+trace[-3],"age carry counted as reward")
        native = trace[:m]
        native_hi,native_lo = trace[-2:]
        check(sum(native)==Q and all(0<=x<=Q for x in native))
        check(native_hi*Q+native_lo==oracle_cnt)
        ties += int(tied)
        zero += int(trace[-5]==0)
        # Exact unrounded matrix path, denominator 4 Q^k.
        stored_cnt = stored_cnt*Q+dot(stored,r)
        stored = [dot(stored,col) for col in zip(*p)]
        denom *= Q
        check(sum(stored)==denom)
        exact = F(stored_cnt,denom)
        actual = F(oracle_cnt,Q*Q)
        tv = F(sum(abs(a*denom-b*Q) for a,b in zip(native,stored)),2*denom*Q)
        cnt_budget += tv_budget*(max(r)-min(r))
        tv_budget += moved
        mass_bound = F(tv_budget,Q**2)
        reward_bound = F(cnt_budget,Q**3)
        check(tv<=mass_bound<=F(k*m,4*Q))
        check(abs(actual-exact)<=reward_bound<=F(m*k*(k-1),8*Q))
        changed += int(tv>0)
        measures = dict(local_tv=ceiling(F(moved,Q**2)),tv=ceiling(tv),
                        accumulated_tv_bound=ceiling(mass_bound),reward_error=ceiling(abs(actual-exact)),
                        reward_bound=ceiling(reward_bound),field_bits=bits,spare=trace[-5])
        for key,val in measures.items():
            maxima[key] = max(maxima[key],val)
        lower,upper = (F(dot(origin,side),4*S) for side in zip(*v[k]))
        f64 = F(record["forward"])
        f64_error = abs(exact-f64)
        check(record["float_forward"]==ceiling(f64_error))
        analytic = F(dot(origin,defects[k-1]),4*S)
        check(record["total"]==ceiling(analytic+f64_error))
        deviation = max(abs(actual-lower),abs(actual-upper))
        native_bound = analytic+reward_bound
        check(deviation<=native_bound,"analytic enclosure")
        if record["metric"]:
            checkpoints.append(dict(k=k,original_inside=record["inside"],original_total=record["total"],
                stored_bound=ceiling(analytic),actual_minus_stored=[math.floor((actual-exact)*K),
                math.ceil((actual-exact)*K)],native_count_q96=oracle_cnt,native_deviation=ceiling(deviation),
                native_bound=ceiling(native_bound),native_bound_within_cap=native_bound<=cap,**measures))
    check([c["k"] for c in checkpoints]==[L,3*L,6*L])
    return dict(initial=tag,steps=6*L,trace=digest.hexdigest(),words=6*L*(4*m+5),
                nonexact_steps=changed,tie_at_cut=ties,no_spare=zero,maximum=maxima,metrics=checkpoints)


def replay(fn):
    results = []
    for inputs in sources():
        meta,L,split,b,p,r,v,defects,runs = inputs
        rows = [run_one(fn,meta,L,split,b,p,r,v,defects,saved,tag) for tag,saved in enumerate(runs)]
        check(len(rows)==2)
        results.append(dict(key=meta["key"],field=meta["field"],proof=meta["proof"],
                     mode=meta.get("kind","original"),L=L,m=len(p),runs=rows))
    return results


if __name__=="__main__":
    with build() as (fn,receipt):
        data = dict(build=receipt,parent=ORIGIN,edits=EDIT,integer_scale=Q,display_scale=K,panels=replay(fn))
        save("REPLAY.json",data)
