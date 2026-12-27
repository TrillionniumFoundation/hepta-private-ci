"""Static compensation of quantized incoming weights by the QB affine center."""
import argparse
import json
from pathlib import Path

import numpy as np

import generate as g
import run
import surgery as s
from storage import lower


def mix(delta,fmt,center,taps):
    rounded = dict(delta)
    exponents = []
    for key in (s.EI,s.EO):
        v = delta[key]
        exp = max(0,int(np.ceil(np.log2(max(1.,float(np.abs(v).max()))/60000)))) if fmt=='fp16' else 0
        exponents.append(exp)
        rounded[key] = lower(v/np.float32(2**exp),fmt)*np.float32(2**exp)
    update = delta[s.EI].astype(float)-rounded[s.EI].astype(float)
    shift = update@center
    corrected = dict(rounded)
    corrected[s.EB] = (delta[s.EB].astype(float)+shift).astype('f')
    point_error = shift+delta[s.EB].astype(float)-corrected[s.EB].astype(float)
    radial = sum(abs(update@v.T).max(1) for v in taps)
    stats = dict(exponents=exponents,written_bias=int(np.count_nonzero(corrected[s.EB]!=rounded[s.EB])),
                 center_error_before=float(abs(shift).max()),center_error_after=float(abs(point_error).max()),
                 variation_bound=float(radial.max()),
                 value_bytes=int(4*(np.count_nonzero(delta['embed'])+np.count_nonzero(delta[s.EB]))+
                 2*(np.count_nonzero(delta[s.EI])+np.count_nonzero(delta[s.EO]))+2))
    return rounded,corrected,stats


def geometry(host,meta,delta):
    w = {k:v.astype(float) for k,v in host.items()}
    mats = (s.heads(w,0),s.heads(w,1))
    prefix,_ = s.prefix_bounds(w,mats[0][2],mats[1][2])
    for quality,z,route in s.directions(w,mats):
        if quality==meta['direction_quality'] and route.tolist()==meta['heads']:
            embed,center,taps,_ = s.decode(w,mats,prefix,z,route,meta['magnitude'])
            g.require(np.array_equal(embed,delta['embed'][11]),'embedding')
            return center,taps
    raise ValueError('geometry mismatch')


def evaluate(pkg,w,d,seed,edits,result):
    m = pkg.model
    seqs = np.vstack((m.all_sequences(m.QA),m.all_sequences(m.QB)))
    x,y = seqs[:10000,0],seqs[:10000,1]
    teacher = m.donor_forward(d,x,y).argmax(1)
    labels = np.concatenate((m.task_a_target(seqs[:10000]),g.teacher_table(seed)[x,y]))
    old = run.forward(m,w,seqs[:10000])[0]
    for fmt,tasks in edits.items():
        for key,patch in zip(('same_bytes','centered'),tasks):
            p = run.roundtrip(pkg.jobs,w,patch)
            z,r = run.forward(m,p,seqs)
            pre = r[:10000]@p[s.EI][80:113].T+p[s.EB][80:113]
            cell = run.score(z,labels,old.argmax(1),teacher)
            cell.update(run.measure(w,patch,p))
            cell.update(delta=g.identity(patch),qa_active=int((pre>0).sum()),
                        qa_logit_max_error=float(abs(z[:10000]-old).max()))
            run.rollback(p,w,patch,result['host'])
            cell['rollback'] = True
            result['metrics'][fmt][key] = cell


def study(src,models,seed,level):
    pkg = g.load(src,True)
    with np.load(models/f'h{seed}_{level}.npz',allow_pickle=False) as f:
        w = dict(f)
    with np.load(models/f'd{seed}.npz',allow_pickle=False) as f:
        d = dict(f)
    report = json.loads((Path(__file__).with_name('evidence')/f'seed{seed}_L{level}.json').read_bytes())
    g.require(g.identity(w)==report['host'] and g.identity(d)==report['donor'],'source mismatch')
    result = dict(seed=seed,level=level,host=g.identity(w),donor=g.identity(d),
                  code=g.sha(Path(__file__).read_bytes()),metrics={},numpy=np.__version__)
    try:
        delta,meta,_,_ = s.design(w,d)
    except s.Abstain as exc:
        g.require(report['rejected']==str(exc),'refusal')
        return dict(result,rejected=str(exc))
    g.require(g.identity(delta)==report['arms']['static']['delta'],'frozen patch')
    result['delta'] = g.identity(delta)
    center,taps = geometry(w,meta,delta)
    edits = {}
    for fmt in ('fp16','bf16'):
        raw,corrected,stats = mix(delta,fmt,center,taps)
        edits[fmt] = raw,corrected
        result['metrics'][fmt] = stats
    evaluate(pkg,w,d,seed,edits,result)
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('src',type=Path)
    p.add_argument('models',type=Path)
    p.add_argument('seed',type=int)
    p.add_argument('level',type=int)
    print(json.dumps(study(**vars(p.parse_args())),sort_keys=True,allow_nan=False,separators=(',',':')))
