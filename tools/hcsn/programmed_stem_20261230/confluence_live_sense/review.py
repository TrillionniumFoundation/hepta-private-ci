"""Evaluate fixed policies on old local recordings and deterministic perturbations."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent),str(HERE.parent/'confluence_sense')]
from policy import Live, POLICIES, choose, distinct, normalized
from fixtures import real
from confluence_budget.budget import append, base, digest, extra, frozen
from confluence_sense.decode import SENSORS, Q
from seed.sense import coded, Digit, G


def locked():
    f = HERE/'LOCK.sha256'
    for line in f.read_text().splitlines():
        sha,name = line.split()
        assert digest((HERE/name).read_bytes())==sha
    return digest(f.read_bytes())


def physical(live,child,original):
    t = live.control.array
    u = base(t)
    assert u.tobytes()==child.read_bytes()
    original = np.fromfile(original,'u1').reshape(t.shape)
    change = json.loads((HERE.parent/'confluence/CHILD.json').read_bytes())['history']
    assert digest(original.tobytes())==change['parent']
    assert digest(u.tobytes())==change['joint']
    sites = sorted((i,j,k) for i,j,slots in change['edits'] for k in slots)
    assert sorted(map(tuple,np.argwhere(u!=original)))==sites
    for source in (u,original,append(original)):
        try:
            Live(source.tobytes())
        except ValueError:
            continue
        raise AssertionError('accepted a different version')
    assert np.array_equal(t,append(u))
    expected = append(original)
    assert digest(expected.tobytes())==frozen()['span']['stream']
    assert np.array_equal(original != u, expected != t)
    assert np.array_equal(extra(expected),extra(t))
    assert not extra(u).any()
    return dict(live=live.sensor.digest, child=live.previous.digest,
                old=digest(original.tobytes()), oldPatched=digest(expected.tobytes()),
                versionRejected=3,growth=int((t!=u).sum()), inheritedChanges=len(sites),
                patch=digest(np.packbits(extra(t),bitorder='little').tobytes()))


def buckets(labels):
    groups = [[np.flatnonzero(y==d) for d in range(10)] for y in labels]
    nxt = [np.empty(len(y),dtype='i8') for y in labels]
    for i,g in enumerate(groups):
        for a in g:
            assert len(a)>1
            nxt[i][a] = np.roll(a,-1)
        assert np.all(nxt[i]!=np.arange(len(labels[i])))
        assert np.array_equal(labels[i][nxt[i]],labels[i])
    return groups, nxt


def cycled(groups,mask=0,offset=0):
    return [np.concatenate([g[(d+offset*((mask>>i)&1))%10][
              np.arange(len(groups[0][d])) % len(g[(d+offset*((mask>>i)&1))%10])]
              for d in range(10)]) for i,g in enumerate(groups)]


def balanced(groups):
    d,*idx = np.indices((10,10,10,2)).reshape(4,-1)
    return [np.stack([a[:limit] for a in g])[d,k]
            for g,k,limit in zip(groups,idx,(10,10,2),strict=True)]


def cache(live,i,x,nxt):
    assert all(normalized(v) for v in x)
    assert np.all(nxt!=np.arange(len(nxt)))
    source = live.evidence(i,x)
    fresh = distinct(x,x[nxt],live.sensor.steps[i])
    return source,source[2][nxt],fresh


def measure(live,bank,ids,truth=None):
    target,old,one,two,no = live.combine([item[0] for item in bank],ids)
    active = target>=0
    raw = int(active.sum())
    ok = np.stack([item[1][idx,np.maximum(0,target)]>0
                   for item,idx in zip(bank,ids,strict=True)],axis=1)
    fresh = np.stack([item[2][idx] for item,idx in zip(bank,ids,strict=True)],axis=1)
    out = dict(n=len(target),ineligible=int(no.sum()),
               uncertain=int((~active & ~no).sum()),policies={})
    weak = (two<=0) @ np.array([1,2,4])
    out['weakMask'] = np.bincount(weak[active],minlength=8).tolist()
    if truth is not None:
        wrong = active & (target!=truth)
        out['wrongMask'] = np.bincount(weak[wrong],minlength=8).tolist()
    for policy in POLICIES:
        passable, ask = choose(target,old,one,two,live.sensor.tau,policy)
        q = ask.any(1)
        released = passable & (~ask | (fresh & ok)).all(1)
        assert not (released & ~active).any()
        bad_repeat = q & (ask & ~fresh).any(1)
        n = int(released.sum())
        count = dict(accepted=n,withheld=len(target)-n,
                     requested=int(q.sum()),extra=int(ask.sum()),
                     direct=int((passable & ~q).sum()),
                     afterReply=int((q & released).sum()),
                     duplicate=int(bad_repeat.sum()),
                     opposed=int((q & ~bad_repeat & ~released).sum()))
        assert count['afterReply']+count['duplicate']+count['opposed']==count['requested']
        if truth is not None:
            count.update(wrong=int((released & wrong).sum()),
                         correct=int((released & ~wrong).sum()),
                         withheldCorrect=int((active & ~wrong & ~released).sum()))
        out['policies'][policy] = count
    costs = [out['policies'][m]['extra'] for m in ('fixed','margin','clarify')]
    assert len(set(costs))==1 and out['policies']['budget']['accepted']==raw
    return out


def plus(out,s):
    for k,v in s.items():
        if type(v) is dict:
            plus(out.setdefault(k,{}),v)
        elif type(v) is list:
            out[k] = (np.array(out.get(k,0))+np.array(v)).tolist()
        else:
            out[k] = out.get(k,0)+v


def swaps(live,bank,groups):
    totals={'one':{},'two':{}}
    byMask = {}
    for mask in range(1,7):
        per = {}
        trace = []
        for delta in range(1,10):
            result = measure(live,bank,cycled(groups,mask,delta))
            plus(per,result)
            trace.append([result['policies'][p]['accepted'] for p in ('budget','stable','clarify','all')])
        plus(totals['one' if mask.bit_count()==1 else 'two'],per)
        byMask[str(mask)] = dict(acceptedByOffset=trace)
    return dict(**totals,byMask=byMask)


def unit(x):
    return np.rint(x*(Q/np.linalg.norm(x,axis=1,keepdims=True))).astype('<i4')


def unknowns(live,bank,groups,codes,nxt):
    ids = cycled(groups)
    out = {}
    for i,mode in enumerate(SENSORS):
        x = codes[i]
        a,b = ids[i],cycled(groups,1<<i,5)[i]
        count = len(a)
        mixed = unit(np.vstack((x[a].astype('f8')+x[b],x[nxt[i][a]].astype('f8')+x[nxt[i][b]])))
        subset = list(bank)
        subset[i] = cache(live,i,mixed,np.roll(np.arange(2*count),count))
        pos = list(ids)
        pos[i] = np.arange(count)
        out[mode+'Mix'] = measure(live,subset,pos)
    rng = np.random.default_rng(58219)
    n = 1024
    rnd = [cache(live,i,unit(rng.integers(-Q,Q+1,(2*n,384)).astype('f8')),
                 np.roll(np.arange(2*n),n)) for i in range(3)]
    out['random'] = measure(live,rnd,[np.arange(n)]*3)
    return out


def replays(live,bank,ids,codes,truth):
    # Exploratory after the primary run. Perturbations are program-generated.
    exact,shifted = [],[]
    signs = np.where(np.arange(384)%2,-1,1)
    for i,(entry,x) in enumerate(zip(bank,codes,strict=True)):
        initial = entry[0]
        step = live.sensor.steps[i]
        exact.append((initial,initial[2],distinct(x,x,step)))
        z = unit(x.astype('f8')+2*step*signs)
        assert all(normalized(v) for v in z)
        values = live.sensor.scores(i,z)
        from confluence_sense.decode import other_top
        gaps = values[1,3]-other_top(values[1,4])
        shifted.append((initial,gaps,distinct(x,z,step)))
    a,b = (measure(live,g,ids,truth)['policies']['clarify'] for g in (exact,shifted))
    assert a['direct']==a['accepted'] and a['duplicate']==a['requested']
    return dict(exact=a,perturbed=b)


def negative(live):
    x = coded(1)[:,0].copy()
    checks = []
    for i in range(3):
        bad = x.copy()
        bad[i]=0
        for mode in POLICIES:
            out,fn = live.begin(bad,mode)
            assert out['status']=='unknown' and out['digit'] is None and fn is None
            checks.append('empty')
    for bad in [None,x.astype('f8'),x[:2],x*0,x*2]:
        out,fn = live.begin(bad)
        assert out['status']=='unknown' and out['digit'] is None and fn is None
        checks.append('invalid')
    for kind in ('missing','same','tiny','zero','different'):
        request,finish = live.begin(x)
        assert request['status']=='clarify' and request['digit'] is None
        answers = {}
        for name in request['ask']:
            i = SENSORS.index(name)
            if kind=='missing':
                continue
            z = x[i].copy()
            if kind=='tiny': z[0]+=1
            if kind=='zero': z[:]=0
            if kind=='different': z=coded(1)[i,1].copy()
            answers[name] = z
        result = finish(answers)
        assert result['status']=='unknown' and result['digit'] is None
        assert finish(answers)['reason']=='closed'
        checks.append(result['reason'])
    return dict(empty=checks.count('empty'), malformed=checks[:-5].count('invalid'),
                responses=checks[-5:],closed=5)


def direct_checks(live,codes,nxt,ids,bank,labels):
    # Independently replay the public one-shot API on a deterministic subset.
    target,_,_,_,_ = live.combine([v[0] for v in bank],ids)
    sample = np.r_[np.flatnonzero(target>=0)[:20],np.flatnonzero(target<0)[:4]]
    small = [x[sample] for x in ids]
    ref = measure(live,bank,small,labels[0][small[0]])['policies']
    for policy in POLICIES:
        n = requests = wrong = duplicate = 0
        for row in zip(*small,strict=True):
            x = np.stack([v[k] for v,k in zip(codes,row,strict=True)])
            out,fn = live.begin(x,policy)
            if fn:
                assert out['status']=='clarify' and out['digit'] is None
                answers = {}
                for name in out['ask']:
                    i = SENSORS.index(name)
                    answers[name] = codes[i][nxt[i][row[i]]]
                requests += len(answers)
                out = fn(answers)
                duplicate += int(out['reason']=='near_duplicate')
                assert fn(answers)['reason']=='closed'
            assert out['authority']=='DENY_ALL' and out['external_actions']==0
            if out['status']=='hypothesis':
                assert out['state']==1
                n += 1
                wrong += int(out['digit']!=labels[0][row[0]])
            else:
                assert out['status']=='unknown' and out['state']==5
        assert (n,requests,wrong)==tuple(ref[policy][k] for k in ('accepted','extra','wrong'))
    return len(sample)*len(POLICIES)


def sources(codes,labels,bank):
    reference = json.loads((HERE.parent/'confluence_budget/RESULTS.json').read_bytes())
    out = {}
    orig = Digit()
    for i,mode in enumerate(SENSORS):
        w,y = orig.rows[i]
        exact = G.scores(codes[i],w,y)
        values = bank[i][0][1][1]
        assert (values[3]<=exact).all() and (exact<=values[4]).all()
        from confluence_sense.decode import other_top
        key_scores = codes[i].astype('i8') @ w.astype('i8').T
        runner = np.stack([np.partition(key_scores[:,y==d],-2,axis=1)[:,-2]
                           for d in range(10)],axis=1)
        assert (bank[i][0][3] <= runner-other_top(exact)).all()
        predicted = np.where(bank[i][0][2]>0,1,0)
        assert (predicted.sum(1)<=1).all()
        d = np.where(predicted.any(1),predicted.argmax(1),-1)
        counts = dict(correct=int((d==labels[i]).sum()),refused=int((d<0).sum()),
                      wrong=int(((d!=labels[i]) & (d>=0)).sum()))
        assert all(reference['real'][mode]['augmented']['span'][k]==v for k,v in counts.items())
        out[mode] = dict(**counts,nearNext=int((~bank[i][2]).sum()))
    return out


def review(live,codes,labels,info):
    ref = json.loads((HERE.parent/'confluence_sense/RESULTS.json').read_bytes())
    assert ref['inputs']==info
    groups,nxt = buckets(labels)
    bank = [cache(live,i,codes[i],nxt[i]) for i in range(3)]
    out = dict(source=sources(codes,labels,bank),q24=info['q24'],guards=negative(live))
    previous = json.loads((HERE.parent/'confluence_budget/RESULTS.json').read_bytes())['fusion']
    for name,ids in (('cycled',cycled(groups)),('matched',balanced(groups))):
        target = labels[0][ids[0]]
        assert all(np.array_equal(target,y[k]) for y,k in zip(labels,ids,strict=True))
        result = measure(live,bank,ids,target)
        for p,key in (('budget','span'),('prior','prior')):
            assert all(result['policies'][p][k]==previous[name][key][k] for k in ('correct','wrong'))
        out[name] = result
    ids = cycled(groups)
    out['repeat'] = replays(live,bank,ids,codes,labels[0][ids[0]])
    out['publicCases'] = direct_checks(live,codes,nxt,ids,bank,labels)
    out['mismatch'] = swaps(live,bank,groups)
    out['unknown'] = unknowns(live,bank,groups,codes,nxt)
    out['hiddenIntent'] = measure(live,bank,ids,(labels[0][ids[0]]+1)%10)
    for p in POLICIES:
        a,b = (out[k]['policies'][p] for k in ('cycled','hiddenIntent'))
        assert all(a[k]==b[k] for k in ('accepted','requested','extra','duplicate','opposed'))
    return out


def main():
    if not __debug__:
        raise RuntimeError('assertions required')
    parser = argparse.ArgumentParser()
    for key in ('augmented','child','original','pen','optic','voice'):
        parser.add_argument(key,type=Path)
    args = parser.parse_args()
    seal = locked()
    live = Live.load(args.augmented)
    h = physical(live,args.child,args.original)
    report = review(live,*real(args.pen,args.optic,args.voice))
    print(json.dumps(dict(lock=seal,physical=h,**report),sort_keys=True,indent=2))


if __name__=='__main__':
    main()
