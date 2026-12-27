"""Public releases and the authorized 128-world TRAIN replay only."""
import os,sys,hashlib,json,copy
from pathlib import Path
from collections import Counter,defaultdict
from fractions import Fraction as F
for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):os.environ[k]='1'
sys.dont_write_bytecode=True
import numpy as np

HERE=Path(__file__).resolve().parent
ASSEMBLY={'frozen.py':'6d3a00bfb732586f813858bc6948d728bf77c215502f7377343c04ef1bc15318',
          'paths.py':'a8d633177e1912e390047788b5fd660d83cb9c8557febc2fc728997c1763e2ed'}
ARCHIVES=('e6','abs_occ','abs_uni','adam','anchor_occ','anchor_uni','r3')
def digest(x):return hashlib.sha256(x).hexdigest()
def pack(d):return (json.dumps(d,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode()
def save(name,obj):
    path=HERE/name
    payload=pack(obj)
    assert path.name==name and len(payload)<90000
    if path.is_file():assert path.read_bytes()==payload,name
    else:
        with path.open('xb')as out:out.write(payload)
    print(name,len(payload),digest(payload)[:16],flush=True)


def open_train():
    folder=Path(sys.argv[2])if len(sys.argv)>2 else HERE.parent/'e6_gain'
    assert __debug__ and sys.dont_write_bytecode
    for p,h in ASSEMBLY.items():assert digest((folder/p).read_bytes())==h
    sys.path.insert(0,str(folder))
    import paths,frozen
    assert Path(paths.__file__).resolve()==(folder/'paths.py').resolve()
    assert Path(frozen.__file__).resolve()==(folder/'frozen.py').resolve()
    f=frozen.Frozen(Path(sys.argv[1]))
    return f,paths.WorldBank(f)


def tensors(model):
    n=model['network']
    return [np.asarray(n[k],dtype=float)for k in ('w1','b1','w2','b2')]


def front(model):
    w,b,_,_=tensors(model)
    return np.column_stack((w,b))


def head(model):
    _,_,w,b=tensors(model)
    return np.column_stack((w,b))


def merge(parent,t,u):
    h=copy.deepcopy(parent)
    h['network']=dict(w1=t[:,:85].tolist(),b1=t[:,85].tolist(),
                      w2=u[:,:48].tolist(),b2=u[:,48].tolist())
    return h


def combo(f):
    item=copy.deepcopy(f.q)
    for key in ('w2','b2'):item['network'][key][3]=f.b['network'][key][3]
    assert digest(pack(item))==f.e.COMBO_CANONICAL
    return item


def siblings(f):
    sys.path.insert(0,str(HERE.parent/'e6_circuit_blind'))
    from harness import load
    models={'E6':f.parent,'Q46':f.q,'B17':f.b}
    pins={}
    for k in ARCHIVES:
        obj,pin=load(k)
        pins[k]=pin
        assert all(obj[z]==f.parent[z]for z in ('core','coordinates','confusion'))
        assert np.array_equal(front(obj),front(f.parent))
        if k=='e6':assert np.array_equal(head(obj),head(f.parent))
        else:models[k]=obj
    assert len({digest(pack(m['network']))for m in models.values()})==len(models)
    return models,pins


def matrix(f,w):
    sys.path.insert(0,str(HERE.parent/'e6_circuit_blind'))
    from decode import features
    p=f.parent
    T={(r['dt'],r['drive']):np.asarray(r['matrix'])for r in p['core']['tables']}
    confusion=np.asarray(p['confusion'])
    policy=w.Policy(p)
    W,b,V,c=tensors(p)
    X=[]
    for i,key in enumerate(f.keys):
        world,tag,pos=key.split(':')
        assert tag=='physical'
        o=w.entries[world][1]
        public,state=o['public'],o['states'][int(pos)]
        x=features(public,state,T,confusion)
        mass,bank,meta=policy.represent(public,state)
        assert np.array_equal(x,np.r_[meta,mass,bank])
        h=np.tanh(W@x+b)
        assert np.array_equal(np.r_[h,1.],f.H[i])
        z=V@h+c
        pred=policy.predict(public,state)
        assert np.array_equal(z[:3],pred['q'][1:4])
        assert tuple(map(F,pred['q']))==f.bank[key]['scores']
        assert f.bank[key]['original']==int(np.argmax(np.where(f.L[i],pred['q'],-np.inf)))
        X.append(x)
    return np.asarray(X)


def names(f):
    return np.array([int(k.split(':')[0])for k in f.keys])


def inspect(f,w):
    X=matrix(f,w)
    print('matrix',X.shape,flush=True)
    models,pins=siblings(f)
    print('profiles',len(models),flush=True)
    split=names(f)
    for n,sel in [('cal',split<64),('other',split>=64),('all',split>=0)]:
        y=X[sel]
        print(n,len(y),Counter(tuple(np.flatnonzero(l[1:4]).tolist())for l in f.L[sel]),
              'signs',np.sum(y[:,4:6]>0,axis=0).tolist(),
              'zero columns',np.flatnonzero(np.max(abs(y),axis=0)==0).tolist(),
              'rank',np.linalg.matrix_rank(np.column_stack((y,np.ones(len(y))))),
              np.linalg.svd(y,compute_uv=False)[-6:].tolist(),flush=True)
    print('heads',[(k,np.count_nonzero(head(m)!=head(f.parent)))for k,m in models.items()])
    print('support',len(f.bank),len(w.retain),len(f.edits),flush=True)


if __name__=='__main__':inspect(*open_train())
