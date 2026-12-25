"""Exhaustively compare all pairs of model endpoints, including interior breakpoints.
An independent arbitrary-precision check on the winning validation plan is included.
"""
from itertools import combinations
from mixtures import mixtures
from sweep import (Fraction, Path, SCALE, action, advantage, argparse, crossings, fit,
                   forward, json, load, np, settle, softmax, G, SCENARIOS)


def decisions_scalar(ids,a,b,mix):
    moves = [0]*120
    choices = dict(zip(ids, zip(a.tolist(),b.tolist())))
    u, d = mix.numerator, mix.denominator
    for start in range(0,120,4):
        r = 2
        for i in range(start,start+4):
            if r and i in choices:
                left,right = choices[i]
                score = [x*(d-u)+y*u for x,y in zip(left[r-1],right[r-1])]
                moves[i] = [0,1,-1][score.index(max(score))]
                r -= int(moves[i]!=0)
    return moves


def score_scalar(plan,pay):
    out = []
    for lag,fee in SCENARIOS:
        versions = []
        for day in range(3):
            known = lo = hi = missing = 0
            for start in range(day*40,(day+1)*40,4):
                low = high = 0
                for i in reversed(range(start,start+4)):
                    v = 0.
                    if plan[i]:
                        gross,cost = pay[i,lag]
                        v = plan[i]*gross-cost-fee
                    if not np.isfinite(v):
                        low,high = -4.,4.
                        missing += 1
                        continue
                    known += v
                    low = min(4,max(-4,v+G*low))
                    high = min(4,max(-4,v+G*high))
                lo += low
                hi += high
            versions.append([known,lo,hi,missing])
        out.append(versions)
    return out


def anchors(m, probs, block):
    mask = m['ids']//120==block
    return (m['ids'][mask]%120,
            {k:np.rint(advantage(m,p[mask],mask)*SCALE).astype(np.int64) for k,p in probs.items()},
            m['pay'][block*120:block*120+120])


def stage(m, probs, block):
    ids, endpoints, pay = anchors(m,probs,block)
    plans = {}
    total = per_edge = 0
    for l,r in combinations(endpoints,2):
        a,b = endpoints[l],endpoints[r]
        cuts = crossings(a,b)
        paths = action(ids,a,b,cuts)
        total += len(paths)
        keys = set()
        for u,p in zip(cuts,paths):
            key = p.tobytes()
            plans.setdefault(key,(l,r,u))
            keys.add(key)
        per_edge += len(keys)
    result = dict(edges=len(endpoints)*(len(endpoints)-1)//2,point_count=total,
                  per_edge_unique_sum=per_edge,globally_distinct=len(plans))
    scores=[]
    for start in range(0,len(plans),2048):
        batch = list(plans)[start:start+2048]
        paths = np.frombuffer(b''.join(batch),dtype=np.int8).reshape(-1,120)
        scores.append(settle(paths,pay))
    z = np.concatenate(scores)
    summed = z.sum(2)
    complete = (summed[:,:,3]==0).all(1)
    cash = summed[:,:,0].min(1)
    ndu = summed[:,:,1].min(1)
    robust = complete & (cash>0) & (ndu>0)
    any2 = robust & (z[:,:,:,:2]>0).all((1,2,3))
    result.update(complete=int(complete.sum()),robust=int(robust.sum()),robust_every_day=int(any2.sum()),
                  positive_cash=int((complete&(cash>0)).sum()),positive_ndu=int((complete&(ndu>0)).sum()))
    if complete.any():
        labels = list(plans.values())
        result['randomized'] = mixtures(z[complete], [labels[i] for i in np.flatnonzero(complete)])
        result.update(max_min_cash=float(cash[complete].max()),max_min_ndu=float(ndu[complete].max()))
    if not robust.any():
        return result, None
    i = max(np.flatnonzero(robust),key=lambda j:(ndu[j],cash[j]))
    left,right,u = list(plans.values())[i]
    result['best'] = dict(left=left,right=right,mix=str(u),worst_cash=cash[i],worst_ndu=ndu[i])
    plan = decisions_scalar(ids,endpoints[left],endpoints[right],u)
    assert np.asarray(plan,dtype=np.int8).tobytes()==list(plans)[i]
    np.testing.assert_allclose(z[i],score_scalar(plan,pay),atol=1e-11,rtol=0)
    return result,(left,right,u)


def check():
    rng = np.random.default_rng(1421)
    count = 0
    for _ in range(12):
        ids = np.sort(rng.choice(120,30,replace=False))
        a,b = rng.integers(-40,41,size=(2,len(ids),2,3))
        a[:,:,0] = b[:,:,0] = 0
        c = crossings(a,b)
        # Cross-check completeness against direct grid queries.
        tests = c + [Fraction(i,109) for i in range(110)]
        moves = action(ids,a,b,tests)
        seen = {p.tobytes() for p in moves[:len(c)]}
        for x,p in zip(tests,moves):
            assert p.tolist()==decisions_scalar(ids,a,b,x) and p.tobytes() in seen
            count += 1
        pay = rng.normal(size=(120,3,2))
        pay[1::5] = np.nan
        np.testing.assert_allclose(settle(moves[:3],pay),
            [score_scalar(plan,pay) for plan in moves[:3]],atol=1e-11,rtol=0)
    return count


def main(path,out):
    result = dict(scalar_grid_checks=check())
    m = load(path)
    prior, models = fit(m)
    probs = {k:softmax(forward(m,im),axis=1) for k,(im,_) in models.items()}
    probs['prior'] = np.broadcast_to(prior,m['z'].shape)
    result['C'], selected = stage(m,probs,1)
    if selected:
        left,right,u = selected
        ids,endpoints,pay = anchors(m,probs,2)
        plan = decisions_scalar(ids,endpoints[left],endpoints[right],u)
        z = np.array(score_scalar(plan,pay)).sum(1)
        result['F'] = dict(calls=plan.count(1),puts=plan.count(-1),worst_cash_known=z[:,0].min(),
              worst_ndu=z[:,1].min(),nominal=z[5].tolist(),max_holes=int(z[:,3].max()),
              passes=int(np.sum((z[:,3]==0)&(z[:,0]>0)&(z[:,1]>0))))
    # Repeat the C mixture unchanged on F, without conditioning on future payment availability.
    for kind,d in result['C'].get('randomized',{}).items():
        ids,endpoints,pay = anchors(m,probs,2)
        weighted = np.zeros((12,3,4))
        holes = 0
        for row in d['support']:
            plan = decisions_scalar(ids,endpoints[row['left']],endpoints[row['right']],Fraction(row['mix']))
            z = np.array(score_scalar(plan,pay))
            weighted += float(Fraction(row['probability']))*z
            holes += int(z[:,:,3].max()>0)
        result['F_'+kind] = dict(support_with_holes=holes, worst_ndu=weighted.sum(1)[:,1].min(),
            worst_cash_known=weighted.sum(1)[:,0].min(),nominal=weighted.sum(1)[5].tolist())
    result['F_oracle'],_ = stage(m,probs,2)
    out.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('path',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    main(args.path,args.out)
