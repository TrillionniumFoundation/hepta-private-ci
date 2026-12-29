"""Post-hoc local utility diagnostic. The sealed online experiment stays unchanged."""
import argparse
from collections import Counter
from hashlib import sha1, sha256
import json
import sys
from pathlib import Path

from adaptive import compare as two_query
from semantics import (OPS, ORACLE, GLOBAL, sites, suggest, verify_patch, require, COMPILER,
                       template, probe)

HERE = Path(__file__).resolve().parent
ONLINE = HERE.parent/'causal_online_20261229'
PINS = {
    'FREEZE.sha256':'9e3255117c43c76c28e2a4280ee71b099d39c6bb0a4f3f50c9d4ee11499d29b9',
    'data/test-events.json':'852143af5dc3611724fe1ca6f9a2ac206a60094c92a0480c19af48c43ef650ad',
    'data/test-audit.json':'dc5416cce42433577e7b4311e1612d0e8b074dd4f6d5bfb32bcaf6d3d6da7464',
    'results/forecasts.npz':'c6296bd146c87252b3edf486420aab64494fccd0803f17c06a7f999a29eced7e',
    'results/report.json':'29dbe572594a48373952c621cf73ba4db17012a91b6104ea9664541ef37bd298',
    'results/physical.json':'50647c866edac2ea035d09b268fd98323c51920a1b4f895a498a4403a0c7ff55'}
for name,h in PINS.items():
    require(sha256((ONLINE/name).read_bytes()).hexdigest()==h, 'changed input '+name)
for line in (ONLINE/'FREEZE.sha256').read_text().splitlines():
    h,name = line.split('  ',1)
    require(sha256((ONLINE/name).read_bytes()).hexdigest()==h,'changed dependency '+name)
sys.path.insert(0,str(ONLINE))
import online as old
from extract import events, OPS as original_order
import numpy as np

require(original_order==OPS, 'operator order')
FILES = old.read('test')
REPORT = json.loads((ONLINE/'results/report.json').read_bytes())
AUDIT = json.loads((ONLINE/'data/test-audit.json').read_bytes())
V3 = json.loads((ONLINE/'sources.json').read_bytes())['cohorts']['test']
PRIMARY = '0.1B'
BUDGETS = (1,2,3,6)


def inputs(folder):
    samples = []
    for name, blob, n in V3['files']:
        if name not in FILES:
            continue
        raw = (folder/(blob+'.hepta')).read_bytes()
        require(len(raw)==n and sha1(f'blob {n}\0'.encode()+raw).hexdigest()==blob, 'Git object')
        text = raw.decode('utf-8')
        require(events(text)==FILES[name], 'event extraction')
        begin,end = REPORT['ranges'][name]
        require(begin==len(samples), 'ordering')
        for (no,site,y,line),(idx,_,ans) in zip(sites(text),FILES[name],strict=True):
            require(no==idx and y==ans, 'independent extraction')
            samples.append((site,y,line))
        require(end==len(samples),'end index')
    require(len(samples)==REPORT['n']==2156 and len(FILES)==26,'panel coverage')
    return samples


def predictions():
    selected = json.loads((ONLINE/'selected.json').read_bytes())
    require(selected['best_single']=='borrow' and selected['experts']==list(old.EXPERTS),'selection')
    config = selected['winner']
    prior = np.array(config['prior'])
    mask = np.array([k not in ('hcsn92','source_decay') for k in old.EXPERTS])
    trimmed = old.normalized(mask*prior)
    source = old.Source(old.read('train'))
    banks = [old.bank(rows,source) for rows in FILES.values()]
    keys, y, experts = [np.concatenate(part) for part in zip(*banks)]
    def mix(pi):
        return np.concatenate([old.direct(b,pi,config['eta'],config['share']) for b in banks])
    with np.load(ONLINE/'results/forecasts.npz',allow_pickle=False) as archive:
        require(np.array_equal(keys,archive['keys']) and np.array_equal(y,archive['answers']), 'alignment')
        result = {PRIMARY:archive['primary'], 'direct':archive['direct'], 'no_temporal':mix(trimmed)}
        require(np.max(np.abs(result['direct']-mix(prior)))<1e-12, 'replay')
    for k in ('borrow','suffix','prior_count','hcsn92'):
        result[k] = experts[:,old.EXPERTS.index(k)]
    result['static'] = prior@experts
    for k,p in result.items():
        old_score = REPORT['scores'][k]
        loss = -np.log(p[np.arange(len(y)),y]).mean()
        require(abs(loss-old_score['mean_nll'])<1e-12 and
                int((p.argmax(1)==y).sum())==old_score['correct'], 'old score '+k)
    result['enumerate_ops'] = np.full_like(result[PRIMARY],1/6)
    return result,y


def filters(samples):
    names = ('type','equal','equal_then_less','full_type','local_interval')
    ok = {k:np.zeros((len(samples),6),bool) for k in names}
    probes = {k:np.zeros((len(samples),6),int) for k in names}
    for i,(site,y,_) in enumerate(samples):
        for name,witnesses in zip(names,((),GLOBAL[:1],GLOBAL[:2],GLOBAL,site.witnesses),strict=True):
            # The original expression is used only to synthesize test outputs.
            checks = [(a,b,ORACLE[y](a,b)) for a,b in witnesses]
            for op in range(6):
                ok[name][i,op],probes[name][i,op] = verify_patch(site,op,checks)
            require(ok[name][i,y], 'oracle rejected the source')
    require(ok['full_type'].sum()==len(samples) and ok['type'].all(), 'domain check')
    return ok,probes


def first_pass(order, y, allowed, probes, local, budget):
    require(budget in BUDGETS, 'bad budget')
    rank = order[:,:budget]
    rows = np.arange(len(y))
    kept = np.take_along_axis(allowed,rank,axis=1)
    found = kept.any(axis=1)
    index = np.where(found,kept.argmax(axis=1),budget-1)
    patch = rank[rows,index]
    tested = np.arange(budget)[None,:] <= index[:,None]
    cost = np.take_along_axis(probes,rank,axis=1)
    return dict(exact=int((found & (patch==y)).sum()),
                alternative_local_match=int((found & (patch!=y) & local[rows,patch]).sum()),
                wrong_on_local_witness=int((found & ~local[rows,patch]).sum()),
                abstain=int((~found).sum()), attempts=int(tested.sum()),
                scalar_probes=int(cost[tested].sum()))


def by_file(v):
    return np.array([v[start:end].mean() for start,end in REPORT['ranges'].values()])


def paired(primary, other, strict):
    dif = primary-other
    omitted = (dif.sum()-dif)/(len(dif)-1)
    return dict(equal_file=float(dif.mean()), stricter=float(dif[strict].mean()),
                omit_one_file=[float(omitted.min()),float(omitted.max())],
                files_lower_equal_higher=[int((dif<0).sum()),int((dif==0).sum()),int((dif>0).sum())])


def experiment(folder):
    predictions_by_arm, y = predictions()
    samples = inputs(folder)
    require(np.array_equal(y,[label for _,label,_ in samples]),'label order')
    template.cache_clear()
    probe.cache_clear()
    ok,cost = filters(samples)
    strict = np.array([AUDIT[k]['score']<.6 for k in REPORT['ranges']])
    stats = {}
    macro = {}
    for model,p in predictions_by_arm.items():
        orders = []
        for (site,label,source),probs in zip(samples,p,strict=True):
            candidates = suggest(site.masked,probs)
            require(all((i==label)==(patch==source) for i,patch in candidates), 'line fidelity')
            orders.append([i for i,_ in candidates])
        order = np.array(orders)
        rank = (order==y[:,None]).argmax(axis=1)+1
        hit1,hit2 = rank==1,rank<=2
        macro[model] = {k:by_file(value) for k,value in [('hit1',hit1),('hit2',hit2),('attempts',rank)]}
        checked = {k:{str(b):first_pass(order,y,valid,cost[k],ok['local_interval'],b)
                      for b in BUDGETS} for k,valid in ok.items()}
        for budget in BUDGETS:
            full = checked['full_type'][str(budget)]
            require(full['exact']==int((rank<=budget).sum()) and
                    full['attempts']==int(np.minimum(rank,budget).sum()), 'budget mismatch')
        stats[model] = dict(hit1=int(hit1.sum()),hit2=int(hit2.sum()),rank_histogram=np.bincount(rank)[1:].tolist(),
            exact_rank_sum=int(rank.sum()),mean_exact_rank=float(rank.mean()),
            equal_file={k:float(v.mean()) for k,v in macro[model].items()},
            top_ties=int(((p==p.max(axis=1,keepdims=True)).sum(axis=1)>1).sum()),
            candidate_order_sha256=sha256(order.astype('u1').tobytes()).hexdigest(), checks=checked)
    comparisons = {name:{k:paired(macro[PRIMARY][k],values[k],strict) for k in values}
                   for name,values in macro.items() if name!=PRIMARY}
    eliminated = {k:dict(rejected=int((~valid).sum()), retained=int(valid.sum()),
                    single_survivor=int((valid.sum(axis=1)==1).sum())) for k,valid in ok.items()}
    adaptive = two_query(samples,predictions_by_arm,list(REPORT['ranges'].values()))
    return dict(scope='post_hoc_masked_single_comparison_synthetic_oracle',sources=V3['commit'],
        sealed_pins=PINS,compiler_pins=COMPILER,files=len(FILES),stricter_files=int(strict.sum()),n=len(samples),
        original_programs_executed=0,actions=0,authority='DENY_ALL',
        operand_types=dict(Counter(site.typ for site,_,_ in samples)),
        local_order_count=dict(Counter(str(len(site.witnesses)) for site,_,_ in samples)),
        order=list(OPS),candidates=6*len(samples),elimination=eliminated,
        trusted_templates=template.cache_info().misses,interpreter_cache_misses=probe.cache_info().misses,
        stats=stats,primary_minus=comparisons,two_query=adaptive)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('sources', type=Path, help='cache of frozen V3 blobs')
    ap.add_argument('--emit',action='store_true')
    args = ap.parse_args()
    result = experiment(args.sources)
    if args.emit:
        print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))
    else:
        require(result==json.loads((HERE/'diagnostic.json').read_bytes()),'different results')
        print('verified',result['files'],'files',result['n'],'sites')
