"""File-balanced nested comparison on the second HIA panel."""
import argparse,tempfile,time
from collections import defaultdict
from hierarchy import *


def assess(panel,folder,op=None):
    a,b=split(panel)
    check(len(a)>=1 and len(b)>=2,'source split')
    unique={}
    for name in a:
        unique.setdefault(stream(panel[name]),name)
    unique_a=list(unique.values())
    overlap=[n for n in b if stream(panel[n]) in unique]
    y=causes(a,panel)
    start=time.perf_counter()
    train={k:programs(panel[k],op)[0] for k in a}
    pi=source_prior(a,train,y)
    dedup=source_prior(unique_a,train,y)
    init_cost=time.perf_counter()-start
    save(folder/'prior.json',dict(A=a,B=b,empty=[n for n in panel if not panel[n]],
      unique_A=unique_a,overlap_B=overlap,programs=PROGRAMS,initial=pi.tolist(),dedup=dedup.tolist(),
      init_seconds=init_cost,feedback_A=sum(len(v) for v in y.values()),feedback_B_for_init=0))
    ranges={}
    active={}
    seen=[]
    labels=[]
    js=[]
    out=defaultdict(list)
    tic=time.perf_counter()
    for name in b:
        seq=panel[name]
        bank,active[name]=programs(seq,op)
        gold=np.array([y for _,j,y in seq],int)
        values=variants(bank,gold,pi,dedup)
        current=set()
        start=len(labels)
        for _,j,y in seq:
            seen.append(j in current)
            current.add(j)
            js.append(j)
            labels.append(y)
        ranges[name]=(start,len(labels))
        for k,v in values.items():
            out[k].append(v)
    probs={k:np.concatenate(v) for k,v in out.items()}
    observer_cost=time.perf_counter()-tic
    audit={}
    for size in SIZES:
        t=time.perf_counter()
        f=Field(size,op)
        ledger={}
        physical=[]
        for name,(i,j) in ranges.items():
            f.reset()
            for k in range(i,j):
                physical.append(f.forecast(js[k],probs['inherited'][k]))
            ledger[name]=f.inspect()
            if name==b[0]:
                with (folder/(size+'.npz')).open('xb') as writer:
                    np.savez_compressed(writer,source=name,profile=size,targets=f.targets,
                       initial=f.original,terminal=f.W)
        z=probs[size]=np.stack(physical)
        margin=np.diff(np.sort(probs['inherited'],axis=1)[:,-2:],axis=1)[:,0]
        flip=(z.argmax(1)!=probs['inherited'].argmax(1))
        audit[size]=dict(ledger=ledger,identity=f.identity,elapsed=time.perf_counter()-t,
           max_probability_error=float(abs(z-probs['inherited']).max()),changes=int(flip.sum()),
           largest_changed_margin=float(margin[flip].max(initial=0)),
           hia_cumulative=dict(op.report) if op else None)
        print(size,audit[size]['max_probability_error'],audit[size]['changes'],flush=True)
    metrics={k:scoring(v,np.array(labels),ranges,np.array(seen)) for k,v in probs.items()}
    def paired(k,other):
        d={n:metrics[k]['sources'][n]['nll']-metrics[other]['sources'][n]['nll'] for n in b}
        leave=[np.mean([x for j,x in d.items() if i!=j]) for i in b]
        without_overlap=[v for j,v in d.items() if j not in overlap]
        return dict(nll_diff=float(np.mean(list(d.values()))),delta=d,
               omit=[float(min(leave)),float(max(leave))],wins=sum(x<-1e-8 for x in d.values()),
               without_overlap=float(np.mean(without_overlap)) if without_overlap else None)
    comparisons={k:paired('0.1B',k) for k in probs if k not in SIZES}
    physical_pass=comparisons['inherited']['nll_diff'] < -1e-5
    controller_pass=all(comparisons[k]['omit'][1]<0 for k in (*PROGRAMS,'reset'))
    save(folder/'report.json',dict(metrics=metrics,changes=comparisons,active_contexts=active,
         group_indices=ranges,events=len(labels),init_seconds=init_cost,observer_seconds=observer_cost,
         dense_evidence=physical_pass,controller_evidence=controller_pass,
         authorization='DENY_ALL',external_actions=0))
    save(folder/'physical.json',audit)
    with (folder/'observations.npz').open('xb') as f:
        np.savez_compressed(f,exact=probs['inherited'],primary=probs['0.1B'],
            reset=probs['reset'],classes=np.array(labels,dtype='u1'),keys=np.array(js,dtype='u1'))
    for k,v in metrics.items():
        print(k,v['equal_file_nll'],v['correct'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--source',type=Path)
    p.add_argument('--out',required=True,type=Path)
    args=p.parse_args()
    if args.source:
        data=extract(args.source)
        with (HERE/'panel.json').open('x') as f:
            f.write(json.dumps(data,separators=(',',':'))+'\n')
    panel=json.loads((HERE/'panel.json').read_bytes())
    check(list(panel)==json.loads((HERE/'sources.json').read_bytes())['holdout'],'panel')
    args.out.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        assess(panel,args.out,Native(tmp))
