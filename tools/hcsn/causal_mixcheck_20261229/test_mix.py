"""Deterministic synthetic tests. No corpora, weights, network or third-party modules."""
from decimal import Decimal, localcontext
from fractions import Fraction
from functools import cmp_to_key
from hashlib import sha256
from itertools import combinations, product
import json
import math
from pathlib import Path
import random
import sys

import mixcheck as mc
from mixcheck import Q, D, K, BayesMix, from_f64, regret_bound, certify_step

SEED = 2026122901
HERE = Path(__file__).resolve().parent


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def decimal(x):
    with localcontext() as context:
        context.prec = 48
        return str(Decimal(x.numerator) / Decimal(x.denominator))


def all_simplex(units, size):
    for c in combinations(range(1, units), size - 1):
        yield tuple(y-x for x,y in zip((0,)+c, c+(units,)))


def exhaustive():
    trials = alternatives = 0
    for d in range(2, 5):
        for units in range(d, 9):
            possible = list(all_simplex(units,d))
            for x,y in product(possible, repeat=2):
                for a,b in ((1,1),(1,7),(7,1),(3,4),(4,3)):
                    m = [a*i+b*j for i,j in zip(x,y)]
                    z = mc._allocate(m, units)
                    require(z in possible, "simplex")
                    k = units-d+1
                    require(all(i*sum(m) >= k*j for i,j in zip(z,m)), "toy retention")
                    worst = min(range(d),key=lambda i: Fraction(z[i], m[i]))
                    for other in possible:
                        require(not all(other[i]*m[worst] > z[worst]*m[i] for i in range(d)),
                                "strictly better allocation exists")
                    trials += 1
                    alternatives += len(possible)
    return dict(simplex_instances=trials, allocations_checked=alternatives)


def reference(a, b, x, y):
    # No surrogate, heap, floating point, or shared allocation implementation.
    m = [a*i+b*j for i,j in zip(x,y)]
    total = (a+b)*Q
    counts = [-((-K*value)//total) for value in m]
    # Only units up to ceil(real target) can possibly be selected.
    pool = [(k,i) for i,value in enumerate(m)
            for k in range(counts[i],-((-value)//(a+b)))]
    def compare(left,right):
        c,i = left
        d,j = right
        return (c*m[j]-d*m[i]) or (i-j)
    pool.sort(key=cmp_to_key(compare))
    for _,i in pool[:Q-sum(counts)]:
        counts[i] += 1
    return tuple(counts)


def random_vector(rng):
    cuts = sorted(rng.sample(range(1,Q),D-1))
    return tuple(i-j for i,j in zip(cuts+[Q],[0]+cuts))


def spike(i):
    return tuple(K if i == j else 1 for j in range(D))


def boundaries(rng):
    # Exact low-denominator ties and both sides, including 0 and 1.
    tests = comparisons = 0
    for denom in (1,2,3,5,Q-255,Q-1,Q,Q*Q-1,Q*Q):
        for num in sorted({0,1,denom//2,denom-1,denom}):
            for shift in (204, 1024, 10001):
                for direction in (-1, 0, 1):
                    a = (num << shift) + direction
                    b = (denom << shift) - a
                    if min(a,b) <= 0:
                        continue
                    u,v = mc._representative(a,b)
                    expected = a*denom-(a+b)*num
                    got = u*denom-(u+v)*num
                    require(min(u,v)>0 and (expected*got>0 or got==expected==0), "tie")
                    x,y = spike(0),spike(255)
                    if tests % 2:
                        x,y = random_vector(rng), random_vector(rng)
                    z = mc._forecast(a,b,x,y)
                    require(z == reference(a,b,x,y), "exact threshold ordering")
                    certify_step(a,b,x,y,z)
                    tests += 1
                    comparisons += D
    return dict(tie_and_near_tie_vectors=tests, exact_coordinates=comparisons)


def tight():
    f = BayesMix()
    first = (255,Q-509)+(1,)*254
    second = (Q-510,256)+(1,)*254
    f.predict(first,second)
    f.observe(0)
    f.check_prefix()
    require(f.posterior == (255,Q-510), "reachable extremal posterior")
    x,y = (2,)*255+(Q-510,), (1,)*255+(Q-255,)
    z = f.predict(x,y)
    w,needed = certify_step(*f.posterior,x,y,z)
    a,b = f.posterior
    require(z[w]*Q*(a+b) == K*(a*x[w]+b*y[w]) and needed>Q, "sharp retention")
    f.observe(w)
    f.check_prefix()
    return dict(posterior_numerators=[a,b], worst_index=w,
                minimum_strict_improvement_units=needed, available_units=Q,
                exact_worst_retained_ratio=[K,Q])


def trajectories(rng):
    results = {}
    uniform = (Q//D,)*D
    for label, n in (("identical",32), ("permuted",96), ("random",192),
                     ("alternating",256), ("reversal",1024), ("tiny_masses",96)):
        f = BayesMix()
        require(f.check_prefix(), "empty")
        a=b=c=1
        peak = (1,1)
        h = sha256()
        for t in range(n):
            if label == "reversal":
                x,y = spike(0),spike(1)
                obs = int(t >= n//2)
            elif label == "alternating":
                x,y = spike(0),spike(1)
                obs = t%2
            elif label == "tiny_masses":
                x,y = uniform,spike(t)
                obs = (t+1)%D
            elif label == "identical":
                x=y=random_vector(rng)
                obs = rng.randrange(D)
            else:
                x = random_vector(rng)
                y = random_vector(rng) if label=="random" else x[::-1]
                obs = rng.randrange(D)
            z = f.predict(x,y)
            require(z == reference(a,b,x,y), label+" full posterior")
            require(z == mc._forecast(b,a,y,x), label+" symmetry")
            require(x!=y or z==x, "identical inputs")
            certify_step(a,b,x,y,z)
            require(f.posterior == (a,b), "predict changed posterior")
            h.update(b"".join(i.to_bytes(6,"big") for i in z))
            f.observe(obs)
            a,b,c = a*x[obs],b*y[obs],c*z[obs]
            require(f.likelihoods == (a,b,c) and f.length==t+1, "posterior")
            require(f.check_prefix(), "joint bound")
            # Separate checks against the stronger expert at this prefix.
            require(2*pow(Q,t+1)*c >= pow(K,t+1)*max(a,b), "comparator bound")
            if max(a,b)*peak[1] > peak[0]*c:
                peak=(max(a,b),c)
        if label in ("alternating","reversal","identical"):
            require(a==b and f.posterior_q48()==(Q//2,Q//2), "no underflow lock-in")
        with localcontext() as ctx:
            ctx.prec=50
            observed = Decimal(peak[0]).ln()-Decimal(peak[1]).ln()
        results[label] = dict(prefixes=n, exact_coordinates=D*n, output_sha256=h.hexdigest(),
            max_nonnegative_regret_nats_approx=str(observed), bound_nats_approx=decimal(regret_bound(n)),
            largest_final_likelihood_bit_length=max(a,b,c).bit_length())
    return results


def conversion(rng):
    smallest = math.ldexp(1.,-1074)
    largest = sys.float_info.max
    raw = [[smallest]*D, [largest]*D, [smallest]*(D-1)+[largest], [0.25]*D]
    raw += [[math.ldexp(1+rng.random(), -rng.randrange(1000)) for _ in range(D)]
            for _ in range(44)]
    f = BayesMix()
    p,r = Fraction(1),Fraction(1)
    for t in range(len(raw)//2):
        candidates=[]
        obs=(251*t+3)%D
        for j in (0,1):
            source=raw[2*t+j]
            numbers=[Fraction.from_float(v) for v in source]
            mass=sum(numbers)
            z=from_f64(source)
            require(sum(z)==Q and min(z)>0, "conversion")
            require(all(v*mass >= K*w for v,w in zip(z,numbers)), "conversion retention")
            if j: r *= numbers[obs]/mass
            else: p *= numbers[obs]/mass
            candidates.append(z)
        f.predict(*candidates)
        f.observe(obs)
        f.check_prefix()
        n=t+1
        require(2*f.likelihoods[2]*Q**n >= K**(2*n)*(p+r), "double rounding bound")
    return dict(binary64_vectors=len(raw), coordinates=len(raw)*D,
                raw_normalized_prefixes=f.length, smallest_subnormal=True, largest_finite=True)


def negative():
    f=BayesMix()
    valid=spike(0)
    cases=0
    def reject(call):
        nonlocal cases
        before=f.likelihoods, f.length
        try:
            call()
        except (ValueError,RuntimeError,ArithmeticError):
            require(before==(f.likelihoods,f.length),"failure mutated products")
            cases+=1
        else:
            raise AssertionError("unexpected acceptance")
    reject(lambda:f.observe(0))
    for v in (valid[:-1], valid+(1,), (K-1,)+valid[1:], (0,)+valid[1:],
              (Q,)+valid[1:], (K,True)+valid[2:], (float(K),)+valid[1:]):
        reject(lambda:f.predict(valid,v))
    for value in (0.,-1.,math.nan,math.inf,-math.inf,True,"1"):
        reject(lambda:from_f64([value]+[1.]*(D-1)))
    z=f.predict(valid,valid)
    reject(lambda:f.predict(valid,valid))
    reject(f.check_prefix)
    for i in (-1,256,False,0.0):
        reject(lambda:f.observe(i))
    f.observe(0)
    reject(lambda:f.observe(0))
    reject(lambda:certify_step(1,1,valid,valid,z[::-1]))
    # The first bound still holds, but an inferior allocation is detected.
    reject(lambda:certify_step(1,1,valid,valid,(K-1,2)+(1,)*254))
    reject(lambda:regret_bound(-1))
    f._out=1
    reject(f.check_prefix)
    return cases


def bounds():
    require(regret_bound(0) == 0, "empty upper bound")
    with localcontext() as ctx:
        ctx.prec = 80
        true_ln2 = Decimal(2).ln()
        increment = (Decimal(Q)/Decimal(K)).ln()
        for n in (1,2,10**6,10**18):
            for doubled in (False,True):
                b = regret_bound(n,converted_f64=doubled)
                exact = true_ln2 + (2 if doubled else 1)*n*increment
                require(Decimal(b.numerator)/Decimal(b.denominator) >= exact, "rational upper")
    return 8


def main():
    rng=random.Random(SEED)
    results=dict(seed=SEED, upper_bound_checks=bounds(), files={name:sha256((HERE/name).read_bytes()).hexdigest()
                    for name in ("mixcheck.py","test_mix.py")},
                 quantization=[K,Q], overhead_upper_per_byte_nats_approx=decimal(Fraction(255,K)),
                 tight=tight(), malformed_rejected=negative(), exhaustive=exhaustive(),
                 thresholds=boundaries(rng), conversion=conversion(rng), streams=trajectories(rng),
                 nats_upper_1M_approx=decimal(regret_bound(10**6)),
                 normalized_f64_nats_upper_1M_approx=decimal(regret_bound(10**6,converted_f64=True)),
                 external_data=False, real_models=False)
    print(json.dumps(results,indent=2,sort_keys=True))


if __name__ == "__main__":
    main()
