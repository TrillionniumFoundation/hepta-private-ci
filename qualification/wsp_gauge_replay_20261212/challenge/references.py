"""Ablate sibling access. The same diagnosis program is used in every batch."""
import json,sys,csv,hashlib,os
from pathlib import Path as P
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
BASE=P(__file__).resolve().parent
sys.path.insert(0,str(BASE/'plan'))
from solve import Model,solve,clusters
import numpy as np
assert hashlib.sha256((BASE/'plan/solve.py').read_bytes()).hexdigest()=='21462158c3451c9222974c3d33465bbb1a73ca424aaa397794652ba43c3b6566'
records=[]
for root in (BASE,BASE/'new'):
    key=json.loads((root/'key.json').read_text())
    paths=sorted((root/'open').glob('*.npz'))
    models=[Model(p)for p in paths]
    cases={id:row['case'].split('_')for id,row in key.items()}
    sick=[m for m in models if key[m.name]['target']>=0]
    clean=[m for m in models if key[m.name]['target']<0]
    def compute(name,partitions,subset):
        pred={}
        for group in partitions:
            answer=solve(group)
            for mid in subset:
                if mid.name not in answer:continue
                assert mid.name not in pred
                pred[mid.name]=answer[mid.name]
        assert len(pred)==len(subset)
        if name=='original':
            saved=json.loads((root/'plan/decisions.json').read_text())
            assert set(saved)==set(pred)
            for id,r in pred.items():
                assert saved[id]['row']==r['row'] and np.allclose(saved[id]['W'],r['W'],rtol=0,atol=1e-10)
        ids=list(pred);y=np.array([key[i]['target'] for i in ids]);q=np.array([pred[i]['row']for i in ids])
        records.append(dict(cohort='transfer' if root!=BASE else 'observed',condition=name,deficient=int(sum(y>=0)),correct=int(sum((q==y)&(y>=0))),incorrect=int(sum((q!=y)&(q>=0)&(y>=0))),abstained=int(sum((q<0)&(y>=0))),healthy=int(sum(y<0)),false_alarms=int(sum((q>=0)&(y<0)))))
    compute('original',[models],models)
    compute('omit_healthy',[sick],sick)
    # Without same-seed siblings, each group has one model per distinct seed per dataset.
    compute('same_shortage_different_seeds',[[m for m in sick if cases[m.name][2]==k] for k in sorted({cases[m.name][2]for m in sick})],sick)
    compute('alone',[[m]for m in models],models)
    compute('healthy_pool',[clean],clean)
with (BASE/'ablation.csv').open('w',newline='')as f:
    w=csv.DictWriter(f,fieldnames=records[0].keys());w.writeheader();w.writerows(records)
