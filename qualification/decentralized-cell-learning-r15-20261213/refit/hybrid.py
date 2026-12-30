"""After the same-shape trial. Compare edited starts with identical minibatch BP."""
from compare_heads import (d,np,X,Y,y,design,train,library,L,HERE,time,Path,csv,sys,
                           random,tempfile,hashlib,json,refit)
import gates

def tune(x,t,a,b,n,ce,seed):
    rng=np.random.default_rng(seed)
    # CE uses a fixed logit scale to start from the probability-like ridge scores.
    if ce:
        b*=4
    z=[a,b]
    m=[np.zeros_like(w) for w in z]
    v=[np.zeros_like(w) for w in z]
    step=0
    for e in range(n):
        ids=rng.permutation(len(x))
        for j in range(0,len(ids),512):
            ix=ids[j:j+512]
            u=x[ix]
            h=design(u,a)
            logits=h@b
            if ce:
                pred=np.exp(logits-logits.max(axis=1,keepdims=True))
                pred/=pred.sum(axis=1,keepdims=True)
            else:
                pred=logits
            error=(pred-t[ix])/len(ix)
            grads=[u.T@((error@b[62:].T)*(h[:,62:]>0)), h.T@error+(1. if ce else L)*b/len(x)]
            step+=1
            rate=(.004 if ce else .001)*(1-.85*e/max(n-1,1))*np.sqrt(1-.999**step)/(1-.9**step)
            for k,g in enumerate(grads):
                m[k]=.9*m[k]+.1*g
                v[k]=.999*v[k]+.001*g*g
                z[k]-=rate*m[k]/(np.sqrt(v[k])+1e-8)
    return a,b

def run(out):
    rng=random.Random(1515)
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        engine=library(tmp)
        for seed in [13,17,23]:
            for f,blocks,te in d.splits(True):
                tr=np.concatenate(blocks)
                candidates=['marginal','greedy','gate','random']
                rng.shuffle(candidates)
                for name in candidates:
                    start=time.process_time_ns()
                    if name=='gate':
                        a,b,used=gates.fit(tr,27,engine,2)
                    else:
                        a,b,_=train(name,tr,engine,seed)
                    base=time.process_time_ns()-start
                    todo=[(True,1),(True,4),(False,4)]
                    rng.shuffle(todo)
                    x=np.column_stack((X[te],np.ones(len(te))))
                    for ce,epochs in todo:
                        start=time.process_time_ns()
                        A,B=tune(np.column_stack((X[tr],np.ones(len(tr)))),Y[tr],
                                 a.copy(),b.copy(),epochs,ce,seed)
                        spent=time.process_time_ns()-start
                        pred=(design(x,A)@B).argmax(axis=1)
                        rows.append([seed,f,name,'ce' if ce else 'ls',epochs,base,spent,
                                     int((pred==y[te]).sum()),int(((pred==y[te])&(y[te]!=0)).sum()),
                                     int(((pred!=0)&(y[te]==0)).sum()),hashlib.sha256(pred.tobytes()).hexdigest()])
            print(seed,len(rows),flush=True)
    with (out/'hybrid.csv').open('w') as stream:
        w=csv.writer(stream,lineterminator='\n')
        w.writerow('seed,fold,init,objective,epochs,base_cpu,tune_cpu,hits,nonempty,extra,actions_sha256'.split(','))
        w.writerows(rows)
    (out/'hybrid.json').write_text(summary(out))

def summary(out):
    rows=list(csv.DictReader((out/'hybrid.csv').open()))
    assert len(rows)==720
    report={}
    for spec in sorted({(r['init'],r['objective'],r['epochs']) for r in rows}):
        val=[]
        for s in ['13','17','23']:
            chosen=[r for r in rows if r['seed']==s and (r['init'],r['objective'],r['epochs'])==spec]
            assert {int(r['fold']) for r in chosen}==set(range(20))
            val.append([sum(int(r[k]) for r in chosen) for k in ['base_cpu','tune_cpu','hits','nonempty','extra']])
        B=np.array(val)
        ns=np.median(B[:,:2].sum(1))
        key='-'.join(spec)
        report[key]=dict(hits=B[:,2:].tolist(),total_cpu_ms=ns/1e6)
        print(key,round(ns/1e6,2),round(B[:,2].mean()/len(y)*100,3))
    return json.dumps(report,indent=2,sort_keys=True)+'\n'

if __name__=='__main__':
    if '--verify' in sys.argv:
        assert summary(HERE)==(HERE/'hybrid.json').read_text()
    else:
        run(Path(sys.argv[1]) if len(sys.argv)>1 else HERE)
