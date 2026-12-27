"""Frozen static solver crossed over two level-2 hosts and two donors."""
import argparse
import json
from pathlib import Path

import numpy as np

import generate as g
import run
import surgery as s


def cross(src,models):
    pkg = g.load(src,True)
    m = pkg.model
    def read(name):
        with np.load(models/name,allow_pickle=False) as f:
            return dict(f)
    hosts = [read(f'h{i}_2.npz') for i in (0,1)]
    donors = [read(f'd{i}.npz') for i in (0,1)]
    deltas,blocked = {},{}
    for i,w in enumerate(hosts):
        for j,d in enumerate(donors):
            try:
                deltas[i,j] = s.design(w,d)[0]
            except s.Abstain as exc:
                blocked[f'h{i}d{j}'] = str(exc)
    seqs = np.vstack((m.all_sequences(m.QA),m.all_sequences(m.QB)))
    x,y = seqs[10000:,0],seqs[10000:,1]
    teachers = [m.donor_forward(d,x,y).argmax(1) for d in donors]
    diff = teachers[0]!=teachers[1]
    labels = m.task_a_target(seqs[:10000])
    details = []
    for recipient,w in enumerate(hosts):
        parent = g.identity(w)
        old = run.forward(m,w,seqs[:10000])[0].argmax(1)
        cases = {}
        outputs = {}
        for (source,donor),delta in deltas.items():
            p = run.roundtrip(pkg.jobs,w,delta)
            z,r = run.forward(m,p,seqs)
            target = np.concatenate((labels,g.teacher_table(donor)[x,y]))
            cell = run.score(z,target,old,teachers[donor])
            cell.update(run.measure(w,delta,p))
            cell.update(delta=g.identity(delta),qa_active=int(((r[:10000]@p[s.EI][80:113].T+
                                                                 p[s.EB][80:113])>0).sum()))
            if source==recipient:
                outputs[donor] = z[10000:].argmax(1)
            run.rollback(p,w,delta,parent)
            cases[f'h{source}d{donor}'] = dict(cell,rollback=True)
        audit = None
        if len(outputs)==2:
            audit = dict(route_same=bool(np.array_equal(deltas[recipient,0]['embed'],deltas[recipient,1]['embed'])),
                         switched_together=int((diff&(outputs[0]==teachers[0])&(outputs[1]==teachers[1])).sum()),
                         changed_when_agreeing=int(((~diff)&(outputs[0]!=outputs[1])).sum()))
        details.append(dict(host=parent,cases=cases,audit=audit))
    return dict(donor_conflicts=int(diff.sum()),donors=[g.identity(d) for d in donors],level=2,
                results=details,blocked=blocked,code=g.sha(Path(__file__).read_bytes()),
                surgery=g.sha(Path(s.__file__).read_bytes()),numpy=np.__version__)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('src',type=Path)
    p.add_argument('models',type=Path)
    print(json.dumps(cross(**vars(p.parse_args())),sort_keys=True,allow_nan=False,separators=(',',':')))
