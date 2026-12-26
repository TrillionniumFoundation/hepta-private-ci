"""Independent checks on the archived or recomputed online traces."""
import csv, math, sys
from pathlib import Path

base=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent


def read(name):
    with (base/name).open() as f:
        rows=list(csv.DictReader(f))
    for row in rows:
        for key,v in row.items():
            if key not in ('method','reference','order') and v:
                if not math.isfinite(float(v)):
                    raise ValueError((name,key,'nonfinite'))
    return rows


def require(condition,what):
    if not condition:
        raise ValueError(what)


def equal(a,b):
    return abs(float(a)-float(b))<1.e-9


seeds=(13,29,47,71,101)
rows=read('updates.csv')
keyed={(int(r['seed']),r['order'],int(r['step']),r['method']):r for r in rows}
require(len(rows)==len(keyed)==800,'missing or duplicate records')
for k,r in keyed.items():
    seed,order,step,name=k
    require(int(r['n'])==333+102*step and float(r['warm_error'])<1.e-8,k)
    require(bool(r['test_acc'])==(step==8),k)
    if name in ('replay','fixed_rls','fixed_gram') or (name=='periodic' and step%3==0):
        require(max(float(r[f]) for f in ('rel_w1','rel_w2','rel_head'))<1.e-7,k)
        if r['val_logits_rmse']:
            require(float(r['val_logits_rmse'])<1.e-7 and int(r['disagreements'])==0,k)
    if name=='stale':
        require(float(r['rel_w1'])<1.e-7,k)
    if step==8 and name in ('refit','refit_fixed_targets','replay','fixed_rls','fixed_full','fixed_gram','locked1'):
        ref=keyed[seed,'random',step,name]
        for f in ('test_acc','test_mse','val_acc','val_mse'):
            require(equal(r[f],ref[f]),(k,f,'order dependence'))

ranks=read('rank.csv')
require(len(ranks)==len({(int(r['seed']),int(r['batch']),r['method']) for r in ranks})==80,
        'missing head-only records')
for r in ranks:
    require(int(r['updates'])*int(r['batch'])==816,'wrong stream length')
    if r['method']!='adam':
        require(float(r['rel_head'])<1.e-7,'incorrect head')
        ref=keyed[int(r['seed']),'random',8,'fixed_full']
        require(equal(r['test_acc'],ref['test_acc']) and equal(r['test_mse'],ref['test_mse']),'head mismatch')
print('Verified 800 online records and 80 cached-head trials.')
