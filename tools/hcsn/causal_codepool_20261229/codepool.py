"""Fixed replay. All controls see the same earlier outcomes and current key."""
import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from cohort import ROOT, TRANSFER, ONLINE, check, load, save, extract
from policy import Engine, Native, METHODS, digest, sha, train
from controls import pair

IDX = {k:i for i,k in enumerate(METHODS)}
BASE = ('prior_count','suffix','borrow','online')
FULL = ('full_count','full_suffix','full_borrow','full_online','static_mix','static_key_mix')


def verify():
    for folder in (ROOT,ONLINE,TRANSFER):
        for line in (folder/'FREEZE.sha256').read_text().splitlines():
            fingerprint,path = line.split('  ',1)
            check(fingerprint==sha(folder/path),'freeze '+path)
    check(train()==load(ROOT/'policy.json'),'source policy')


def interval(delta):
    now = peak = 0.
    for v in delta:
        now = max(0.,now+v)
        peak = max(peak,now)
    return float(peak)


def replay(engine,rows):
    engine.reset()
    probs,answers,meta = [],[],[]
    for _,j,y in rows:
        predictions,flags = engine.predict(j)
        probs.append(predictions)
        meta.append(flags)
        answers.append(y)
        engine.reveal(y)
    y = np.asarray(answers)
    all_p = np.stack(probs)
    supported = np.array([flags['supported'] for flags in meta])
    cold = np.array([flags['cold'] for flags in meta])
    alpha = np.array([flags['alpha'] for flags in meta])
    losses = -np.log(all_p[np.arange(len(y)),:,y])
    difference = losses[:,IDX['guarded']]-losses[:,IDX['full_borrow']]
    check(interval(difference)<=np.log(2)+1e-9 and difference.max()<=np.log(4/3)+1e-12,
          'rejection budget')
    check(np.all(difference[~supported]==0) and np.all(alpha[~supported]==0),'absent support')
    physical = engine.stack.report()
    physical['old_online'] = engine.online.report()['sha256']
    physical['outputs'] = digest(all_p)
    receipt = dict(n=len(y),nll=dict(zip(METHODS,losses.mean(0).tolist())),physical=physical,
                   gate=dict(accepted=int((alpha>0).sum()),eligible=int(supported.sum()),
                             exact_fallbacks=sum(int(v['failed']) for v in meta),
                             max_excess=float(difference.max()),max_interval=interval(difference),
                             mean_fraction=float(alpha.mean())))
    return receipt, (losses,all_p.argmax(axis=2)==y[:,None],supported,cold)


def summary(tables):
    if not tables:
        return dict(files=0,events=0,conclusions=None)
    losses,correct,supported,cold = (np.concatenate(v) for v in zip(*tables,strict=True))
    per_file = np.stack([x[0].mean(0) for x in tables])
    def compare(a,bs):
        if len(tables)<2:
            return {}
        return {b:pair(per_file[:,IDX[a]],per_file[:,IDX[b]]) for b in bs if b!=a}
    pairs = {k:compare(k,METHODS) for k in ('peer','local','combined','guarded')}
    comparisons = dict(peer_reset=['peer',('reset',)],peer_local=['peer',('local',)],
                       peer_full=['peer',FULL],combined_prior=['combined',('peer','local','fixed')],
                       combined_old=['combined',BASE],combined_full=['combined',FULL],
                       combined_single=['combined',('single',)])
    sufficient = len(tables)>=12 and len(losses)>=150
    conclusions = {k:bool(sufficient and all(pairs[a][b]['nominal'] for b in bs))
                   for k,(a,bs) in comparisons.items()}
    slopes = {}
    for name,m in [('all',np.ones(len(losses),bool)),('cold',cold),
                   ('seen',~cold),('supported',supported),('unsupported',~supported)]:
        slopes[name] = dict(n=int(m.sum()))
        if m.any():
            slopes[name].update(nll=dict(zip(METHODS,losses[m].mean(0).tolist())),
                                correct=dict(zip(METHODS,correct[m].sum(0).tolist())))
    return dict(files=len(tables),events=len(losses),sufficient=sufficient,conclusions=conclusions,
                macro=dict(zip(METHODS,per_file.mean(0).tolist())),strata=slopes,pairs=pairs)


def run(out,posthoc,folder,previous,data):
    verify()
    if posthoc:
        check(folder is None and previous is None,'posthoc mode')
        panel = load(TRANSFER/'data/runtime-events.json')
        audit = load(TRANSFER/'data/runtime-audit.json')
        check(len(panel)==70,'known panel')
    else:
        if folder is not None:
            check(previous is not None,'previous cache')
            panel,audit = extract(folder,previous,data)
        else:
            panel,audit = load(data/'events.json'),load(data/'audit.json')
        check(list(audit)==[r[0] for r in load(ROOT/'sources.json')['files']], 'candidate order')
    check(list(panel)==[k for k,v in audit.items() if v['status']=='kept'],'selection mismatch')
    report = dict(posthoc=posthoc,seal=sha(ROOT/'FREEZE.sha256'),policy=sha(ROOT/'policy.json'),
                  statuses=dict(Counter(v['status'] for v in audit.values())),numpy=np.__version__,
                  methods=METHODS,files={})
    tables,strict = [],[]
    with TemporaryDirectory() as tmp:
        op = Native(tmp)
        engine = Engine(op)
        report['identity'] = dict(**engine.online.identity,initial_pool=digest(engine.stack.initial))
        for name,rows in panel.items():
            receipt,table = replay(engine,rows)
            receipt['strict'] = audit[name]['score']<.60
            report['files'][name] = receipt
            tables.append(table)
            if receipt['strict']:
                strict.append(table)
        report['hia'] = op.report
    report.update(all=summary(tables),strict=summary(strict))
    save(out,report)
    print(report['statuses'],len(tables),report['all']['events'],report['all']['conclusions'])
    if tables:
        print(report['all']['macro'])


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    parser.add_argument('--posthoc',action='store_true')
    parser.add_argument('--sources',type=Path)
    parser.add_argument('--previous',type=Path)
    parser.add_argument('--data',type=Path,default=ROOT/'data')
    args = parser.parse_args()
    run(args.out,args.posthoc,args.sources,args.previous,args.data)
