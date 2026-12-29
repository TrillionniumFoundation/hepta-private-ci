"""Causal predict-then-reveal trial. Only source-order prefix feedback is allowed."""
from collections import Counter,defaultdict
from pathlib import Path
import hashlib,json,sys,tempfile
from time import perf_counter
import numpy as np
from controller import Native, Observer, PROFILES, check
from extract import ROOT, SRC, OPS
from field import SIZES,Field


def save(p,v):
    Path(p).write_text(json.dumps(v,indent=2,allow_nan=False,sort_keys=True)+'\n')


def scoring(prob,y,groups,repeated):
    p=prob[np.arange(len(y)),y]
    nll=-np.log(p)
    correct=prob.argmax(1)==y
    by={name:{'n':b-a,'correct':int(correct[a:b].sum()),
              'accuracy':float(correct[a:b].mean()),'nll':float(nll[a:b].mean())}
        for name,(a,b) in groups.items() if b>a}
    def sub(mask):
        return None if not np.any(mask) else dict(n=int(mask.sum()),mean_nll=float(nll[mask].mean()),
                     accuracy=float(correct[mask].mean()))
    return dict(n=len(y),correct=int(correct.sum()),mean_nll=float(nll.mean()),
        total_nll=float(nll.sum()),equal_file_nll=float(np.mean([x['nll'] for x in by.values()])),
        equal_file_accuracy=float(np.mean([x['accuracy'] for x in by.values()])),
        first=sub(~repeated),repeated=sub(repeated),sources=by)


def compare(scores,baseline,candidate='0.1B'):
    a=scores[candidate]['sources']
    b=scores[baseline]['sources']
    d={k:v['nll']-b[k]['nll'] for k,v in a.items()}
    rest=[np.mean([x for key,x in d.items() if key!=k]) for k in d] if len(d)>1 else []
    return dict(nll_difference=float(np.mean(list(d.values()))),
         win=sum(x<-1e-8 for x in d.values()),loss=sum(x>1e-8 for x in d.values()),
         tie=sum(abs(x)<=1e-8 for x in d.values()),
         omit_range=[float(min(rest)),float(max(rest))] if rest else None,
         by_source=d)


def trial(group,folder,op):
    panel=json.loads((ROOT/(group+'.json')).read_bytes())
    check(list(panel)==SRC[group],'wrong corpus or order')
    groups={}
    repeated=[]
    y=[]
    address=[]
    store=defaultdict(list)
    seen=Counter()
    evidence={}
    start=perf_counter()
    for name,rows in panel.items():
        obs=Observer(op)
        begin=len(y)
        seen[tuple((j,z) for no,j,z in rows)]+=1
        for no,j,label in rows:
            repeated.append(obs.seen[j].sum()>0)
            p=obs.predict(j)
            for field,v in p.items():
                store[field].append(v)
            address.append(j)
            y.append(label)
            obs.reveal(label)
        groups[name]=(begin,len(y))
        evidence[name]=obs.posterior.copy().tolist()
    direct_cost=perf_counter()-start
    check(len(y)>0,'empty corpus')
    store={k:np.array(v) for k,v in store.items()}
    y=np.asarray(y,int)
    counts=np.zeros((32,6),int)
    np.add.at(counts,(address,y),1)
    metadata={}
    dump=next(k for k,(a,b) in groups.items() if b>a)
    for size in SIZES:
        start=perf_counter()
        f=Field(size,op)
        inspections={}
        raw=[]
        for name,(a,b) in groups.items():
            f.reset()
            for i in range(a,b):
                raw.append(f.forecast(address[i],store['editor'][i]))
            inspections[name]=f.inspect()
            if name==dump:
                with (folder/(size+'.npz')).open('xb') as h:
                    np.savez_compressed(h,initial=f.original,terminal=f.W,targets=f.targets,
                        source=name,profile=size)
                with np.load(folder/(size+'.npz'),allow_pickle=False) as h:
                    check(np.array_equal(h['terminal'],f.W),'reload')
        probs=store[size]=np.array(raw)
        metadata[size]=dict(identity=f.identity,per_file=inspections,seconds=perf_counter()-start,
            max_probability_error=float(abs(probs-store['editor']).max()),
            choices_differ=int((probs.argmax(1)!=store['editor'].argmax(1)).sum()),
            hia_cumulative=dict(op.report) if op else None)
        print(size,metadata[size]['max_probability_error'],metadata[size]['choices_differ'],flush=True)
    for name,p in store.items():
        check(p.shape==(len(y),6) and (p>0).all() and np.allclose(p.sum(1),1.,atol=1e-12,rtol=0),name)
    metrics={k:scoring(v,y,groups,np.asarray(repeated,bool)) for k,v in store.items()}
    deltas={k:compare(metrics,k) for k in store if k not in SIZES}
    # Product-of-mixtures identity for each context in each file.
    bounds={}
    for name,rec in evidence.items():
        a,b=groups[name]
        logs=np.array(rec)
        maximum=logs.max(axis=1)
        exact=-float(np.sum(maximum+np.log(np.exp(logs-maximum[:,None]).mean(axis=1))))
        direct=-float(np.log(store['editor'][np.arange(a,b),y[a:b]]).sum())
        oracle=-float(maximum.sum())
        active=len(set(address[a:b]))
        check(abs(exact-direct)<1e-9 and direct<=oracle+active*np.log(8)+1e-9,'log-loss identity')
        bounds[name]=dict(loss=direct,oracle_by_context=oracle,active=active,
                upper_bound=oracle+active*np.log(8),identity_error=abs(exact-direct))
    save(folder/'metrics.json',dict(corpus=group,events=len(y),files=len(groups),ops=OPS,
        file_ranges=groups,empty=[k for k,r in panel.items() if not r],stored_terminal_file=dump,
        repeated_nonempty_sequences=sum(v-1 for k,v in seen.items() if k),
        context_counts=counts.tolist(),ambiguous=int(((counts>0).sum(1)>1).sum()),
        hindsight_fixed_ceiling=int(counts.max(1).sum()),metrics=metrics,
        comparators=deltas,posterior_bounds=bounds,observer_seconds=direct_cost))
    save(folder/'weight_audit.json',metadata)
    save(folder/'prediction_hashes.json',{k:hashlib.sha256(np.ascontiguousarray(
        v,dtype='<f8').tobytes()).hexdigest() for k,v in store.items()})
    # Public events and code allow exact regeneration. Store actual primary probabilities too.
    with (folder/'predictions.npz').open('xb') as h:
        np.savez_compressed(h,primary=store['0.1B'],direct=store['editor'],
                            contexts=np.array(address,dtype='u1'),labels=y.astype('u1'))
    for k,x in metrics.items():
        print(k,x['equal_file_nll'],x['correct'])


if __name__=='__main__':
    group=sys.argv[1]
    path=Path(sys.argv[2])
    path.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        trial(group,path,Native(tmp))
