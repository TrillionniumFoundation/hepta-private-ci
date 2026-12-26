"""A structural adapter for 16-bit value storage, with FP32 arithmetic after unpacking."""
from concurrent.futures import ProcessPoolExecutor
import copy
from source import (np, NET, TASKS, json, VERIFIED, digest, sources, official, load_dense,
                    subset, suite, runner)
from dense import rounded,run

SEEDS=(301798011,301798013)


def adapt(task, fmt, control, integers):
    orig = load_dense(task)
    w = {k:v.copy() for k,v in orig.items()}
    keys = set()
    if task=='graph':
        if control:
            # Attention-type suppression remains many orders stronger than required.
            for idx in range(3):
                key = 'L'+str(idx)+'.Wq'
                w[key][w[key]<-65504] = -32768.
            # Preserve the 0.5/1.5 ramp for all incoming degrees up to 63.
            w['L1.W1'][1,:] = 126.
            w['L1.W1'][15,:2] = 120.
            w['L1.b1'][:] = [-126.5,-127.5,-125.]
            w['out.W'][20,:64] = 60000.
            w['out.b'][64] = 30000.
        if integers:
            keys.update(('emb.f1','emb.f2','out.b'))
            w['out.b'][64] = 30000.
    elif integers:
        keys.update(('emb.lhs','out.W'))
    pack = {}
    for k,v in w.items():
        if k in keys:
            u = v.astype(np.int16)
            assert np.array_equal(v,u)
            pack[k]=u.astype(np.float32)
        else:
            clipped = np.clip(v,-65504.,65504.) if fmt=='f2' else v
            pack[k] = rounded({k:clipped},fmt,'f4')[k]
        assert np.all(np.isfinite(pack[k]))
        assert np.array_equal(pack[k]!=0,orig[k]!=0)
    return pack,dict(value_bytes=2*sum(np.count_nonzero(t) for t in pack.values()),
            integer_tensors=sorted(keys),
            structural_changes=sum(np.count_nonzero(w[k]!=v) for k,v in orig.items()),
            modified_after_roundtrip=sum(np.count_nonzero(pack[k]!=v) for k,v in orig.items()))


def generic(task, packed):
    model = copy.deepcopy(NET[task])
    def sparse(k):
        mat = packed[k].astype('f8')
        ids = np.flatnonzero(mat)
        return runner.Sparse(mat.shape,ids,mat.flat[ids])
    model['emb'] = [packed['emb.'+k].astype('f8') for k in model['cfg']['fields']]
    model['W_out'],model['b_out']=sparse('out.W'),packed['out.b'].astype('f8')
    for i,layer in enumerate(model['layers']):
        for field in set(layer)-{'heads'}:
            k = f'L{i}.{field}'
            layer[field] = sparse(k) if field.startswith('W') else packed[k].astype('f8')
    return model


def circuits(task,p):
    if task=='graph':
        x = p['emb.type'][0]+p['emb.f1']+p['emb.f2']
        heads = [('L0',0),('L1',0),('L2',0),('L2',3)]
        num, dim, width = 64,21,3
        out = np.zeros((64,dim),dtype='f4')
        out[:,18]=1
        out[:,19]=np.arange(1,65)
        out[:,20]=1
    else:
        x = p['emb.lhs'][:64]+p['emb.rhs'][:64]
        heads = [('L0',0)]
        num,dim,width = 100,10,2
        out = np.zeros((100,dim),dtype='f4')
        out[:,0]=1
        out[:,6]=np.arange(100)
    def gap(scores):
        indices = np.arange(len(scores))
        wanted = scores[indices,indices].copy()
        scores[indices,indices]=-np.inf
        return float(np.min(wanted-scores.max(1)))
    margins = []
    for layer,start in heads:
        proj = lambda mat: (x @ p[layer+'.'+mat])[:,start:start+width]
        sc = (proj('Wq') @ proj('Wk').T)/np.float32(width**.5)
        margins.append(gap(sc))
    readout = out @ p['out.W'] + p['out.b']
    return dict(min_address_margin=min(margins), min_numeric_margin=gap(readout),
                numeric_classes=num)


def study(task):
    cases = sum((subset(task,s) for s in SEEDS),[])
    prior = suite(task)+subset(task)+subset(task,301797261)
    assert len({c.text for c in cases})==len(cases)
    assert not set(c.text for c in prior).intersection(c.text for c in cases)
    labels=[c.answer for c in cases]
    assert [official(c) for c in cases]==labels
    rows = {}
    for fmt in ('bf16','f2'):
        for control in ((False,True) if task=='graph' else (False,)):
            for integer in (False,True):
                key = ('bf16' if fmt=='bf16' else 'fp16')+('_constants' if control else '')+('_int' if integer else '')
                weights,counts = adapt(task,fmt,control,integer)
                answers=[int(run(task,weights,[c.ids()]).argmax()) for c in cases]
                bad=[j for j in range(len(cases)) if labels[j]!=answers[j]]
                entry = dict(correct=len(cases)-len(bad),digest=digest(answers),**counts,
                             first_failure=bad[0] if bad else None,**circuits(task,weights))
                if integer and (task=='chains' or control):
                    model = generic(task,weights)
                    check = [official(c,model) for c in cases]
                    entry.update(original_runner_correct=sum(x==y for x,y in zip(labels,check)),
                                 original_vs_f32_disagree=sum(x!=y for x,y in zip(check,answers)))
                rows[key] = entry
    return dict(n=len(cases),digest=digest([c.text for c in cases]),table=rows)


if __name__=='__main__':
    with ProcessPoolExecutor(2) as pool:
        results=dict(zip(TASKS,pool.map(study,TASKS)))
    print(json.dumps(dict(seeds=SEEDS, tasks=results,verified=VERIFIED,
                source=sources('compact.py','dense.py','COMPACT.md')),
                indent=2,sort_keys=True,allow_nan=False,default=lambda number:number.item()))
