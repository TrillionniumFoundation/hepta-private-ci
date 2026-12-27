"""Supervised end-to-end audiovisual summary benchmark, using the frozen R10 split."""
import run
import argparse
import csv
import hashlib
import time
import numpy as np
from pathlib import Path
from encoder import Encoder
from hx_table import typed_table

MODES = ('hx_safe','hx_fixed','hx_no_run','lif','tanh','transformer')
DIGEST = '34ae92f242d65289ad5c8b2ed0e3f06b880a4b77f648cbc004e2a6a9d083f176'
TR, VA, TE = slice(575),slice(575,767),slice(767,1307)
SUBSETS = {'all':(slice(None),20),'familiar':(slice(324),12),'new':(slice(324,None),8)}


def read_data(path):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError('Expected the frozen CREMA-D 1,307-row audiovisual summary.')
    a = np.frombuffer(data,dtype='u1').reshape(1307,243)
    actor = a[:,0].astype(int)
    y = a[:,2].astype(int)
    x = a[:,3:].reshape(-1,12,20).astype('f')
    mu,sd=x[TR].mean(axis=(0,1)), x[TR].std(axis=(0,1))
    x = np.clip((x-mu)/np.maximum(sd,1.),-5.,5.)
    for sl,expected in [(TR,range(48)),(VA,range(48,64)),(TE,range(64,91))]:
        assert np.array_equal(np.unique(actor[sl]), list(expected))
    for sl,count in SUBSETS.values():
        assert np.all(np.bincount(actor[TE][sl]-64)==count)
    assert x.shape == (1307,12,20) and y.max() == 3
    return x,y,actor


def train(x,y,mode,seed):
    model = Encoder(mode,seed,n_in=20,steps=12,n_out=4)
    batches = (len(x[TR])+run.BS-1)//run.BS
    count = -1
    best = np.inf
    checkpoint = None
    epoch = None
    losses = []

    def watch(net):
        nonlocal count,best,checkpoint,epoch
        count += 1
        if count and count % batches == 0:
            val = net.loss(x[VA],y[VA])[0]
            assert np.isfinite(val)
            losses.append(val)
            if val < best:
                best = val
                epoch = count // batches
                checkpoint = {k:p.copy() for k,p in net.p.items()}

    elapsed = run.fit(model,x[TR],y[TR],seed,constraint=watch)
    assert len(losses) == run.EPOCHS and np.argmin(losses)+1 == epoch
    model.p = checkpoint
    assert model.loss(x[VA],y[VA])[0] == best
    row = dict(mode=mode,seed=seed,parameters=sum(p.size for p in model.p.values()),
               epoch=epoch,validation_ce=best,fit_with_validation_s=elapsed)
    return model,row,losses


def score(saved,x,y,actor):
    actors,records=[],[]
    ids=np.unique(actor)
    for model,row in saved:
        ce,z = model.loss(x,y)
        hits = (z.argmax(1) == y)
        by_actor = []
        for person in ids:
            counts = {key:int(hits[sl][actor[sl]==person].sum()) for key,(sl,_) in SUBSETS.items()}
            assert counts['all'] == counts['familiar']+counts['new']
            by_actor.append(dict(mode=row['mode'],seed=row['seed'],actor=int(person),**counts))
        actors.extend(by_actor)
        records.append(dict(**row,test_ce=ce,**{key:float(hits[sl].mean()) for key,(sl,_) in SUBSETS.items()}))
    return records,actors


def write_csv(dest,name,rows):
    with (dest/('av_'+name+'.csv')).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def summary(records,actors):
    rng = np.random.default_rng(20186)
    index = rng.integers(27,size=(20000,27))
    counts = {(r['mode'],int(r['seed']),int(r['actor'])):r for r in actors}
    assert len(counts) == len(actors) == 27*len(MODES)*len(run.SEEDS)
    means,pairs=[],[]
    for key,(_,n) in SUBSETS.items():
        actor_rates={}
        for mode in MODES:
            scores=np.array([[int(counts[mode,seed,person][key]) for person in range(64,91)]
                             for seed in run.SEEDS])
            assert np.min(scores)>=0 and np.max(scores)<=n
            rates = scores / n
            rows = [next(r for r in records if r['mode']==mode and int(r['seed'])==s)
                    for s in run.SEEDS]
            np.testing.assert_allclose(rates.mean(1),[float(r[key]) for r in rows],rtol=0,atol=1e-12)
            actor_rates[mode] = rates.mean(0)
            lo,hi=np.quantile(actor_rates[mode][index].mean(1),[.025,.975])
            means.append(dict(mode=mode,subset=key,acc=rates.mean(),
                              seed_sd=rates.mean(1).std(ddof=1),actor_lo=lo,actor_hi=hi,
                              fit_with_validation_s=np.mean([float(r['fit_with_validation_s']) for r in rows])))
        for ref in MODES[1:]:
            delta=(actor_rates['hx_safe']-actor_rates[ref])*100.
            lo,hi=np.quantile(delta[index].mean(1),[.025,.975])
            tol=1e-10
            pairs.append(dict(candidate='hx_safe',reference=ref,subset=key,
                              diff_pp=delta.mean(),lo_pp=lo,hi_pp=hi,
                              wins=int(np.sum(delta>tol)),ties=int(np.sum(np.abs(delta)<=tol)),
                              losses=int(np.sum(delta < -tol))))
    return means,pairs


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('path',type=Path,nargs='?',help='Frozen clips.u8 path')
    parser.add_argument('--output',type=Path,default=run.ROOT)
    parser.add_argument('--check',action='store_true',help='Recompute summaries without model training')
    args=parser.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    def load(name):
        with (args.output/('av_'+name+'.csv')).open() as f:
            return list(csv.DictReader(f))
    if args.check:
        records,actors,trace=map(load,('trials','actors','validation'))
        assert len(records)==len(trace)==len(run.SEEDS)*len(MODES)
        for row,t in zip(records,trace):
            assert (row['mode'],row['seed'])==(t['mode'],t['seed'])
            vals=np.array([float(t[f'epoch_{i}']) for i in range(1,run.EPOCHS+1)])
            assert np.argmin(vals)+1 == int(row['epoch']) and vals.min()==float(row['validation_ce'])
        means,pairs=summary(records,actors)
        for name,data in [('summary',means),('pairs',pairs)]:
            old=load(name)
            assert len(old)==len(data)
            for prev,now in zip(old,data):
                for k,v in now.items():
                    if isinstance(v,str):
                        assert prev[k]==v
                    else:
                        np.testing.assert_allclose(float(prev[k]),v,rtol=0,atol=1e-10)
        print('Validation selections and 27-actor summaries verified.')
        return
    if args.path is None:
        parser.error('Pass the path to clips.u8 or use --check')
    x,y,actors=read_data(args.path)
    typed_table('first_passage',np.dtype('float32'))
    saved,trace=[],[]
    for seed in run.SEEDS:
        for name in np.random.default_rng(seed).permutation(MODES):
            model,row,losses=train(x,y,str(name),seed)
            saved.append((model,row))
            trace.append(dict(mode=name,seed=seed,**{f'epoch_{i+1}':v for i,v in enumerate(losses)}))
            print(seed,name,row['epoch'],round(row['validation_ce'],4),
                  round(row['fit_with_validation_s'],3),flush=True)
    # Select all 30 checkpoints before accessing test features or labels for scoring.
    records,actors=score(saved,x[TE],y[TE],actors[TE])
    means,pairs=summary(records,actors)
    for name,rows in [('trials',records),('actors',actors),('validation',trace),
                      ('summary',means),('pairs',pairs)]:
        write_csv(args.output,name,rows)
    for r in pairs:
        print(r)


if __name__=='__main__':
    main()
