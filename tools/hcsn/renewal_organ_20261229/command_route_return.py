"""Diagnostic legacy-source replay with fast follow-up via a private feature bank."""
import sys,time,json,zipfile
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import command_route as r
import command_return as z
from command_route import check,file_sha,lock_weights,c
from command_return import a,ds,g
from hashlib import sha256
PREVIOUS='760912036274940b168bcc66b3566e715ed0ac515e32c60a1b1ee5e4c941db93'
ROUTE='a709dce59deccfc125b9ad2fb6b73c511ae3331f1d7bbbae20127b8582a5ec6d'
NAMES=('global','winner','pair','ordered','nested_winner')
def load_matrices(root):
    path=root/'routed01'
    check(file_sha(path/'seal.json')==ROUTE,'lock')
    m=json.loads((path/'seal.json').read_bytes())
    check(file_sha(path/'routes.npz')==m['tables'],'routes')
    with np.load(path/'routes.npz',allow_pickle=False) as f:
        return {k:(f[k+'_keys'],f[k+'_body'][-1]) for k in NAMES}
def views(root,order):
    def x(w):
        v=g.ev.features(w)
        return g.f.quantize(np.column_stack((v/4.,np.ones(len(v)))))
    pins=json.loads(a.PINS.read_bytes())
    with zipfile.ZipFile(root/('audio60_'+a.COMMIT+'.zip')) as f:
        matrix=np.vstack([x(a.read_group(f,i,h)) for i,h in sorted(pins.items())])
    corpus,parts=z.rebuild(root,json.loads(order.read_bytes()))
    return {'audio':matrix,**{k:x(ds.signals(corpus,n)) for k,n in parts.items()}}
def run(root,order,library,out):
    start=time.monotonic()
    out.mkdir(mode=0o700)
    lib=g.runtime(library)
    previous=root/'gsv2back1'
    check(file_sha(previous/'seal.json')==PREVIOUS,'restore')
    m=json.loads((previous/'seal.json').read_bytes())
    check(m['votes']==file_sha(previous/'votes.npz'),'frozen')
    w=z.models(root/'gsv2cap1',m['model_pin'])
    parent=w['negative1']
    pages=load_matrices(root)
    xs=lock_weights(out/'features.npz',views(root,order))
    elapsed=time.monotonic()-start
    votes={}
    with np.load(previous/'votes.npz',allow_pickle=False) as old:
        for name,x in xs.items():
            scores=r.dispatch(lib,x,parent)
            routes,orig,_=r.routes(scores)
            prefix=name+'_'
            votes[prefix+'negative1']=orig
            votes[prefix+'bias4']=r.dispatch(lib,x,w['bias4']).argmax(1)
            for tag in ('negative1','bias4'):
                key=prefix+tag
                check(np.array_equal(votes[key],old[key]),'frozen decision')
            for k,(ids,table) in pages.items():
                votes[prefix+k]=r.predict(lib,x,parent,routes[k.removeprefix('nested_')],ids,table)
    check(sum(map(len,votes.values()))==231000,'native')
    lock_weights(out/'votes.npz',votes)
    m=dict(prior=PREVIOUS,route=ROUTE,native=231000,unchanged=66000,script=file_sha(Path(__file__)),
        route_source=r.src(),input=file_sha(out/'features.npz'),predictions=file_sha(out/'votes.npz'),
        feature_seconds=elapsed,cpu_only=True,seconds=time.monotonic()-start)
    with (out/'seal.json').open('x') as f:json.dump(m,f,sort_keys=True)
    return dict(pin=file_sha(out/'seal.json'),receipt=m)

def evaluate(root,order,out,pin):
    check(file_sha(out/'seal.json')==pin,'prior seal')
    m=json.loads((out/'seal.json').read_bytes())
    check(m['script']==file_sha(Path(__file__)) and m['route_source']==r.src()
          and file_sha(out/'votes.npz')==m['predictions'],'grades')
    corpus,parts=z.rebuild(root,json.loads(order.read_bytes()))
    truth={k:ds.truth(corpus,n) for k,n in parts.items()}
    names=[]
    for i in range(60):
        names+=sorted((f'{d}_{i+1:02d}_{j}.wav' for d in range(10) for j in range(50)),
                   key=lambda k:sha256(k.encode('ascii')).digest())
    truth['audio']=(np.array([int(k[0]) for k in names]),np.repeat(np.arange(60),500))
    grades={}
    with np.load(out/'votes.npz',allow_pickle=False) as z0:
        for name,(y,sp) in truth.items():
            _,groups=np.unique(sp,return_inverse=True)
            vs={k:z0[name+'_'+k] for k in ('negative1','bias4',*NAMES)}
            d=r.report(dict(origin=vs['negative1'],**vs),y,groups)
            del d['origin']
            for k,u in d.items():
                old=vs['negative1']==y
                hit=vs[k]==y
                net=np.bincount(groups,weights=(~old&hit).astype(int)-2*(old&~hit))-5
                u.update(net=int(net.sum()),positive=int((net>0).sum()),minimum=int(net.min()))
            grades[name]=d
    def improves(name):
        t=grades[name]
        return t['ordered']['minimum']>0 and all(t['ordered'][k]>t[other][k] for k in ('correct','macro')
            for other in ('negative1','global'))
    return dict(pin=pin,scores=grades,passes=all(map(improves,['audio','B'])),
          lossless=all(grades[t]['ordered']['losses']==0 for t in ['audio','B']))
if __name__=='__main__':
    a0=sys.argv[2:]
    if sys.argv[1]=='capture':v=run(*map(Path,a0))
    elif sys.argv[1]=='grade':v=evaluate(*(Path(s) for s in a0[:3]),a0[3])
    else:raise ValueError('mode')
    print(json.dumps(v,sort_keys=True,indent=1))
