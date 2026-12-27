"""Approved derived loaders. No access to non-public holdout artifacts."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import os,sys,json,math
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
sys.dont_write_bytecode=True
assert __debug__
HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'e6_circuit_transfer'
PRIOR=HERE.parent/'e6_wait_global'
sys.path.insert(0,str(OLD))
from foundation import (open_train,pack,digest,head,front,np,F,combo,copy)
SEED=942861735193
N=1024
DEV=739466157

def read(name):return json.loads((HERE/name).read_bytes())


def write(name,record):
    raw=pack(record)
    p=HERE/name
    assert p.name==name and len(raw)<90000
    if p.is_file():assert p.read_bytes()==raw,name
    else:
        with p.open('xb')as handle:handle.write(raw)
    print(name,len(raw),digest(raw),flush=True)
    return digest(raw)


def sources(f):return dict(E6=f.parent,Q46=f.q,B17=f.b,sum=combo(f))


def moved(m,step):
    child=copy.deepcopy(m)
    child['network']['b2'][0]+=float(step)
    assert np.sum(head(child)!=head(m))<=1
    assert abs(F(float(head(child)[0,48]))-F(float(head(m)[0,48])))<=1+F(1,2**51)
    return child


def locked_steps(key):
    best=json.loads((PRIOR/('choices_'+key+'.json')).read_bytes())['best']
    guarded=best['anchored_components']
    a,b=F(guarded['lo_exact']),F(guarded['hi_exact'])
    assert guarded['J']>0 and a<=b
    return dict(original=0.,protected=float((a+b)/2),shared=2.**-26,
                pooled=float((F(best['free']['lo_exact'])+F(best['free']['hi_exact']))/2))


def public():
    root=Path(sys.argv[3]).resolve()
    sys.path.insert(0,str(root/'e6_schedule'))
    import task,schedule_scoring
    for m in (task,schedule_scoring):
        assert Path(m.__file__).resolve().parent==root/'e6_schedule'
    return task,schedule_scoring


def develop():
    f,w=open_train()
    t,sc=public()
    print('loaded',len(t.worlds.DOMAIN),digest(pack(t.MODEL['network']))==digest(pack(f.parent['network'])),
        list(set(f.parent)-set(t.MODEL)),flush=True)
    p=t.worlds.sample(DEV,2,'static')[0]
    pub=w.entries['0000'][1]['public']
    print('world',sorted(set(t.worlds.DOMAIN)-set(pub)),list(t.worlds.DOMAIN),flush=True)
    for lab,m in sources(f).items():
        actor=t.CTX.deploy['NumpyPolicy'](m)
        print(lab,'tree',len(t.present(p,actor)),flush=True)


if __name__=='__main__':develop()
