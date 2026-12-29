"""No corpora or model data. Full-vector direct HIA vs arbitrary-precision reference."""
import argparse
from decimal import Decimal, localcontext
from hashlib import sha256
from itertools import product
import json
from math import gcd
from pathlib import Path
import random
import struct
import sys
from time import perf_counter_ns

from bounded import BoundedMix, Q, D, K, L, BLOCK, WORD, regret_bound

HERE=Path(__file__).resolve().parent
EXACT=HERE.with_name("causal_mixcheck_20261229")/"mixcheck.py"
EXACT_PIN="edce588b8b12f3272699924ba8d9ea6839354d2c1308b28da926a901c15471ca"
SEED=2026122902


def need(ok, why):
    if not ok:
        raise AssertionError(why)


def dec(n,d):
    with localcontext() as ctx:
        ctx.prec=34
        return str(Decimal(n)/Decimal(d))


def logratio(a,b):
    with localcontext() as ctx:
        ctx.prec=45
        return str(Decimal(a).ln()-Decimal(b).ln())


def mass(k):
    return (k,Q-254-k)+(1,)*254


def emit_certificate(w,x,y,z):
    need(sum(z)==Q and min(z)>0,"normalization")
    absolute=0
    for i,j,k in zip(x,y,z):
        m=w*i+(Q-w)*j
        need(k*Q*Q>=K*m and k*Q-m<Q,"retention or ceiling")
        absolute+=abs(k*Q-m)
    need(absolute<=2*255*Q,"local TV")
    return absolute


def update_certificate(w,a,b,after):
    x,y=w*a,(Q-w)*b
    s=x+y
    need(after*s>=L*x and (Q-after)*s>=L*y,"posterior retention")
    error=abs(after*s-Q*x)
    need(error<=s,"posterior error")
    return error/s


def grid(engine):
    from hepta.hia_core_api import execute_core
    values=(1,2,255,256,2**24-1,2**24,2**24+1,Q//2,K-1,K)
    priors=(1,2,255,Q//2-1,Q//2,Q//2+1,Q-255,Q-2,Q-1)
    scalar_steps={"pieces":set(),"posterior":set()}
    scalar=cases=ties=0
    for w,i,j in product(priors,values,values):
        x,y=mass(i),mass(j)
        initial=w.to_bytes(6,"little")
        ref=BoundedMix.restore(initial)
        real=BoundedMix.restore(initial,engine)
        z=real.predict(x,y)
        need(ref.predict(x,y)==z,"native vector")
        emit_certificate(w,x,y,z)
        ref.observe(0)
        real.observe(0)
        need(ref.snapshot()==real.snapshot(),"native state")
        after=real.posterior_q48()[0]
        update_certificate(w,i,j,after)
        flip=engine.update(struct.pack("<3Q",Q-w,j,i))
        need(WORD.unpack(flip)[0]==Q-after,"posterior symmetry")
        m=w*i+(Q-w)*j
        tie=(L*w*i)%m==0
        ties+=int(tie)
        if cases%53==0 or (tie and w==Q//2):
            for fn,expected in (("pieces",[(K*m+Q*Q-1)//(Q*Q),(m+Q-1)//Q]),
                               ("posterior",after)):
                r=execute_core(engine.program,fn,[w,i,j],max_steps=4000,max_heap_bytes=0)
                need(r["status"]=="returned" and r["result"]==expected,"scalar HIA")
                need(r["resources"]["peak_bytes"]==0,"scalar heap")
                scalar_steps[fn].add(r["steps"])
                scalar+=1
        cases+=1
    return dict(full_vectors=cases, exact_coordinates=cases*D, swapped_updates=cases,
                exact_ties=ties, interpreter_invocations=scalar,
                interpreter_steps={k:sorted(v) for k,v in scalar_steps.items()})


def invalid(engine):
    valid=WORD.pack(Q//2)+BLOCK.pack(*mass(K))+BLOCK.pack(*mass(1))
    update=struct.pack("<3Q",Q//2,K,1)
    n=0
    for entry,raw,length in (("emit",valid,2048),("update",update,8)):
        examples=[(raw[:-1],length),(raw,length-1),(raw,length+1),(raw+b"!",length)]
        for offset,limit in ((0,Q-1),(8,K),(2056 if entry=="emit" else 16,K)):
            for bad in (0,limit+1,(1<<64)-1):
                examples.append((raw[:offset]+WORD.pack(bad)+raw[offset+8:],length))
        if entry=="emit":
            examples+=[(raw[:-8]+WORD.pack(2),length),
                       (raw[:8]+WORD.pack(K-1)+raw[16:],length)]
        for trial,size in examples:
            code,out=engine.raw(entry,trial,size)
            need(code!=0 and out==b"\x6d"*size,"bad input or partial output")
            n+=1
    host=0
    def reject(fn):
        nonlocal host
        try:
            fn()
        except (ValueError,RuntimeError):
            host+=1
        else:
            raise AssertionError("bad host request accepted")
    for raw in (b"",bytes(6),bytes(7),bytearray([1]*6)):
        reject(lambda:BoundedMix.restore(raw))
    f=BoundedMix(engine)
    x=mass(1)
    reject(lambda:f.observe(1))
    for bad in (x[:-1],x+(1,),(0,)+x[1:],(True,)+x[1:],(1.0,)+x[1:]):
        reject(lambda:f.predict(x,bad))
    buf=list(x)
    f.predict(x,buf)
    buf[0]=K
    reject(f.snapshot)
    reject(lambda:f.predict(x,x))
    for bad in (-1,D,True,0.):
        reject(lambda:f.observe(bad))
    f.observe(0)
    need(f.posterior_q48()==(Q//2,)*2,"aliased external vector")
    reject(lambda:f.observe(0))
    return dict(native_no_partial_writes=n,host_rejected=host)


def cases(label, n, rng):
    x,y=mass(K),mass(1)
    def draw():
        cuts=sorted(rng.sample(range(1,Q),D-1))
        return tuple(a-b for a,b in zip(cuts+[Q],[0]+cuts))
    for t in range(n):
        if label=="coprime":
            yield x,mass(K-1),0
        elif label=="drift":
            yield (Q//D,)*D,x,0
        elif label=="flip":
            yield x,y,int(t>=3)
        elif label=="reversal":
            yield x,y,int(t>=n//2)
        elif label=="alternating":
            yield x,y,t%2
        elif label=="random":
            yield draw(),draw(),rng.randrange(D)
        elif label=="identical":
            a=draw()
            yield a,a,rng.randrange(D)
        else:
            raise ValueError(label)


def stream(label,n,rng,engine,exact_type):
    f=BoundedMix(engine)
    p=BoundedMix()
    oracle=exact_type()
    a=b=c=ca=cb=1
    h=sha256()
    peak=local=0.
    tv=changes=restores=0
    micros=[0,0,0]
    for t,(x,y,i) in enumerate(cases(label,n,rng),1):
        prior=f.posterior_q48()[0]
        start=perf_counter_ns()
        z=f.predict(x,y)
        f.observe(i)
        s1=perf_counter_ns()
        v=p.predict(x,y)
        p.observe(i)
        s2=perf_counter_ns()
        e=oracle.predict(x,y)
        oracle.observe(i)
        s3=perf_counter_ns()
        for j,delta in enumerate((s1-start,s2-s1,s3-s2)):
            micros[j]+=delta
        need(z==v and f.snapshot()==p.snapshot(),"portable/native disagreement")
        need(len(f.snapshot())==6 and f._pending is None,"state length")
        changes+=int(z!=e)
        tv=max(tv,emit_certificate(prior,x,y,z))
        post=f.posterior_q48()[0]
        if label=="drift" and t>=7:
            need(post==1 and z==(Q-510,)+(2,)*255,"absorbing rounding regime")
        local=max(local,update_certificate(prior,x[i],y[i],post))
        a*=x[i]
        b*=y[i]
        c*=z[i]
        need(oracle.posterior==(a,b),"exact posterior")
        # Independent test-only integers. Their length grows with t.
        ca*=x[i]*K*(L if t>1 else 1)
        cb*=y[i]*K*(L if t>1 else 1)
        need((c << (1+48*(2*t-1)))>=ca+cb,"prefix likelihood inequality")
        peak=max(peak,abs(post*(a+b)-Q*a)/(Q*(a+b)))
        h.update(BLOCK.pack(*z))
        h.update(f.snapshot())
        if t%127==0:
            f=BoundedMix.restore(f.snapshot(),engine)
            restores+=1
    need(oracle.check_prefix(),"exact certificate")
    need((a+b)*K**n*L**(n-1)==ca+cb,"prefix expansion")
    if label=="coprime":
        need(gcd(a,b)==1 and a.bit_length()==b.bit_length()==48*n,"worst storage")
    if label=="flip":
        need(peak>.99999999 and post==2,"posterior divergence")
    if label in ("reversal","alternating","identical"):
        need(a==b,"balanced evidence")
    if label=="identical":
        need(not changes and a==b==c,"idempotence")
    den=gcd(a,b)
    bound=regret_bound(n)
    trace=dict(prefixes=n, coordinates=n*D, snapshot_restores=restores,
          result_sha256=h.hexdigest(), exact_a_bits=a.bit_length(),
          exact_b_bits=b.bit_length(), exact_reduced_pair_bits=(a//den).bit_length()+(b//den).bit_length(),
          bounded_weight_bits=48, bounded_final_weight=post, differing_emitted_vectors=changes,
          largest_posterior_difference_vs_exact_approx=peak,
          largest_local_posterior_rounding_in_Q48_units=local,
          largest_local_forecast_tv_approx=dec(tv,2*Q*Q),
          final_regret_nats_approx=logratio(max(a,b),c), upper_nats_approx=dec(bound.numerator,bound.denominator),
          final_minus_exact_quantized_nats_approx=logratio(oracle.likelihoods[2],c))
    timing={k:round(v/(n*1000),3) for k,v in zip(("native_hia","portable","exact"),micros)}
    return trace,timing


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--timing", type=Path, help="Optional new timing file")
    args=ap.parse_args()
    need(sha256(EXACT.read_bytes()).hexdigest()==EXACT_PIN,"exact source pin")
    sys.path.insert(0,str(EXACT.parent))
    from mixcheck import BayesMix
    from hia import Native
    engine=Native()
    rng=random.Random(SEED)
    grid_report=grid(engine)
    negative=invalid(engine)
    traces={}
    timings={}
    for label,n in (("flip",5),("identical",64),("random",512),("alternating",512),
                    ("reversal",2048),("coprime",2048),("drift",2048)):
        traces[label],timings[label]=stream(label,n,rng,engine,BayesMix)
    if args.timing:
        with args.timing.open("x") as out:
            json.dump(dict(units="microseconds per predict+observe including Python adapter",
                           excludes="build, separate integer verification and check_prefix",
                           means=timings),out,indent=2,sort_keys=True)
            out.write("\n")
    print(json.dumps(dict(seed=SEED, exact_pin=EXACT_PIN, external_inputs=False,
          artifacts={k:sha256((HERE/k).read_bytes()).hexdigest()
                     for k in ("bounded.py","hia.py","bounded.hepta","test_bounded.py")},
          hia=engine.identity, grid=grid_report, negatives=negative, traces=traces,
          prefix_count=sum(t["prefixes"] for t in traces.values()), snapshot_bytes=6,
          pending_frame_bytes=4104, result_bytes=2048),indent=2,sort_keys=True))


if __name__=="__main__":
    main()
