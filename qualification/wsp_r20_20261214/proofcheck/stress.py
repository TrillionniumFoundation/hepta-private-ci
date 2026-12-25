"""Seeded exact event trees, signed rounding and failure checks. No archive needed."""
import json
import random
from math import ceil
from tree import clip, HERE, UNIT, Q, adversary, np, robust_values, tree
from witness import compiler, convert, run


def random_law(rng):
    # Include repeated events, rational nondyadic amounts and saturation ties.
    grid = [Q(j,17) for j in range(-9,10)] + [Q(j,4) for j in (-32,-31,-30,30,31,32)]
    grid += [Q(j,3*UNIT) for j in range(-7,8)]
    rows = []
    for _ in range(4):
        for s in range(9):
            row = []
            for _ in range(rng.randint(1,3)):
                if row and rng.randrange(3)==0:
                    row.append(row[0])
                else:
                    r,p = (rng.choice(grid),rng.choice(grid)) if s else (Q(0),Q(0))
                    row.append((rng.randrange(3),r,p))
            rows.append(row)
    return rows


def check_bad_calls(f, inputs):
    ptr,states,pay = inputs
    bad_ptr = ptr.copy()
    bad_ptr[1] = 0
    wrong = states.copy()
    wrong[-1] = 9
    large = pay.copy()
    large[0,0] = 8*UNIT+1
    out = np.zeros((4,9,3,3), dtype=np.int64)
    tests = [(0,4,0,*inputs,out), (4,6,0,*inputs,out), (4,4,10001,*inputs,out),
             (4,4,-1,*inputs,out), (4,4,1,bad_ptr,states,pay,out),
             (4,4,1,ptr,wrong,pay,out), (4,4,1,ptr,states,large,out),
             (4,4,1,*inputs,out[:-1]), (4,4,1,ptr,states[:-1],pay,out),
             (4,4,1,ptr,states,pay[:-1],out), (4,4,0.5,*inputs,out)]
    for args in tests:
        try:
            f(*args)
        except (TypeError,ValueError):
            continue
        raise AssertionError("unvalidated argument")
    return len(tests)


def check_primary():
    valid = [(np.array([1]),np.zeros((1,2))) for _ in range(36)]
    broken = [(np.array([1.5]),np.zeros((1,2))) for _ in range(36)]
    rejected = ((broken,2,0),(valid,6,0),(valid,2,-1),(valid,2,10001))
    def should_not_reach(*args):
        raise RuntimeError("invalid input passed the validation layer")
    for events,n,eps in rejected:
        try:
            adversary.check(should_not_reach,events,n,eps)
        except (ValueError,AssertionError):
            continue
        raise AssertionError("invalid input accepted")
    return len(rejected)


def endpoints():
    # Include degenerate and disjoint intervals. Between consecutive breakpoints
    # the inequalities are affine, so check each breakpoint plus both extremes.
    pairs = [(a,d) for a in range(-4,5) for d in range(a,5)]
    points = 0
    for a,d in pairs:
        for u,v in pairs:
            p,q = max(a,u), min(d,v)
            for x in sorted({-4,4,a,d,u,v}):
                y = clip(x,u,v)
                low = a if y<=p else a + Q((y-p)*(q-a),v-p)
                high = d if y>=q else p + Q((y-u)*(d-p),q-u)
                old_low = max(a,y-max(0,u-a,v-d))
                old_high = min(d,y+max(0,a-u,d-v))
                assert old_low <= low <= clip(x,a,d) <= high <= old_high
                points += 1
    return points


def main():
    seed = 20261214
    rng = random.Random(seed)
    lower, upper, primary = compiler(True), compiler(), adversary.build()
    tighter_lo, tighter_hi = compiler(True,True), compiler(False,True)
    narrow_lo, narrow_hi = compiler(True,right=2), compiler(False,right=2)
    thin = adversary.build("thin")
    failures = check_bad_calls(upper,convert(random_law(rng)))
    trials = checked = cross = strict_lo = strict_hi = 0
    for n in (2,4,8,16):
        for eps in (0,1,144,149,1500,5000,9999,10000):
            spec = random_law(rng)
            ptr, states, down = convert(spec)
            up = np.array([[ceil(r*UNIT) for r in event[1:]]
                           for row in spec for event in row], dtype=np.int64)
            T = rng.choice((2,3,4))
            y = run(lower,(ptr,states,down),eps,n,T)
            z = run(upper,(ptr,states,up),eps,n,T)
            yl = run(tighter_lo,(ptr,states,down),eps,n,T)
            zh = run(tighter_hi,(ptr,states,up),eps,n,T)
            assert (y<=yl).all() and (yl<=zh).all() and (zh<=z).all()
            strict_lo += int((y<yl).sum())
            strict_hi += int((zh<z).sum())
            yn = run(narrow_lo,(ptr,states,down),100*eps,n,T)
            zn = run(narrow_hi,(ptr,states,up),100*eps,n,T)
            relaxed = robust_values(thin,spec,T,n,100*eps)
            baseline = robust_values(primary,spec,T,n,eps)
            mask = baseline>=-4*UNIT
            assert np.array_equal(z[mask],baseline[mask])
            cross += int(mask.sum())
            for t in range(T):
                for s in range(3):
                    for b in range(3):
                        exact = tree(spec,T,Q(eps,10000),t,s,b,(-4,4))
                        for a,x in enumerate(exact):
                            assert int(yl[t,s,b,a]) <= UNIT*x <= int(zh[t,s,b,a])
                            assert int(yn[t,s,b,a]) <= UNIT*x <= int(zn[t,s,b,a])
                            assert UNIT*x <= int(relaxed[t,s,b,a])
                            checked += 1
            trials += 1
    result = dict(seed=seed,trees=trials,exact_pairs=checked,matched_upper=cross,invalid_calls=failures,
                  primary_guards=check_primary(),thin_actions=checked,sparse_pairs=checked,affine_points=endpoints(),tighter_lower=strict_lo,tighter_upper=strict_hi)
    print(result)
    (HERE/"stress.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__ == "__main__":
    main()
