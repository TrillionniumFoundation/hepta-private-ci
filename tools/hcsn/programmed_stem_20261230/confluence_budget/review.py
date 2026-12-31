"""Recompute the frozen patch and check each published decision and bound."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent/'confluence_sense'), str(HERE.parent)]
import verify as previous
from fixtures import real, synthetic
from confluence_sense.decode import choose, definite, possible, SENSORS, Q
from budget import (Budget, Reader, TAIL, SHAPE, FLAVORS, append, base, check, digest,
                    correction, place, extra, frozen)
from compile_patch import build
from seed.sense import Digit, G


def tests(t, patched, controls):
    rejected = []
    def fails(tag, fn):
        try:
            fn()
        except ValueError:
            rejected.append(tag)
            return
        raise AssertionError(tag)
    fails('occupied', lambda: append(patched))
    fails('control', lambda: Budget(controls['coordinate']))
    for i, (layer, start) in enumerate(TAIL):
        u = patched.copy()
        u[layer,start,0] ^= 1
        fails('flip'+str(layer), lambda: Budget(u))
        u = t.copy()
        u[layer,start,1] = 1
        fails('collision'+str(layer), lambda: append(u))
    u = patched.copy()
    u[0,0,0] ^= 1
    fails('parent', lambda: Budget(u))
    u = patched.copy()
    u[18,648,0] ^= 1
    fails('threshold', lambda: Budget(u))
    u = patched.copy()
    u[23,0,0] = 2
    fails('binary', lambda: Budget(u))
    assert np.array_equal(t,base(patched))
    return dict(malformedRejected=rejected, restored=digest(base(patched).tobytes()))


def metrics(old, pred, no, truth, prior):
    assert not ((pred>=0) & (old!=pred)).any()
    assert not (no & (old>=0)).any()
    assert not ((pred>=0) & no).any()
    assert not ((prior[0]>=0) & (prior[0]!=pred)).any()
    assert not (prior[1] & ~no).any()
    with_truth = {}
    if truth is not None:
        new = (prior[0]<0) & (pred>=0)
        with_truth = dict(recoveredCorrect=int((new & (pred==truth)).sum()),
                          recoveredWrong=int((new & (pred!=truth)).sum()))
    return dict(**previous.outcomes(pred,truth), **with_truth,
                lost=int(((old>=0) & (pred<0)).sum()),
                uncertain=int(((pred<0) & ~no).sum()),
                provenRefusal=int(no.sum()))


def top(row):
    return choose(definite(row[3],row[4])), ~possible(row[3],row[4]).any(1)


def level_stats(ref, row, baseline, truth):
    assert (row[3] >= baseline[3]).all() and (row[4] <= baseline[4]).all()
    assert (row[3] <= ref).all() and (ref <= row[4]).all()
    old = G.high(ref)
    pred = G.high(row[0])
    err = row[0]-ref
    data = metrics(old,*top(row),truth,top(baseline))
    return dict(**data, pointChanges=int((pred!=old).sum()),
                pointMaxScoreError=int(abs(err).max()),
                pointMaxGapError=int(np.ptp(err,axis=1).max()),
                summedIntervalWidth=int((row[4]-row[3]).sum()))


def single(refs, decoded, labels):
    output = {}
    for i, name in enumerate(SENSORS):
        output[name] = {}
        for level,key in enumerate(('parent','augmented')):
            ref = refs[i][level]
            mode = dict(original=previous.outcomes(G.high(ref),labels[i]))
            for scheme, scores in decoded.items():
                mode[scheme] = level_stats(ref,scores[i][level],decoded['prior'][i][level],labels[i])
            output[name][key] = mode
    return output


def fused(refs, decoded, readers, ids, truth):
    a = [r[:,k] for r,k in zip(refs,ids,strict=True)]
    tau = readers['prior'].tau
    old = G.fuse([v[0] for v in a],[v[1] for v in a],tau)['selective']
    out = dict(n=len(old),original=previous.outcomes(old,truth))
    for scheme, scores in decoded.items():
        b = [z[:,:,k] for z,k in zip(scores,ids,strict=True)]
        prediction = readers[scheme].fuse_scores(b)
        yes, no = prediction['shell'], prediction['shell_no']
        if scheme == 'prior':
            prior = (yes,no)
        stats = metrics(old,yes,no,truth,prior)
        out[scheme] = dict(**stats, pointChanges=int((prediction['point']!=old).sum()))
    return out


def matched(refs, decoded, readers, labels):
    pools = [[np.flatnonzero(y==d) for d in range(10)] for y in labels]
    ids = [np.concatenate([a[np.arange(len(pools[0][d])) % len(a)]
                           for d,a in enumerate(group)]) for group in pools]
    target = labels[0][ids[0]]
    for ind,y in zip(ids,labels,strict=True):
        assert np.array_equal(y[ind],target)
        assert len(np.unique(ind))==len(y)
    out = dict(cycled=fused(refs,decoded,readers,ids,target))
    goal,*idx = np.indices((10,10,10,2)).reshape(4,-1)
    for j,tag in enumerate(('wrong_pen','wrong_optical','wrong_voice','matched')):
        ids = [np.stack([s[:count] for s in pool])[(goal+int(j==i))%10,idx[i]]
               for i,(pool,count) in enumerate(zip(pools,(10,10,2),strict=True))]
        out[tag] = fused(refs,decoded,readers,ids,goal if j==3 else None)
    return out


def assert_projection(reader, mode, x, w):
    c = reader.keys[mode][0]
    if reader.flavor == 'halves':
        mid, radius = reader.params[mode]
        assert np.all(abs(w-mid)<=radius)
        a = x.astype('i8')
        assert np.all(abs(a @ (w-mid).T) <= abs(a) @ radius.T)
        return
    a = x.astype('i8')
    mid, radius = correction(a,reader.params[mode])
    exact = a @ (w.astype('i8')-c).T
    assert np.all(abs(exact-mid)<=radius)


def stress(readers, old):
    # Signed-domain edges plus deterministic off-manifold cases and mixed fields.
    q = np.full((1,384),Q,dtype='i8')
    values = np.random.default_rng(713).integers(-Q,Q+1,size=(128,384),dtype='i8')
    x = np.vstack((q,-q,q*0,q*np.where(np.arange(384)%2,1,-1),values))
    out = dict(edges=4,offManifold=len(values))
    bundles = synthetic()
    for i in range(3):
        ref = previous.original(old,i,x)
        for reader in readers.values():
            if isinstance(reader,Budget):
                assert_projection(reader,i,x,old.rows[i][0])
            row = reader.scores(i,x,refine=True)
            assert np.all(row[:,3]<=ref) and np.all(row[:,4]>=ref)
    for scheme, reader in readers.items():
        out[scheme] = dict(near=previous.near_ties(reader,old,bundles[1]))
        passed = 0
        for v in bundles:
            ref = old.classify(v,True)
            for i in range(10):
                z = reader.predict(v[:,i])
                assert z['authority']=='DENY_ALL' and z['external_actions']==0
                assert z['digit']==int(ref[i]) and z['status']=='hypothesis'
                passed += 1
        out[scheme]['syntheticMatches'] = passed
    return out


def match_previous(report, original):
    for mode in SENSORS:
        for branch in ('parent','augmented'):
            a = report['real'][mode][branch]
            b = original['real'][mode][branch]
            assert a['original']==b['original']
            for key in ('correct','wrong','refused','lost','uncertain'):
                assert a['prior'][key]==b['shell'][key]
    for key,v in report['fusion'].items():
        b = original[key] if key=='cycled' else original['recombined'][key]
        assert v['original']==b['original']
        for tag in ('refused','lost','uncertain'):
            assert v['prior'][tag]==b['shell'][tag]


def audit(t, patched, readers, originals, codes, labels, info):
    assert info==originals['inputs']
    old = Digit()
    refs = [previous.original(old,i,x) for i,x in enumerate(codes)]
    decoded = {}
    for key,reader in readers.items():
        decoded[key] = [reader.scores(i,x) for i,x in enumerate(codes)]
        if isinstance(reader,Budget):
            for i,x in enumerate(codes):
                assert_projection(reader,i,x,old.rows[i][0])
    report = dict(parent=digest(t.tobytes()), patched=digest(patched.tobytes()),
                  addedByLayer={str(i):int(patched[i,j:].sum()) for i,j in TAIL},
                  sources=digest((HERE.parent/'confluence_sense/RESULTS.json').read_bytes()),
                  fields=info['q24'], perKeyTestsPerPatch=sum(len(x)*len(pair[0])
                       for x,pair in zip(codes,old.rows,strict=True)),
                  real=single(refs,decoded,labels),
                  fusion=matched(refs,decoded,readers,labels),
                  stress=stress(readers,old))
    match_previous(report,originals)
    summary = {}
    for name in readers:
        a = [report['real'][mode]['augmented'][name] for mode in SENSORS]
        summary[name] = dict(singleUncertain=sum(v['uncertain'] for v in a),
                             cycledUncertain=report['fusion']['cycled'][name]['uncertain'])
    report['summary'] = summary
    report['reducedBoth'] = all(summary['span'][k] < summary['prior'][k] for k in summary['prior'])
    return report


def main():
    if not __debug__:
        raise RuntimeError('assertions required')
    parser = argparse.ArgumentParser()
    for k in ('decoded','pen','optic','voice'):
        parser.add_argument(k,type=Path)
    parser.add_argument('--patched',type=Path)
    args = parser.parse_args()
    t = np.fromfile(args.decoded,dtype='u1').reshape(SHAPE)
    patches,_,manifest = build(t)
    assert manifest==frozen()
    streams = {key:place(t,patch) for key,patch in patches.items()}
    patched = append(t)
    assert np.array_equal(patched,streams['span'])
    if args.patched:
        assert args.patched.read_bytes()==patched.tobytes()
    checks = tests(t,patched,streams)
    readers = {'prior':Reader(t.tobytes())}
    readers.update({name:Budget(stream,flavor=name) for name,stream in streams.items()})
    originals = json.loads((HERE.parent/'confluence_sense/RESULTS.json').read_bytes())
    report = audit(t,patched,readers,originals,*real(args.pen,args.optic,args.voice))
    report['integrity'] = checks
    print(json.dumps(report,sort_keys=True,indent=2))


if __name__ == '__main__':
    main()
