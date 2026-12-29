"""Offline prequential scoring on the locked time-separated public cohort."""
from online import (HERE,LANG,CTX,EXPERTS,UNIFORM,SIZES,MatrixPosterior,Source,check,
                    sha,read,save,direct,bank,Native,normalized)
from trial import scoring,compare
from corpus import extract,COHORTS
from time import perf_counter
from collections import defaultdict
from tempfile import TemporaryDirectory
from pathlib import Path
import argparse
import json
import resource
import numpy as np


def verify():
    for line in (HERE/'FREEZE.sha256').read_text().splitlines():
        h,p=line.split('  ',1)
        check(sha(HERE/p)==h,'frozen '+p)


def family(name):
    directory=name.split('/')
    if directory[0]=='experiments':
        return '/'.join((directory[0],'_'.join(directory[1].split('_')[:2])))
    return directory[0]


def diagnostics(scores,baseline,subset):
    obj=compare(scores,baseline)
    d=obj['by_source']
    families=sorted({family(k) for k in d})
    rest=[float(np.mean([v for k,v in d.items() if family(k)!=g])) for g in families
          if any(family(k)!=g for k in d)]
    obj.update(family_n=len(families),
               family_omit=[min(rest),max(rest)] if rest else None,
               stricter_n=len(subset),stricter_mean=float(np.mean([d[k] for k in subset])) if subset else None)
    rng=np.random.default_rng(20261229)
    draws=rng.choice(np.array(list(d.values())),(20000,len(d)),replace=True).mean(axis=1)
    obj['resample_files_95']=np.quantile(draws,[.025,.975]).tolist()
    return obj


def evaluate(root,output,op):
    verify()
    selected=json.loads((HERE/'selected.json').read_bytes())
    check(selected['experts']==list(EXPERTS),'expert order')
    config=selected['winner']
    pi=np.array(config['prior'])
    eta,share=config['eta'],config['share']
    source=Source(read('train'))
    test=read('test',root)
    audit=json.loads((root/'test-audit.json').read_bytes())
    check(list(test)==[name for name,row in audit.items() if row['status']=='kept'],'subset')
    check(len(test)>1,'too few eligible files')
    subset=[k for k in test if audit[k]['score']<.60]
    start=perf_counter()
    banks={}
    labels=[]
    ids=[]
    repeated=[]
    groups={}
    stored=defaultdict(list)
    mask=np.array([k not in ('hcsn92','source_decay') for k in EXPERTS])
    for name,rows in test.items():
        data=bank(rows,source,op)
        keys,y,ps=data
        banks[name]=data
        seen=set()
        for j in keys:
            repeated.append(j in seen)
            seen.add(j)
        groups[name]=(len(labels),len(labels)+len(y))
        ids.extend(keys.tolist())
        labels.extend(y.tolist())
        for i,e in enumerate(EXPERTS):
            stored[e].append(ps[:,i])
        stored['direct'].append(direct(data,pi,eta,share))
        stored['uniform'].append(direct(data,UNIFORM,eta,share))
        stored['static'].append(pi@ps)
        stored['no_share'].append(direct(data,pi,eta,0.))
        stored['no_temporal'].append(direct(data,normalized(pi*mask),eta,share))
    bank_s=perf_counter()-start
    controls={k:np.concatenate(v) for k,v in stored.items()}
    physical={}
    for size in SIZES:
        start=perf_counter()
        field=MatrixPosterior(size,op,pi,eta,share)
        ledger={}
        p=[]
        for name,(keys,y,ps) in banks.items():
            field.reset()
            for j,answer,policy in zip(keys,y,ps,strict=True):
                p.append(field.predict(int(j),policy))
                field.reveal(int(answer))
            ledger[name]=field.report()
            if name==next(iter(banks)):
                with (output/(size+'.npz')).open('xb') as f:
                    np.savez_compressed(f,initial=field.initial,terminal=field.W,
                                          targets=field.expected,source=name)
        z=controls[size]=np.stack(p)
        delta=abs(z-controls['direct'])
        physical[size]=dict(ledger=ledger,identity=field.identity,
            seconds=perf_counter()-start,initial_sha256=sha(output/(size+'.npz')),
            probability_peak=float(delta.max()),flips=int((z.argmax(1)!=controls['direct'].argmax(1)).sum()))
        print(size,len(z),delta.max(),flush=True)
    y=np.asarray(labels)
    counts=np.array(repeated)
    for key,p in controls.items():
        check(p.shape==(len(y),6) and p.min()>0 and abs(p.sum(axis=1)-1).max()<1e-12,
              'invalid probabilities '+key)
    scores={k:scoring(p,y,groups,counts) for k,p in controls.items()}
    paired={k:diagnostics(scores,k,subset) for k in scores if k!='0.1B'}
    def robust(key):
        return paired[key]['omit_range'][1]<0
    enough=len(test)>=10 and len(y)>=150
    gates=dict(sufficient=enough,
          original=bool(enough and robust('suffix') and robust('prior_count')),
          learned_controls=bool(enough and all(robust(k) for k in ('static',selected['best_single'],
                                                        'source_count','source_suffix'))),
          direct=bool(enough and paired['direct']['nll_difference']< -1e-5))
    save(output/'physical.json',dict(freeze=sha(HERE/'FREEZE.sha256'),events=sha(root/'test-events.json'),
            selection=sha(HERE/'selected.json'),authority='DENY_ALL',actions=0,
            profiles=physical,kernel=op.report,bank_s=bank_s,numpy=np.__version__,
            peak_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
    save(output/'report.json',dict(gates=gates,files=len(groups),n=len(y),ranges=groups,
            family={k:family(k) for k in groups},scores=scores,paired=paired))
    with (output/'forecasts.npz').open('xb') as f:
        np.savez_compressed(f,keys=np.asarray(ids,dtype='u1'),answers=y.astype('u1'),
                            primary=controls['0.1B'],direct=controls['direct'])
    print(gates)
    for k,r in scores.items():
        print(k,r['equal_file_nll'],r['mean_nll'],r['correct'])


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('out',type=Path)
    ap.add_argument('--data',type=Path,default=HERE/'data')
    ap.add_argument('--sources',type=Path)
    args=ap.parse_args()
    verify()
    if args.sources:
        extract(COHORTS,args.sources,args.data)
    args.out.mkdir(exist_ok=False)
    with TemporaryDirectory() as tmp:
        evaluate(args.data,args.out,Native(tmp))
