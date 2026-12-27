"""Storage-only ablation on the immutable FP32 patches."""
import argparse
import json
from pathlib import Path

import numpy as np

import cancel
import generate as g
import run
import surgery as s


def lower(v,fmt):
    g.require(v.dtype==np.float32 and np.isfinite(v).all(),'FP32 parent')
    if fmt=='bf16':
        u = v.view(np.uint32)
        out = ((u+np.uint32(0x7fff)+((u>>16)&1)) & np.uint32(0xffff0000)).view(np.float32)
    elif fmt=='fp16':
        with np.errstate(over='ignore'):
            out = v.astype(np.float16).astype(np.float32)
    else:
        raise ValueError(fmt)
    if not np.isfinite(out).all():
        raise OverflowError('not representable')
    return out


def study(src,models,seed,level):
    pkg = g.load(src,True)
    with np.load(models/f'h{seed}_{level}.npz',allow_pickle=False) as f:
        w = dict(f)
    with np.load(models/f'd{seed}.npz',allow_pickle=False) as f:
        d = dict(f)
    m = pkg.model
    parent = g.identity(w)
    records = {}
    edits = {}
    for prefix,name in [('seed','static'),('cancel','low_norm')]:
        file = Path(__file__).with_name('evidence')/f'{prefix}{seed}_L{level}.json'
        frozen = json.loads(file.read_bytes())
        g.require(frozen['host']==parent and frozen['donor']==g.identity(d),'parents')
        try:
            edit = s.design(w,d)[0] if name=='static' else cancel.build(w,d,True)[0]
        except s.Abstain:
            blocked = frozen['rejected'] if name=='static' else frozen['tests'][name]['rejected']
            g.require(blocked is not None,'unexpected refusal')
            records[name] = dict(rejected=blocked)
            continue
        expected = frozen['arms'][name] if name=='static' else frozen['tests'][name]
        g.require(g.identity(edit)==expected['delta'],'frozen edit')
        records[name] = dict(delta=expected['delta'])
        edits[name] = edit
    seqs = np.vstack([m.all_sequences(q) for q in (m.QA,m.QB)])
    i,j = seqs[10000:,0],seqs[10000:,1]
    donor = m.donor_forward(d,i,j).argmax(1)
    truth = np.concatenate((m.task_a_target(seqs[:10000]),g.teacher_table(seed)[i,j]))
    old = run.forward(m,w,seqs[:10000])[0]
    for key,patch in edits.items():
        for fmt in ('fp16','bf16'):
            try:
                restored = {k:lower(v,fmt) for k,v in patch.items()}
            except OverflowError:
                records[key][fmt] = dict(rejected='overflow')
                continue
            p = run.roundtrip(pkg.jobs,w,restored)
            z,_ = run.forward(m,p,seqs)
            metrics = run.score(z,truth,old.argmax(1),donor)
            metrics.update(qa_logit_max_error=float(abs(z[:10000]-old).max()))
            run.rollback(p,w,restored,parent)
            records[key][fmt] = dict(**metrics,rollback=True)
    return dict(seed=seed,level=level,host=parent,donor=g.identity(d),records=records,
                code=g.sha(Path(__file__).read_bytes()),numpy=np.__version__)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('src',type=Path)
    p.add_argument('models',type=Path)
    p.add_argument('seed',type=int)
    p.add_argument('level',type=int)
    print(json.dumps(study(**vars(p.parse_args())),sort_keys=True,allow_nan=False,separators=(',',':')))
