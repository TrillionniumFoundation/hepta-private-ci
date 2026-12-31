"""Direct edit and replay of four pinned streams. CLI requires an empty experiment directory."""
from pathlib import Path
import argparse,importlib.util,json,sys,hashlib
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from radix import Clock,child,digest,direct,check
import sparse_read as sp
REF=json.loads((D/'BASE.json').read_bytes())
MODES=('clock','single','fixed','late','q16','shift')
ORDERS=(0,1,2,4,8)

def corpus_loader(path):
    check(digest(path.read_bytes())==REF['corpus'],'program')
    spec=importlib.util.spec_from_file_location('chapter',path)
    lib=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lib)
    return lib

def array_digest(*arrays):
    h=hashlib.sha256()
    for a in arrays:
        h.update(json.dumps([str(a.dtype),list(a.shape)],separators=(',',':')).encode())
        h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()

def sizes(x):
    return np.tile(np.arange(1,x.shape[1]+1),len(x))

def edit(c,lib,chapters,seed,folder):
    rng=np.random.default_rng(int(seed)+100000)
    rows=[lib.sample_batch(chapters,lib.SPLITS['train'],rng,8,64) for _ in range(100)]
    x,y=(np.stack(l) for l in zip(*rows))
    pin=array_digest(x,y)
    check(pin==REF['windows'][seed]['sha'],'training stream')
    x=x.reshape(-1,64)
    y=y.ravel()
    k,h=c.contexts(x)
    plain=direct(x)
    check(np.array_equal(k,plain),'temporal edit')
    raw=sp.weights(k,sizes(x),y)
    check(raw==sp.weights(plain,sizes(x),y),'shift edit')
    path=folder/(seed+'.col')
    with path.open('xb') as fp:fp.write(raw)
    blocks=sp.restore(path.read_bytes(),digest(raw))
    bi=sp.base(x.ravel(),y,c.alpha)
    return bi,dict(windows=pin,bytes=len(raw),coefficients=[len(b) for b in blocks],
                   increments=[int(b['value'].sum()) for b in blocks],
                   state=h,history=digest(k.tobytes()),bigram=digest(bi.tobytes()),
                   file=digest(raw),equal_shift_weights=True)

def pack(c,batches):
    data=[[],[],[]]
    history={m:[] for m in MODES}
    traces={m:hashlib.sha256() for m in MODES[:-1]}
    for width in sorted(set(x.shape[-1] for x,_ in batches),reverse=True):
        group=[row for row in batches if row[0].shape[-1]==width]
        x,y=(np.vstack(v) for v in zip(*group))
        for col,z in zip(data,(x.ravel(),y.ravel(),sizes(x))):col.append(z)
        for mode in traces:
            k,h=c.contexts(x,mode)
            history[mode].append(k)
            traces[mode].update(bytes.fromhex(h))
        history['shift'].append(direct(x))
    x,y,n=(np.concatenate(z) for z in data)
    keys={m:np.hstack(history[m]) for m in MODES}
    err={m:np.count_nonzero(keys[m]!=keys['shift'],axis=1).tolist() for m in MODES[:-1]}
    check(not any(err['clock']),'exact byte history')
    detail=dict(count=len(n),stream=array_digest(x,y,n),states={m:h.hexdigest() for m,h in traces.items()},
                eligible=[int((n>=i).sum()) for i in range(1,9)],context_errors=err)
    return (x,y,n,keys),detail

def evaluate(c,batch,bi,head,expected):
    x,y,n,keys=batch
    names=['uniform','hand','bigram']+['d'+str(d) for d in ORDERS]+list(MODES[1:])
    stats={name:sp.Summary() for name in names}
    longest=[]
    for start in range(0,len(n),2048):
        s=slice(start,start+2048)
        count=len(n[s])
        stats['uniform'].add(np.full((count,256),1/256.),y[s])
        stats['hand'].add(np.broadcast_to(c.manual,(count,256)),y[s])
        stats['bigram'].add(bi[x[s]],y[s])
        for d,p,last in head.predict(keys['clock'][:,s],n[s],ORDERS):
            stats['d'+str(d)].add(p,y[s])
        longest.append(last.copy())
        for mode in MODES[1:]:
            _,q,_=next(head.predict(keys[mode][:,s],n[s]))
            if mode=='shift':check(np.array_equal(p,q),'all class probabilities')
            stats[mode].add(q,y[s])
    scores={m:t.finish() for m,t in stats.items()}
    control=scores['bigram']
    check(np.max(np.abs(np.array([control[k] for k in ['brier','nll','accuracy']])-expected))<1e-11,'old control')
    check(scores['d8']==scores['shift'],'shift scores')
    last=np.concatenate(longest)
    bins={name:{arm:stats[arm].finish(mask) for arm in ['bigram','d8']}
          for name,mask in [('0-2',last<3),('3-5',(last>=3)&(last<6)),('6-8',last>=6)]}
    return dict(scores=scores,strata=bins,longest=np.bincount(last,minlength=9).tolist())

def run(source,dependency,folder,physical=None):
    folder.mkdir(exist_ok=False)
    lib=corpus_loader(dependency)
    check(source.stat().st_size==174311,'edition')
    chapters,info=lib.load_book(source,REF['source'])
    _,_,raw,parent=child(physical)
    c=Clock(raw)
    seeds=REF['windows']
    edits={s:edit(c,lib,chapters,s,folder) for s in seeds}
    print('edited',len(edits),file=sys.stderr,flush=True)
    result=dict(controller=parent,source=REF['source'],times=c.dt.tolist(),equilibria=c.eq.tolist(),
                edits={s:v[1] for s,v in edits.items()},scores={})
    for split,count in [('validation',26149),('test',23638)]:
        data,receipt=pack(c,list(lib.evaluation_batches(chapters,lib.SPLITS[split],8,64)))
        check(len(data[0])==count,'coverage')
        rows={}
        for s,(bi,rec) in edits.items():
            head=sp.Sparse(sp.restore((folder/(s+'.col')).read_bytes(),rec['file']),c.alpha)
            rows[s]=evaluate(c,data,bi,head,seeds[s]['previous']['bigram_matched_windows'][split])
            print(split,s,file=sys.stderr,flush=True)
        means={arm:{m:float(np.mean([v['scores'][arm][m] for v in rows.values()])) for m in ('brier','nll','accuracy')}
               for arm in rows['2941']['scores']}
        result['scores'][split]=dict(receipt=receipt,means=means,runs=rows)
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('source','dependency','folder'):p.add_argument(k,type=Path)
    p.add_argument('--physical',type=Path)
    print(json.dumps(run(**vars(p.parse_args())),sort_keys=True,allow_nan=False,indent=1))
