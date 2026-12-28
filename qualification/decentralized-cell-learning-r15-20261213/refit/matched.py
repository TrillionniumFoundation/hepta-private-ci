"""Matched CE optimization and paired evaluation for the exploratory gate edit."""
import base64
import zlib
from hybrid import d,np,X,Y,y,design,L,HERE,time,Path,csv,sys,random,tempfile,hashlib,json,gates,library,tune

def recover(out):
    raw=(out/'matched.z.b64').read_bytes()
    arr=np.frombuffer(zlib.decompress(base64.b64decode(raw)),dtype='u1').reshape(3,5,len(y))
    rows=list(csv.DictReader((out/'matched.csv').open()))
    assert len(rows)==300
    _,groups=np.unique(d.owner,return_inverse=True)
    rng=np.random.default_rng(712)
    n=len(np.unique(groups))
    ix=rng.integers(n,size=(10000,n))
    ref=(arr[:,3]==y).mean(axis=0)
    denom=np.bincount(groups)[ix].sum(axis=1)
    result={}
    for k,name in enumerate(['cold4','cold8','cold16','gate4','gate8']):
        ns=[]
        for j,seed in enumerate([13,17,23]):
            rr=[r for r in rows if r['name']==name and r['seed']==str(seed)]
            assert sorted(int(r['fold']) for r in rr)==list(range(20))
            assert sum(int(r['hits']) for r in rr)==(arr[j,k]==y).sum()
            ns.append(sum(int(r['cpu_ns']) for r in rr))
        equal=arr[:,k]==y
        diff=ref-equal.mean(axis=0)
        boot=np.bincount(groups,weights=diff)[ix].sum(axis=1)/denom
        result[name]=dict(hits=equal.sum(1).tolist(),nonempty=(equal&(y!=0)).sum(1).tolist(),
                         extra=((arr[:,k]!=0)&(y==0)).sum(1).tolist(),accuracy=float(equal.mean()),
                         gate4_minus=np.r_[diff.mean(),np.quantile(boot,[.025,.975])].tolist(),
                         cpu_ms=float(np.median(ns)/1e6))
        print(name,round(result[name]['accuracy'],6),round(result[name]['cpu_ms'],3))
    return json.dumps(result,indent=2,sort_keys=True)+'\n'

def trial(out):
    rng=random.Random(517)
    predictions=np.zeros((3,5,len(y)),dtype='u1')
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        engine=library(tmp)
        for j,seed in enumerate([13,17,23]):
            for f,blocks,te in d.splits(True):
                tr=np.concatenate(blocks)
                methods=list(enumerate(['cold4','cold8','cold16','gate4','gate8']))
                rng.shuffle(methods)
                for k,name in methods:
                    before=time.process_time_ns()
                    if name.startswith('cold'):
                        r=np.random.default_rng(seed)
                        a=r.normal(size=(62,48))*np.sqrt(2/62)
                        # tune multiplies the initial head by 4. Preserve the usual random SD.
                        b=r.normal(size=(110,27))/np.sqrt(110)/4
                    else:
                        a,b,_=gates.fit(tr,27,engine,2)
                    A,B=tune(np.column_stack((X[tr],np.ones(len(tr)))),Y[tr],a,b,int(name[4:]),True,seed)
                    delta=time.process_time_ns()-before
                    x=np.column_stack((X[te],np.ones(len(te))))
                    p=(design(x,A)@B).argmax(axis=1)
                    predictions[j,k,te]=p
                    rows.append([seed,f,name,int((p==y[te]).sum()),delta,hashlib.sha256(p.tobytes()).hexdigest()])
            print(seed,flush=True)
    with (out/'matched.csv').open('w') as fd:
        w=csv.writer(fd,lineterminator='\n')
        w.writerow('seed,fold,name,hits,cpu_ns,prediction'.split(','))
        w.writerows(rows)
    (out/'matched.z.b64').write_text(base64.b64encode(zlib.compress(predictions.tobytes(),9)).decode()+'\n')
    (out/'matched.json').write_text(recover(out))

if __name__=='__main__':
    if '--verify' in sys.argv:
        assert recover(HERE)==(HERE/'matched.json').read_text()
    else:
        trial(Path(sys.argv[1]) if len(sys.argv)>1 else HERE)
