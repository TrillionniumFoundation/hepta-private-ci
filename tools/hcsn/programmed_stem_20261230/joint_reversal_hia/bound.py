"""Bound every approximate posterior against the exact pair and re-execute all fallback rows."""
from contextlib import ExitStack
from pathlib import Path
import sys
import json
import resource
import time
import os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from premise import D, MASK, check, sha, panels, packet, np, LIMBS, validate
from native_pst import build
from oracle import join
from reader import reader, protect, choose
from projection import program

PRECISIONS = (20,24,52)


def inspect_model(bits, local, sides):
    mantissa = local[:,:16].reshape(len(local),4,4)
    u,v,a,b = mantissa.transpose(2,0,1)
    q = 1<<bits
    check(np.min(u)>0 and np.min(v)>0)
    check(np.all((u[:,0]>=q//2)&(v[:,0]>=q//2)&(u[:,0]<q)&(v[:,0]<q)))
    check(np.all(a[:,1:]==b[:,1:]))
    dynamic = u[:,1:]+v[:,1:]
    check(dynamic.min()>=q-1 and dynamic.max()<2*q)
    top = np.maximum(a,b).max(axis=1,keepdims=True)
    aligned = np.stack((u>>np.minimum(top-a,63),v>>np.minimum(top-b,63)),axis=2)
    check(np.array_equal(aligned.reshape(len(local),8),local[:,16:24]))
    total = aligned.sum(axis=(1,2))
    check(total.min()>=q//2 and np.array_equal(total,local[:,27]))
    check(np.array_equal(32*aligned[:,0].sum(1),local[:,24]))
    check(np.array_equal(17*total,local[:,25]))
    best = (0,1,0)
    for i, ((left,right),(p,r,gate,s)) in enumerate(zip(sides,local[:,24:28].tolist())):
        # Exact posterior = 17 L / (32 R). Here L = 32 times the static sum.
        num = 17*abs(p*right-left*r)
        den = 32*r*right
        check((num<<(bits-17)) < den, "posterior bound")
        check(gate==int((abs(p-r)<<(bits-17)) <= 32*s), "closed gate")
        if num*best[1] > den*best[0]:
            best = num,den,i
    return dict(max_abs_mass=best[0]/best[1], maximum_index=best[2],
                max_numerator=str(best[0]),max_denominator=str(best[1]))


def compare(x,bits,exact,approx,target,sides):
    raw = protect(x,approx,exact)
    check(np.array_equal(raw["trace"],target),"protected votes")
    local,route = raw["approximate"],raw["redirect"]
    stat_bad = local[:,29]!=target[:,1]
    vote_bad = local[:,28]!=target[:,0]
    check(not np.any((stat_bad|vote_bad)&~route))
    failures = np.flatnonzero(stat_bad|vote_bad)
    first = None
    if len(failures):
        i = int(failures[0])
        first = dict(index=i, exact=target[i,:2].tolist(), raw=local[i,28:30].tolist(),
                     raw_sides=local[i,24:26].tolist(),redirect=bool(route[i]))
    return dict(errors=inspect_model(bits, local, sides), threshold=2.**(17-bits),
                static_changed=int(stat_bad.sum()), vote_changed=int(vote_bad.sum()),
                fallback=int(route.sum()), protected_disagree=0, first=first,
                raw=sha(local.tobytes()), protected=sha(raw["candidate"].tobytes()))


def main():
    check(all(os.environ.get(k)=="1" for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS")))
    payload = packet()
    old = (D/"EXACT.json").read_bytes()
    signed = json.loads(old)
    result = dict(original=sha(old), packet=sha(payload), rows=[])
    with ExitStack() as stack:
        exact,receipt = stack.enter_context(build(payload))
        check(receipt==signed["receipt"])
        fast = {q:stack.enter_context(build(payload,q)) for q in PRECISIONS}
        result["receipts"] = {str(k):v[1] for k,v in fast.items()}
        for i,name,x in panels():
            start = time.monotonic()
            # Recover the actual exact HIA states again, never source them from a prediction file.
            words = exact(x)
            expect = signed["rows"][i+1]
            check(sha(words.tobytes())==expect["raw"] and sha(x.tobytes())==expect["symbols"])
            target = words[:,10*LIMBS:]
            pair = words[:,8*LIMBS:10*LIMBS].reshape(len(x),2,LIMBS)
            sides = [(join(u.tolist()),join(v.tolist())) for u,v in pair]
            cases = {}
            for bits,(call,_) in fast.items():
                one = compare(x,bits,exact,call,target,sides)
                check(one["protected"]==expect["vote"])
                cases[str(bits)] = one
            result["rows"].append(dict(panel=i,name=name,rows=len(x),cases=cases))
            print(i,name,round(time.monotonic()-start,2),
                  [(r["static_changed"],r["vote_changed"],r["fallback"]) for r in cases.values()],flush=True)
            del words,pair,sides,target
    # Exercise each public context with a real subset, including shapes, dtype and lifecycle.
    result["rejected"] = 0
    prefix = next(panels())[2]
    for bits in (None,*PRECISIONS):
        with reader(payload,bits=bits) as run:
            output = run(prefix)
            check(sha(output["candidate"].tobytes())==signed["rows"][0]["vote"])
            for invalid in (prefix[:0],prefix[:2]*0,prefix[:2].astype(float),prefix[0]):
                try:
                    run(invalid)
                except ValueError:
                    result["rejected"] += 1
        try:
            run(prefix)
        except ValueError:
            result["rejected"] += 1
    check(result["rejected"]==20)
    raw = (json.dumps(result,sort_keys=True,indent=1,allow_nan=False)+"\n").encode()
    for name,blob in (("PST4_Q52.hia",program(52).encode()),("BOUNDS.json",raw)):
        path = D/name
        if sys.argv[1:]==["--write"]:
            with path.open("xb") as f:
                f.write(blob)
        else:
            check(not sys.argv[1:] and path.read_bytes()==blob)
        print(name,len(blob),sha(blob),flush=True)
    print("peak KiB",resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,flush=True)


if __name__=="__main__":
    main()
