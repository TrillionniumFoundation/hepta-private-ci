"""Independent exhaustive evaluation of the norm extension."""
import argparse
import json
from pathlib import Path
import time

import numpy as np

import cancel
import generate as g
import run
import surgery as s


def main(src,models,seed,level):
    pkg = g.load(src,True)
    m = pkg.model
    with np.load(models/f'h{seed}_{level}.npz',allow_pickle=False) as f:
        host = dict(f)
    with np.load(models/f'd{seed}.npz',allow_pickle=False) as f:
        donor = dict(f)
    parent = g.identity(host)
    prepared = {}
    tests = {}
    for key in ('same_route','low_norm'):
        start = time.process_time()
        try:
            delta,info = cancel.build(host,donor,key=='low_norm')
            prepared[key] = delta
            tests[key] = dict(rejected=None,route=info)
        except s.Abstain as e:
            tests[key] = dict(rejected=str(e))
        tests[key]['design_cpu_s'] = round(time.process_time()-start,5)
    seqs = np.vstack((m.all_sequences(m.QA),m.all_sequences(m.QB)))
    x,y = seqs[10000:,0],seqs[10000:,1]
    table = g.teacher_table(seed)
    teacher = m.donor_forward(donor,x,y)
    truth = np.concatenate((m.task_a_target(seqs[:10000]),table[x,y]))
    logits,_ = run.forward(m,host,seqs)
    for key,delta in prepared.items():
        p = run.roundtrip(pkg.jobs,host,delta)
        z,residual = run.forward(m,p,seqs)
        pure = np.concatenate([run.all_fp32(p,seqs[i:i+2000]) for i in range(0,len(seqs),2000)])
        g.require(np.isfinite(pure).all(),'precision')
        metrics = lambda v:run.score(v,truth,logits[:10000].argmax(1),teacher.argmax(1))
        cell = tests[key]
        cell.update(metrics(z))
        cell.update(run.measure(host,delta,p))
        qa = residual[:10000]@p[s.EI][80:].T+p[s.EB][80:]
        err = lambda v:float(np.max(abs(v[10000:,:9]-v[10000:,9:]-teacher[:,:9]+teacher[:,9:])))
        cell.update(delta=g.identity(delta),fp32=metrics(pure),
                    max_error=err(z),fp32_max_error=err(pure),
                    qa_active=int((qa>0).sum()),
                    qa_logit_drift=float(abs(z[:10000]-logits[:10000]).max()))
        run.rollback(p,host,delta,parent)
        cell['rollback'] = True
    local = {name:g.sha(Path(__file__).with_name(name+'.py').read_bytes())
             for name in ('generate','surgery','run','cancel','run_cancel')}
    return dict(seed=seed,level=level,host=parent,donor=g.identity(donor),
                tests=tests,local=local,numpy=np.__version__,official_score=False)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('src',type=Path)
    p.add_argument('models',type=Path)
    p.add_argument('seed',type=int)
    p.add_argument('level',type=int)
    args = p.parse_args()
    print(json.dumps(main(**vars(args)),sort_keys=True,separators=(',',':'),allow_nan=False))
