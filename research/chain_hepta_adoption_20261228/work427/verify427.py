"""Verify the analytic scalar coefficients and the independent HRQ1 rate role."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import accumulate
from pathlib import Path
import json
import random

N, M, S = 151, 2**48, 2**102
PIN = "4c94173f191d7e971f1b73a29e30625563e37d5411c7adb1a9b949beec92c63a"


def check(ok, step):
    if not ok:
        raise ValueError(step)


def sha(b):
    return sha256(b).hexdigest()


def be(x,n):
    return x.to_bytes(n, "big")


def rationals(field):
    words = bytes.fromhex(field)
    check(len(words)==8*N, "binary64 count")
    out=[]
    for k in range(0,len(words),8):
        e,m = divmod(int.from_bytes(words[k:k+8],"big"), 2**52)
        check(0 < e < 2047, "positive finite normal binary64")
        out.append((2**52+m)*F(2)**(e-1075))
    return out


def nearest(n,d):
    q,r=divmod(abs(n),d)
    q += int(2*r>d or (2*r==d and q%2))
    return -q if n<0 else q


def exact_weights(w,d):
    # All binary64 inputs have a common denominator which is a power of two.
    den=max(x.denominator for x in w)
    a=[int(x*den) for x in w]
    check(all(F(v,den)==x for v,x in zip(a,w)), "common grid")
    total=sum(a)
    q,r=map(list,zip(*(divmod(M*v,total) for v in a)))
    missing=M-sum(q)
    order=sorted(range(N),key=lambda i:(-r[i],i))
    check(0<=missing<N and N*10**12<M<=2*N*10**12, "apportionment and minimum precision")
    for i in order[:missing]:
        q[i]+=1
    check(min(q)>0 and sum(q)==M and all(abs(x*total-M*v)<total for x,v in zip(q,a)), "weights")
    body=b"".join(be(x,6) for x in q)
    check(sha(body)==d["q48_u48be_sha256"], "ordered q48 matches reported integers")
    error=[F(x,M)-y for x,y in zip(q,w)]
    l1=sum(map(abs,error))
    bound=F(N,M)+abs(sum(w)-1)
    check(l1<=bound<F(1,10**12),"absolute budget")
    check(d["metadata"]==dict(input_exact_mass=str(sum(w)),exact_l1_distance=str(l1),
          exact_l1_bound=str(bound),minimum_integer_weight=min(q),fraction_bits=48,integer_mass=sum(q)),
          "upstream exact ratios")
    return q, list(accumulate(error)), dict(
        count=N,total=sum(q),min=min(q),max=max(q),increments=missing,distinct_remainders=len(set(r)),
        first_unselected_remainder_gap=str(F(r[order[missing-1]]-r[order[missing]],total)),
        reported_order_digest=sha(body),test_bytes=len(body),metadata=d["metadata"])


def aggregate(q):
    cap=2**64
    cases=[[0]*N,[cap]*N,[-cap]*N,[(-1)**i*cap for i in range(N)]]
    cases.extend([int(i==j)*cap for i in range(N)] for j in range(N))
    rng=random.Random(2026122903)
    cases.extend([rng.randint(-cap,cap) for i in range(N)] for _ in range(16))
    check(len(cases)==171,"case count")
    peak=0
    for row in cases:
        check(len(row)==N and max(map(abs,row))<=cap, "signed state")
        numer=sum(v*x for v,x in zip(q,row))
        oracle=round(sum(F(v,M)*x for v,x in zip(q,row)))
        check(abs(oracle)<=cap and oracle==nearest(numer,M),"signed aggregate")
        peak=max(peak,abs(numer))
    check(peak==cap*M, "endpoints")
    # Force exact ties through the first odd coordinate, all others zero.
    check(q[0]%2==1, "odd weight")
    for k in range(-6,6):
        x=(2*k+1)*(M//2)
        v=q[0]*x
        check(abs(x)<=cap and v%M==M//2 and nearest(v,M)==round(F(v,M)) and
              nearest(v,M)%2==0, "signed aggregate tie")
    return dict(positive_cases=len(cases), constructed_signed_ties=12, max_abs_accumulator=peak,
                max_abs_rounded_output=cap, direct_q72_bound=(2**75)*M)


def hrq(raw,meta):
    # Construct the exact unsigned residuals and the pinned segment layout.
    n=len(raw)
    check(n==meta["width"] and all(0<=x<2**128 for x in raw),"rate layout")
    ctx=b"".join(sha256(k).digest() for k in [b"head",b"normalizer",b"weights"])+be(1,8)
    entries=b"".join(be(v,16) for v in raw)
    conf=sha256(b"hepta.cell.anchored-trace.hte5.q102.q102.q48.config.v1"+
                ctx+be(n,8)+entries).digest()
    check(sha(entries)==meta["raw_sha256"] and conf.hex()==meta["config_sha256"], "rate identity")
    body=b"HRQ1"+bytes([5,n-1])+ctx+conf
    residual=[]
    for j,x in enumerate(raw):
        estimate=raw[j-1] if j else 0
        if j>=2 and raw[j-2]:
            estimate=min(2**128-1, raw[j-1]**2//raw[j-2])
        z=x-estimate
        residual.append(2*abs(z)-int(z<0))
    i=0
    for length in meta["groups"]:
        block=residual[i:i+length]
        width=max(block).bit_length()
        word=sum(x<<(j*width) for j,x in enumerate(reversed(block)))
        body+=bytes([length-1,width])+be(word,(length*width+7)//8)
        i+=length
    check(i==n and len(body)==meta["sidecar"] and sha(body)==meta["sidecar_sha256"],"frozen HRQ1")
    check(meta["checkpoint"]==317+26*n,"HTE5 dimensions")
    return dict(width=n, rate_table_bytes=len(entries), rate_table_sha256=sha(entries),
                hrq_bytes=len(body), hrq_sha256=sha(body), config=conf.hex(),
                demonstration_weight_header=body[70:102].hex(), frozen_zero_tail=n-N,
                hypothetical_bytes_checkpoint_hrq_pin_q48=meta["checkpoint"]+len(body)+32+6*N)


def kernel(w, r, q, prefix, u):
    check(all(b>a>0 for a,b in zip(r,r[1:])) and all(b>a>0 for a,b in zip(u,u[1:])),
          "positive ordered rates")
    c=max(map(abs,prefix))
    # Nonnegative unit bounded decreasing test functions, then exp(-rate*t).
    check(prefix[-1]==1-sum(w),"prefix total")
    check(c==max(abs(sum(F(a,M)-b for a,b in zip(q[:i],w[:i])))
                 for i in range(1,N+1)), "step functions")
    denom=2**100
    estimates=[]
    for a,b,v in zip(r,u,q):
        h=F(b,S)
        check(abs(h-a)<=F(1,2*S) and b==round(a*S), "rate nearest")
        val=F(v,M)*abs(a-h)/min(a,h)
        estimates.append(-(-val*denom//1))
    drift=F(sum(estimates),denom)
    check(c+drift < F(8026,10**18), "uniform analytic bound")
    return dict(min_prefix=str(min(prefix)),max_prefix=str(max(prefix)),weight_only=str(c),
                rate_rounding=str(drift),combined=str(c+drift),strictly_below="8.026e-15",
                maximal_absolute_prefix_length=1+list(map(abs,prefix)).index(c))


def main():
    b=Path(__file__).with_name("inputs427.json").read_bytes()
    check(sha(b)==PIN,"numeric projection")
    d=json.loads(b)
    w=rationals(d["final_bits"])
    r=[x/10**6 for x in rationals(d["rate_bits"])]
    old=d["earlier"]
    check(sha(bytes.fromhex(d["rate_bits"]))==old["rate_sha256"] and
          sha(bytes.fromhex(d["final_bits"]))!=old["weight_sha256"],"separate rate and weight roles")
    q,prefix,stats=exact_weights(w,d)
    u=[nearest(v.numerator*S,v.denominator) for v in r]
    replay={tag:hrq(u+[0]*(v["width"]-N),v) for tag,v in d["hrq"].items()}
    check(all(x["demonstration_weight_header"]==sha(b"weights")!=stats["reported_order_digest"]
              for x in replay.values()), "test context")
    check(replay["owner256"]["hrq_sha256"]==d["pins"]["work396/owner396.hrq"] and
          sha(bytes.fromhex(replay["owner256"]["config"]))==d["pins"]["work396/owner396.pin"],
          "historical imports")
    cold=d["cold_checkpoints"]
    check(len(set(cold["control"]))==4 and cold["control"]==cold["resumed"] and
          cold["control"][:2]==cold["cold"], "historical checkpoint records")
    agg=aggregate(q)
    check(agg["max_abs_accumulator"]==d["reports"]["max_abs_accumulator"],"historical bound")
    print(json.dumps(dict(projection=PIN,static_source_records=len(d["sources"]),q48=stats,
          signed_Q61=agg, kernel_uniform_absolute_bounds=kernel(w,r,q,prefix,u),
          hrq1=replay, previous_spectrum_source_comparison=old, historical_cold_matches=4,
          archived_not_rerun=d["reports"], native_new_weight_import_established=False),
          sort_keys=True,indent=2))


if __name__=="__main__":
    main()
