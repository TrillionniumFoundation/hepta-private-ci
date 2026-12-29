"""Frozen synthetic inputs and real 0.1B replay. No original task data."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time
import numpy as np

HERE = Path(__file__).resolve().parent
SEM = HERE.parent/'causal_semantic_20261229'
sys.path.insert(0,str(SEM))
import model
import contract

FREEZE = '85755485a3b9debb5860e14f47f0b8fb9a20d3286e7452bb44ace1a909cc1b3f'


def verify():
    plan=(HERE/'FREEZE.sha256').read_bytes()
    model.check(hashlib.sha256(plan).hexdigest()==FREEZE,'protocol changed')
    for line in plan.decode().splitlines():
        expected,p=line.split('  ',1)
        model.check(model.sha(HERE/p)==expected,'source changed '+p)


def extract(root):
    verify()
    start = time.perf_counter()
    x,lens=model.inputs(contract.cases())
    z,pred_gate=contract.pred_events()
    m,w=model.load_model('0.1B')
    root.mkdir(exist_ok=False,parents=True)
    with TemporaryDirectory() as tmp:
        op=model.Native(tmp)
        h,_=m.run(x,native=op)
        g,_=m.run(z,native=op)
        receipt = dict(protocol=FREEZE, numpy=np.__version__,
                       threads=os.environ.get('OPENBLAS_NUM_THREADS'),
                       semantic_shape=list(h.shape), prediction_shape=list(g.shape),
                       hidden=model.digest(h), predictive=model.digest(g),
                       parent_head=model.digest(m.head), semantic_head=model.digest(w),
                       valid_semantic_steps=int(lens.sum()), native=op.report,
                       elapsed_with_load_and_build_sec=time.perf_counter()-start)
        np.savez(root/'cache.npz',h=h,g=g)
        model.save(root/'capture.json', receipt)
        print(json.dumps(receipt))


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('scratch',type=Path)
    extract(ap.parse_args().scratch)
