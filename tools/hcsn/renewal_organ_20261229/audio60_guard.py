"""Additional external transfer check. The original AudioMNIST arms stay unchanged."""
import sys,json,time
from pathlib import Path
from hashlib import sha256
import numpy as np
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
import phone_guards as g
import audio60_transfer as a
from sem_frozen import file_sha,grade,lock_weights
from phase_core import check
ROOT=Path(__file__).resolve().parent
ARMS=('parent','spectrum','blind','positive','round4','negative1','negative4')
KEYS=ROOT/'audio60_steps.json'

def parameters():
    out=json.loads(KEYS.read_bytes())
    check(set(out)==set(ARMS),'rows')
    fields={}
    for k in ARMS:
        merged=g.merge(*g.endpoints(),out[k]['steps'])
        raw=json.dumps(dict(steps=out[k]['steps'],rows=merged.tolist()),separators=(',',':')).encode()
        check(sha256(raw).hexdigest()==out[k]['digest'],'Q31 '+k)
        fields[k]=out[k]['steps']
    return fields

def sources():
    return dict(a.sources(),self=file_sha(Path(__file__)),guard=file_sha(Path(g.__file__)),configs=file_sha(KEYS))
def capture(archive,library,out):
    start=time.monotonic()
    r=parameters()
    lib=g.runtime(library)
    pins=json.loads(a.PINS.read_bytes())
    out.mkdir(mode=0o700)
    votes={k:[] for k in ARMS}
    with zipfile.ZipFile(archive) as z:
        for sp,h in sorted(pins.items()):
            signals=a.read_group(z,sp,h)
            v=a.ev.features(signals)
            x=g.f.quantize(np.column_stack((v/4.,np.ones(len(v)))))
            for k in ARMS:votes[k].append(g.dispatch(lib,x,r[k]))
    lock_weights(out/'votes.npz',{k:np.concatenate(v) for k,v in votes.items()})
    summary=dict(program=sources(),seconds=time.monotonic()-start,identities=json.loads(KEYS.read_bytes()),
        weights_fixed=True,votes=file_sha(out/'votes.npz'),native_classifications=30000*len(ARMS))
    with (out/'seal.json').open('x') as f:json.dump(summary,f,sort_keys=True,allow_nan=False)
    return dict(capture=summary,pin=file_sha(out/'seal.json'))
def compare(A,B,y):
    good=A==y
    old=B==y
    n=good.reshape(60,-1).sum(1)-old.reshape(60,-1).sum(1)
    return dict(wins=int((good&~old).sum()),losses=int((~good&old).sum()),flips=int((A!=B).sum()),
        speakers_better=int((n>0).sum()),speakers_worse=int((n<0).sum()),worst_delta=int(n.min()))
def evaluate(out,pin,prior,mainpin):
    check(file_sha(out/'seal.json')==pin and file_sha(prior/'seal.json')==mainpin,'pins')
    cap=json.loads((out/'seal.json').read_bytes())
    first=json.loads((prior/'seal.json').read_bytes())
    check(cap['program']==sources() and file_sha(out/'votes.npz')==cap['votes'],'new files')
    with np.load(out/'votes.npz',allow_pickle=False) as f:vs={k:f[k] for k in ARMS}
    names=[]
    shifts={'full':0,'spectrum':0}
    for i in range(60):
        sp='%02d'%(i+1)
        p=prior/('pred_'+sp+'.npz')
        check(file_sha(p)==first['files'][p.name],'source prediction')
        names.extend(sorted((f'{k}_{sp}_{j}.wav' for k in range(10) for j in range(50)),
                            key=lambda s:sha256(s.encode('ascii')).digest()))
        with np.load(p,allow_pickle=False) as f:
            for k,v in [('full','parent'),('spectrum','spectrum')]:
                shifts[k]+=int((f[k]!=vs[v][i*500:(i+1)*500]).sum())
    y=np.array([int(n[0]) for n in names])
    check(all(v.shape==y.shape==(30000,) and v.min()>=0 and v.max()<10 for v in vs.values()),'coverage')
    metrics={k:grade(v,y) for k,v in vs.items()}
    checks={}
    for key in ARMS[2:]:
        a0=vs[key]
        checks[key]={k:compare(a0,vs[k],y) for k in ('parent','spectrum','positive','round4','negative1')}
        checks[key]['beats_endpoints']=all(metrics[key][m]>metrics[k][m] for m in ('correct','macro')
                                         for k in ('parent','spectrum'))
    return dict(pin=pin,mainpin=mainpin,grades=metrics,projection_changes=shifts,
        comparisons=checks,passes=checks['negative4']['beats_endpoints'],
        better_than_first=all(metrics['negative4'][m]>metrics['negative1'][m] for m in ('correct','macro')))
if __name__=='__main__':
    if sys.argv[1]=='capture':
        obj=capture(*(Path(p).resolve() for p in sys.argv[2:]))
    elif sys.argv[1]=='grade':
        obj=evaluate(Path(sys.argv[2]),sys.argv[3],Path(sys.argv[4]),sys.argv[5])
    else:raise ValueError('mode')
    print(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False))
