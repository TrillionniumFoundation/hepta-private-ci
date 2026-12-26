"""Closed-loop holdout, isolated audit of failed candidates and CPU costs."""
from __future__ import annotations
from circuit import (online, stream, write, encode, score, decide, save, load, reference,
                     eligible, sha256, HERE, json)
import train as fit
import run as sch
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import time
import sys
import numpy as np

if not __debug__:
    raise RuntimeError('run without -O')
assert sha256((HERE/'PROTOCOL.md').read_bytes()).hexdigest() == '8f83a5ee06d88513b0375c44835802c1984a6facee14b07c7f51fcba9f420ebd'
assert sha256((HERE.parent/'schedule_e6/run.py').read_bytes()).hexdigest() == 'fccac97a30f2ae449b173b09f82996fa832eed8d81b0d7465158673a740af0b4'
ev,e = sch.ev,sch.e
SEED,DRAW,ORDER = 53419987321,53419987322,53419987323
MODELS = ('rule','written','bp','bp_bias','hard_bp')
ARMS = ('e6','streaming','legacy',*MODELS,'bp_fallback')
CPU_MODES = ('streaming','legacy',*MODELS)


def admit(blob,table):
    """Check the actual serialized readout. Return no candidate on a failed proof."""
    w = load(blob)
    info = fit.certify(w,table)
    return w if info['accepted'] else None


def freeze():
    data = json.loads((HERE/'training.json').read_bytes())
    assert all(sha256((HERE/k).read_bytes()).hexdigest()==sig for k,sig in data['sources'].items())
    base = data['seeds'][0]
    assert base['seed']==fit.SEEDS[0]
    table = fit.domain()
    weights, accepted = {'rule':None},{}
    for name,receipt in dict(written=data['written'],**base['results']).items():
        blob = save(receipt['saved'])
        assert sha256(blob).hexdigest()==receipt['sha256']
        checked = admit(blob,table)
        assert (checked is not None)==receipt['accepted']
        accepted[name] = bool(checked)
        weights[name] = load(blob)
    assert weights['written']==write()
    return weights,accepted


def compute(p,mode,weights,accepted,audit=None):
    if mode=='streaming':
        return online.original.stream(p)
    if mode=='legacy':
        return online.stream(p)
    if mode=='bp_fallback':
        if not accepted['bp']:
            return online.original.stream(p)
        mode = 'bp'
    return stream(p,weights[mode],audit=audit)


def init(weights,accepted):
    global WEIGHTS,ACCEPTED
    WEIGHTS,ACCEPTED = weights,accepted


def paths(p):
    records,seal = [],[]
    counts = Counter(worlds=1)
    example = None
    for raw,state,label,_ in e.tree(p):
        counts['paths'] += 1
        events = sch.events(raw)
        actions = {'e6':sch.consume(sch.direct(p),events)}
        queries = {}
        for mode in ARMS[1:]:
            entries = []
            flow = compute(p,mode,WEIGHTS,ACCEPTED,entries)
            actions[mode] = sch.consume(flow,events)
            if mode in MODELS:
                queries[mode] = entries
        assert actions['e6'][-1][0][-1] == label
        assert actions['rule'] == actions['legacy'] == actions['written']
        assert actions['bp_fallback'] == actions['bp' if ACCEPTED['bp'] else 'streaming']
        for k in MODELS[1:]:
            assert [x for x,_ in queries[k]] == [x for x,_ in queries['rule']]
            if ACCEPTED[k]:
                assert queries[k] == queries['rule'] and actions[k] == actions['rule']
        counts['queries'] += len(queries['rule'])
        for row,pred in queries['bp']:
            counts['bp_rejected_structural'] += int(pred and not eligible(*row))
            counts['bp_higher_price'] += int(pred and eligible(*row)
                                            and row[0]!=row[1] and not reference(*row))
        result = [sch.physical(p,actions[k],events) for k in ARMS]
        _,fee_base,_ = result[0]
        old,fee_suffix,at = result[1]
        fee_optimal = result[2][1]
        assert fee_optimal <= fee_suffix <= fee_base
        for trace,paid,final in result[1:]:
            assert final['submitted'] == label-4 and len(trace)==len(old)
            assert sch.previous.comparable(final) == sch.previous.comparable(at)
            assert paid >= fee_optimal or float(fee_optimal-paid)<1.e-13
            assert final['charges'] >= result[2][2]['charges']-1.e-13
        assert result[2] == result[3] == result[4]
        bp_fee = result[ARMS.index('bp')][1]
        counts['bp_costlier_paths'] += int(bp_fee>fee_suffix)
        counts['bp_cheaper_paths'] += int(bp_fee<fee_suffix)
        counts['optimal_cheaper_paths'] += int(fee_optimal<fee_suffix)
        if example is None and float(bp_fee-fee_suffix)>1.e-5:
            example = dict(world=int(p['id'].split('/')[-1]),path=raw,queries=queries['bp'],
                           before=float(fee_suffix),after=float(bp_fee))
        fields = tuple((trace[-1],len(trace),fee) for trace,fee,_ in result)
        records.append((raw,fields))
        seal.append([raw,actions,[str(fee) for _,fee,_ in result]])
    return p,records,ev.digest([p,seal]),counts,example


def summarize(scored):
    tables = {}
    for law in ev.LAWS:
        values,failures = {},{}
        for j,name in enumerate(ARMS):
            dists = [ev.distribution(r[law],j) for r in scored]
            values[name] = ev.aggregate(dists)
            if name=='e6':
                continue
            if name=='streaming':
                ref = dists
            bad = Counter()
            for a,b in zip(ref,dists,strict=True):
                mean,calls,sl,fosd = ev.compare(a,b)
                assert calls and a[2]==b[2] and a[3]==b[3]
                bad['mean_drop'] += int(not mean)
                bad['cdf_fail'] += int(not fosd)
                bad['strong_fail'] += int(not (mean and calls and sl))
            failures[name] = dict(bad)
        assert values['written']==values['rule']==values['legacy']
        assert failures['written']['cdf_fail']==0
        tables[law] = {key:dict(metrics={k:float(v) for k,v in row.items()},
                               vs_streaming=ev.verdict(row,values['streaming']),
                               vs_rule=ev.verdict(row,values['rule']),
                               violations=failures.get(key)) for key,row in values.items()}
    return tables


def time_all(samples,weights,accepted,rounds):
    rng = np.random.default_rng(ORDER)
    block = 16
    assert len(samples)%block==0
    def run(k,batch):
        t = time.process_time_ns()
        for p,evs in batch:
            sch.consume(compute(p,k,weights,accepted),evs)
        return (time.process_time_ns()-t)/len(batch)/1.e3
    elapsed = {k:np.empty((rounds,len(samples)//block)) for k in CPU_MODES}
    for k in CPU_MODES:
        run(k,samples[:32])
    for i in range(rounds):
        rng.shuffle(samples)
        for j in range(len(samples)//block):
            batch = samples[j*block:(j+1)*block]
            for k in rng.permutation(CPU_MODES):
                elapsed[k][i,j] = run(k,batch)
    out = {}
    for k in CPU_MODES:
        avg = elapsed[k].mean(axis=1)
        out[k] = dict(median_us=float(np.median(avg)),round_us=avg.tolist(),
                      paired_vs_rule_us=float(np.median(avg-elapsed['rule'].mean(axis=1))))
    truth = list(fit.cases())
    per_call = {k:[] for k in MODELS}
    counts = Counter()
    for _ in range(3):
        rng.shuffle(truth)
        for k in rng.permutation(MODELS):
            w = weights[k]
            t = time.process_time_ns()
            count = sum(decide(w,r) for r in truth)
            per_call[k].append((time.process_time_ns()-t)/len(truth)/1.e3)
            assert counts.setdefault(str(k),count)==count
    return dict(rounds=rounds,n=len(samples),draw=DRAW,ordering=ORDER,block=block,service=out,
                single_us=per_call,single_swaps=dict(counts))


def run(smoke):
    w,accepted = freeze()
    s,n,m,rounds = (315569811,32,16,2) if smoke else (SEED,2048,512,7)
    base = e.worlds.sample(s,n,'written')
    known = {ev.signature(p) for ss,k in ((sch.SEED,2048),(ev.TEST,2048),(sch.previous.SEED,2048))
             for p in e.worlds.sample(ss,k,'seen')}
    assert not known.intersection(ev.signature(p) for p in base)
    pools = dict(iid=base,stress=list(map(ev.stress,base[:m])),
                 dense=[sch.dense(i,p) for i,p in enumerate(base[:m])])
    sources={name:sha256((HERE/name).read_bytes()).hexdigest() for name in
             ('circuit.py','train.py','audit.py','PROTOCOL.md','../schedule_e6/run.py')}
    tables,records = {},{}
    with ProcessPoolExecutor(3,initializer=init,initargs=(w,accepted)) as pool:
        for panel,worlds in pools.items():
            records[panel] = list(pool.map(paths,worlds,chunksize=10))
            counts = Counter()
            for rec in records[panel]:
                counts.update(rec[3])
            tables[panel] = dict(counts=dict(counts),plan=ev.digest([rec[2] for rec in records[panel]]),
                                 first_bp_loss=next((rec[4] for rec in records[panel] if rec[4]),None))
    seal = ev.digest([sources,w,accepted,tables])
    print('Sealed',seal,file=sys.stderr,flush=True)
    samples = []
    with ProcessPoolExecutor(3,initializer=ev.load_law) as pool:
        for panel,recs in records.items():
            scored = list(pool.map(ev.score,recs,chunksize=16))
            tables[panel]['scores'] = summarize(scored)
            if panel=='iid':
                for i,row in enumerate(scored):
                    rng = np.random.default_rng([DRAW,i])
                    choices = row['independent']
                    probs = np.array([float(r[1]) for r in choices])
                    j = int(rng.choice(len(choices),p=probs/probs.sum()))
                    samples.append((base[i],sch.events(choices[j][3])))
    trace = ev.digest([events for _,events in samples])
    return dict(smoke=smoke,seed=s,weights_seed=fit.SEEDS[0],sources=sources,accepted=accepted,
                selected_weights=ev.digest(w),archive=e.codec.pin(ev.E6),seal=seal,panels=tables,
                trace=trace,timing=time_all(samples,w,accepted,rounds),deployed=False)


if __name__=='__main__':
    assert sys.argv[1:] in ([],['--smoke'])
    print(json.dumps(run(bool(sys.argv[1:])),indent=2,sort_keys=True,allow_nan=False))
