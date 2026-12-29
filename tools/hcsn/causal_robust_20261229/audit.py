"""Audit published episode losses and compare prior-only controls on private copies."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from collections import defaultdict
from dataclasses import dataclass
import numpy as np
from scipy.special import softmax
from controls import History, H, K, Q, RHO, NLL_BOUND, effective, fixed, mixture, loss, pair, require

ROOT = Path(__file__).resolve().parent
def source(name):
    return ROOT.parent/f'causal_{name}_20261229'
sys.path.insert(0, str(source('editor')))
from editor import Family, Teacher, digest, K as original_k, Q as original_q
from trial import checked

PANELS = {'adaptive': [30, 50, 70, 90], 'body': [25, 45, 65, 85]}
M = ('M0', 'M1')


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_lock(folder):
    for seal in (folder/'LOCK.sha256').read_text().splitlines():
        code, name = seal.split()
        require(sha(folder/name)==code, name)


def ranges(raw):
    def marker(word):
        found = list(re.finditer(rb'\*\*\* *'+word+rb' OF (?:THIS |THE )?PROJECT GUTENBERG',raw.upper()))
        require(len(found)==1, 'boundary marker')
        return found[0].start()
    n = len(raw)
    start, end = marker(b'START'), marker(b'END')
    other = [(i*n//100,i*n//100+513) for i in (10,15)]
    intervals = {}
    for i in sorted(PANELS['adaptive']+PANELS['body']+[20,40,60,80]):
        a = n*i//100
        intervals[i] = [(a,a+2049),(a+2561,a+4610)]
    ordered = sorted(other+[v for pair_ in intervals.values() for v in pair_])
    require(all(b<=c for (_,b),(c,_) in zip(ordered,ordered[1:])) and ordered[-1][1] <= n, 'overlap')
    require(all(start+256<=intervals[i][0][0] and intervals[i][1][1]<=end
                for i in PANELS['body']), 'body bounds')
    return intervals, dict(end=end, start=start, min_gap=min(c-b for (_,b),(c,_) in zip(ordered,ordered[1:])),
                           after_end=[i for i in intervals if intervals[i][1][0]>=end],
                           crosses_end=[i for i in intervals if intervals[i][1][0]<end<intervals[i][1][1]],
                           support_ends_late=[i for i in intervals if intervals[i][0][1]>end])


def windows(raw, interval):
    start, end = interval
    local = raw[start:end]
    require(len(local)==2049, 'window length')
    return [local[i:i+65] for i in range(0,2048,64)]


def xy(f, rows):
    encoded = []
    for row in rows:
        ids = f.f.encode(row[:64])
        # Every coordinate must be reproducible without the target or suffix.
        require(all(f.f.encode(row[:j])[-1] == ids[j-1] for j in range(1,65)), 'prefix causality')
        encoded.append(ids)
    x = np.concatenate(encoded)
    y = np.frombuffer(b''.join(row[1:] for row in rows), dtype='u1')
    require(len(x)==len(y)==2048, 'target size')
    return x,y


def counts(f, rows):
    x,y = xy(f,rows)
    c = np.zeros_like(f.f.y)
    np.add.at(c,(x,y),1)
    return c


def probs(c, p0, x, y):
    n = c.sum(1)
    return (c[x,y,None]+p0[x,y,None]*K)/(n[x,None]+K)


@dataclass
class Prefix:
    prob: np.ndarray
    scores: dict
    fit: dict
    visits: np.ndarray


def train_prefix(f, m, prior):
    """The only fitted likelihoods, including query feedback, stop at epoch 3."""
    require(len(prior)==3, 'three completed tasks only')
    history = History(len(f.p0[m]))
    coarse = Teacher(None)
    snapshots, prefix = [], []
    def snapshot():
        scores = history.scores()
        scores['coarse'] = np.log(coarse.mix()[f.kind])
        return scores
    for c,(x,y) in prior:
        snapshots.append(snapshot())
        p = probs(c,f.p0[m],x,y)
        prefix.append(p)
        history.update(p,x)
        kinds = f.kind[x]
        size = np.bincount(kinds,minlength=3)
        ll = np.log(p)
        coarse.update(np.array([-ll[kinds==i].sum(0)/max(1,size[i]) for i in range(3)]), size)
    train = np.stack(prefix)
    return Prefix(train,snapshot(),mixture(train.reshape(-1,7)),history.visits.copy()),snapshots


def replay(f, m, stages, records, snapshots, residuals):
    trajectory = []
    for epoch, ((c,(x,y)), original,scores) in enumerate(zip(stages,records,snapshots,strict=True)):
        p0 = f.p0[m]
        p = probs(c,p0,x,y)
        metrics = {k:loss(p,softmax(v,axis=1)[x]) for k,v in scores.items()}
        n = c.sum(1)
        local = softmax(scores['local'],axis=1)
        ke = effective(n,local)
        pred = (c[x,y]+ke[x]*p0[x,y])/(n[x]+ke[x])
        metrics['k_eff'] = float(-np.log(pred).mean())
        metrics['parent'] = float(-np.log(p0[x,y]).mean())
        metrics['frequency'] = float(-np.log((c[x,y]+.5)/(n[x]+128)).mean())
        metrics.update({'k_'+str(float(k)):float(v) for k,v in zip(K,-np.log(p).mean(0))})
        expected = original[m]
        require((expected['update'] is None)==(epoch==3), 'last update')
        for method, result in expected['methods'].items():
            gap = abs(result['nll'] - metrics[method])
            residuals[method] = max(residuals[method],gap)
            require(gap < 2e-4, 'physical mismatch '+method)
        metrics['physical'] = expected['methods']['local']['nll']
        for method, reference in [('local','direct'),('parent','parent')]:
            gap = abs(metrics[method]-expected[reference])
            residuals[reference] = max(residuals[reference],gap)
            require(gap < 1e-12, 'formula mismatch')
        err = np.max(abs(scores['local']-scores['fir']))
        point_gap = np.max(abs(np.log(pred)-np.log((p*local[x]).sum(1))))
        residuals['effective_token'] = max(float(point_gap),residuals['effective_token'])
        residuals['fir_score'] = max(float(err),residuals['fir_score'])
        require(err <= NLL_BOUND/2 and point_gap < 1e-12, 'equivalence')
        trajectory.append(metrics)
    return trajectory


def pooled(prefixes, target):
    """Cannot access the final query. Exclude all target-author examples."""
    peers = [pr for i,pr in enumerate(prefixes) if i!=target]
    prob = np.concatenate([pr.prob.reshape(-1,7) for pr in peers])
    fit = mixture(prob)
    key_evidence = np.mean([pr.scores['bayes'] for pr in peers],axis=0)
    key_prob = np.mean([softmax(pr.scores['local'],axis=1) for pr in peers],axis=0)
    return dict(peer_mix=np.asarray(fit['weights']), peer_k=np.eye(7)[fixed(prob)],
                peer_key=key_prob, peer_posterior=softmax(key_evidence,axis=1)),fit,key_evidence


def policies(prefixes):
    first = np.concatenate([p.prob[0] for p in prefixes])
    all_three = np.concatenate([p.prob.reshape(-1,7) for p in prefixes])
    common = mixture(all_three)
    for idx, pr in enumerate(prefixes):
        choices, fit, key_evidence = pooled(prefixes, idx)
        own = pr.scores
        choices.update(warm_key=softmax(np.log(choices['peer_key'])+own['local'],axis=1),
                       warm_posterior=softmax(key_evidence+own['local'],axis=1),
                       warm_equal=softmax(key_evidence+own['equal_lags'],axis=1),
                       all_posterior=softmax(((len(prefixes)-1)*key_evidence+own['bayes'])/len(prefixes),axis=1))
        mine = pr.prob.reshape(-1,7)
        choices.update(first_global=np.eye(7)[fixed(first)], first_own=np.eye(7)[fixed(pr.prob[0])],
                       three_global=np.eye(7)[fixed(all_three)], three_own=np.eye(7)[fixed(mine)],
                       mix_own=np.asarray(pr.fit['weights']), mix_global=np.asarray(common['weights']))
        receipt = dict(peer_mix=fit, mix_own=pr.fit, mix_global=common,
                       fixed={k:float(K[v.argmax()]) for k,v in choices.items() if v.ndim==1 and (v==1).sum()==1})
        yield choices,receipt


def statistical(rows):
    metrics = {k:[r['test'][k] for r in rows] for k in rows[0]['test']}
    return dict(n=len(rows), means={k:float(np.mean(v)) for k,v in metrics.items()},
                vs={k:pair(metrics['local'],v) for k,v in metrics.items() if k!='local'},
                paired_prior={a+'__'+b:pair(metrics[a],metrics[b]) for a,b in [
                    ('warm_key','peer_key'),('warm_posterior','peer_posterior'),
                    ('warm_equal','peer_posterior'),('all_posterior','peer_posterior'),
                    ('warm_posterior','warm_equal'),('single_peer_local','reset')]})


def compare(f,m,ordered,records,panels):
    residuals = defaultdict(float)
    prefixes, snapshots = [], []
    for name in ordered:
        pr, history = train_prefix(f,m,panels[name][:3])
        prefixes.append(pr)
        snapshots.append(history+[pr.scores])
    output = {}
    # Every selection is completed before accessing any scored fourth likelihood here.
    prepared = list(policies(prefixes))
    for i,(choices,receipt) in enumerate(prepared):
        name = ordered[i]
        c,(x,y) = panels[name][-1]
        n = c.sum(1)
        p = probs(c,f.p0[m],x,y)
        pr = prefixes[i]
        ke = effective(n,softmax(pr.scores['local'],axis=1))
        trajectory = replay(f,m,panels[name],records[name],snapshots[i],residuals)
        metrics = trajectory[-1]
        for tag,w in choices.items():
            metrics[tag] = loss(p,w if w.ndim==1 else w[x])
        # Averaging losses, not probabilities. A random separate prior of one
        # other author uses 6144 targets, the same supervision count as local.
        for method in ('local','bayes'):
            losses = [loss(p,softmax(peer.scores[method],axis=1)[x])
                      for j,peer in enumerate(prefixes) if i!=j]
            metrics['single_peer_'+method] = float(np.mean(losses))
        use = (n[x]>0)
        marked = use & (pr.visits[x]>0)
        receipt['history'] = np.bincount(pr.visits[x][use],minlength=4).tolist()
        receipt['target_count'] = int(marked.sum())
        receipt['eff_quantiles'] = np.quantile(ke[x][marked],[0,.25,.5,.75,1]).tolist() if marked.any() else []
        output[name] = dict(test=metrics,prefix=trajectory[:3],receipt=receipt)
    return output, dict(all=statistical(list(output.values())),max_gap=dict(residuals))


def duplication(slices):
    """Count final substrings copied verbatim, allowing any offset in a source."""
    result={}
    for width in (16,32,64):
        prefix_index, finals = {}, {}
        def grams(b):
            return [b[i:i+width] for i in range(len(b)-width+1)]
        for i,parts in enumerate(slices.values()):
            for buf in parts[:6]:
                for g in grams(buf):
                    prefix_index[g] = prefix_index.get(g,0) | (1<<i)
            for g in grams(parts[-1]):
                finals[g] = finals.get(g,0) | (1<<i)
        counters={}
        for i,(name,parts) in enumerate(slices.items()):
            target = grams(parts[-1])
            bit = 1<<i
            support = set(grams(parts[-2]))
            own = sum(bool(prefix_index.get(g,0)&bit) or g in support for g in target)
            peers = sum(bool(prefix_index.get(g,0)&~bit) for g in target)
            repeated = sum(bool(finals[g]&~bit) for g in target)
            counters[name]=dict(grams=len(target), own=own, peers=peers, shared_test=repeated)
        result[str(width)] = counters
    return result


def run(books,out):
    documents = checked()
    require(len(documents)==21, 'book count')
    require(Q==original_q and np.array_equal(K, original_k), 'coupled constants')
    ordered = [r['id'] for r in documents]
    for name in PANELS:
        check_lock(source(name))
    f = Family(None)
    result = dict(keys=digest(f.h), authors=ordered, kernel=H.tolist(), rho=float(RHO), nll_bound=NLL_BOUND,
                  manifest=sha(source('books')/'SOURCES.json'), boundaries={}, panels={})
    bounds = read(source('body')/'bounds.json')
    sections = {name:{} for name in PANELS}
    for doc in documents:
        name = doc['id']
        require(doc['file']==name+'.txt' and name.startswith('pg') and name[2:].isdigit(), 'id')
        raw = (books/doc['file']).read_bytes()
        require(len(raw)==doc['bytes'] and hashlib.sha256(raw).hexdigest()==doc['sha256'], 'book')
        intervals, boundary = ranges(raw)
        result['boundaries'][name] = boundary
        require([intervals[i][0][0] for i in PANELS['body']]==bounds[name]['new_offsets']
                and all(boundary[k]==bounds[name][k] for k in ('start','end')), 'boundaries')
        for group, positions in PANELS.items():
            sections[group][name] = [raw[a:b] for i in positions for a,b in intervals[i]]
    for group, positions in PANELS.items():
        ref = source(group)/'results'
        report = read(ref/'report.json')
        require(ordered==report['authors'] and result['keys']==report['keys'], 'panel')
        records = {k:read(ref/(k+'.json')) for k in ordered}
        meta = dict(positions=positions, duplicates=duplication(sections[group]),
                    receipts={k:sha(ref/(k+'.json')) for k in ordered}, report=sha(ref/'report.json'))
        panels = {}
        for k,parts in sections[group].items():
            rows = [windows(b,(0,2049)) for b in parts]
            panels[k] = [(counts(f,rows[j]),xy(f,rows[j+1])) for j in range(0,8,2)]
        for m in M:
            rows, summary = compare(f,m,ordered,records,panels)
            summary['clear'] = statistical([r for k,r in rows.items() if not any(
                positions[-1] in result['boundaries'][k][issue] for issue in ('after_end','crosses_end'))])
            for method,value in report['summary'][m]['means'].items():
                measured = np.mean([t[-1][m]['methods'][method]['nll'] if method in t[-1][m]['methods']
                                    else t[-1][m][method] for t in records.values()])
                require(abs(measured-value)<1e-12,'report mean')
                if method!='local':
                    def original_value(r,key):
                        v = r[-1][m]
                        return v['methods'][key]['nll'] if key in v['methods'] else v[key]
                    comparison = pair([original_value(r,'local') for r in records.values()],
                                      [original_value(r,method) for r in records.values()])
                    saved = report['summary'][m]['comparisons'][method]
                    require(abs(comparison['delta']-saved['mean'])<1e-12 and
                            comparison['wins']==saved['win'] and comparison['losses']==saved['loss'] and
                            comparison['p']==saved['p'] and comparison['nominal']==saved['passing'] and
                            np.allclose(comparison['omit'],saved['omit'],rtol=0,atol=1e-12),'published comparison')
            meta[m] = dict(summary=summary, rows=rows)
            print(group,m,{k:round(v,7) for k,v in summary['all']['means'].items()},flush=True)
        result['panels'][group] = meta
        del panels
    with out.open('x') as writer:
        json.dump(result,writer,indent=2,sort_keys=True,allow_nan=False)
        writer.write('\n')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('books',type=Path)
    parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    run(args.books,args.out)
