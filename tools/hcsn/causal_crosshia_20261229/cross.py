"""Two independently reset receiving repositories. No pooled success criterion."""
from pathlib import Path
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from tempfile import TemporaryDirectory
import numpy as np
from selection import HERE,ARMS,sources,load,save,process,check
from screen import audit
from receiver import Native,Receiver,verify,sha,METHODS,INDEX
from controls import pair


def summary(tables):
    if not tables:
        return dict(n=0,files=0,passing=False,continued=False)
    loss,correct,gates=(np.concatenate(v) for v in zip(*tables,strict=True))
    values=np.stack([r[0].mean(0) for r in tables])
    trials=['endpoint','rolling','endpoint_guarded','rolling_guarded','rolling_dual']
    comparisons={a:{b:pair(values[:,INDEX[a]],values[:,INDEX[b]]) for b in METHODS if a!=b}
                 for a in trials} if len(values)>1 else {}
    sufficient=len(values)>=12 and len(loss)>=150
    def better(a,*names):
        return bool(sufficient and all(comparisons[a][b]['nominal'] for b in names))
    def details(mask):
        return dict(n=int(mask.sum()),micro=dict(zip(METHODS,loss[mask].mean(0).tolist())),
                    correct=dict(zip(METHODS,correct[mask].sum(0).tolist()))) if mask.any() else dict(n=0)
    slices={'all':details(gates[:,0]|~gates[:,0])}
    for i,name in enumerate(('endpoint','rolling')):
        slices[name+'_accepted']=details(gates[:,2*i+1])
        slices[name+'_rejected']=details(~gates[:,2*i+1])
    frozen=['p128_head','endpoint_group','endpoint_dual','endpoint_pole']
    return dict(n=len(loss),files=len(values),sufficient=sufficient,pairs=comparisons,
                macro=dict(zip(METHODS,values.mean(0).tolist())),slices=slices,
                passing=better('endpoint',*frozen),strong=better('endpoint','endpoint_temperature','endpoint_count'),
                two_clocks=better('endpoint','endpoint_pole_head'),
                continued=better('rolling','endpoint','rolling_dual','rolling_frozen'),
                rolling_clocks=better('rolling','rolling_pole_head'),
                guarded=better('endpoint_guarded','endpoint_dual'),
                rolling_guarded=better('rolling_guarded','rolling_dual'))


def run(path,out,raw=None):
    verify()
    if raw:
        process(raw,path)
    report=dict(lock=sha(HERE/'FREEZE.sha256'),repos={})
    with TemporaryDirectory() as tmp,ProcessPoolExecutor(max_workers=1,mp_context=get_context('spawn')) as pool:
        check_job=pool.submit(audit,path) if raw else None
        op=Native(tmp)
        engine=Receiver(op)
        report['identity']=engine.identity
        tables={}
        for repo in ARMS:
            engine.reset_repository()
            files={}
            tables[repo]={}
            for name,(rows,x) in sources(path,repo):
                files[name],tables[repo][name]=engine.replay(rows,x)
                if len(files)%16==0:
                    print(repo,len(files),flush=True)
            report['repos'][repo]=dict(files=files)
        report['native']=op.report
        screen=check_job.result() if raw else load(path/'audit.json')
    for repo in ARMS:
        masks=screen[repo]
        files=report['repos'][repo]['files']
        check(list(files)==[k for k,v in masks.items() if v['n']>0],'coverage')
        subsets={k:[] for k in ('all','kept','excluded','strict')}
        for name,r in files.items():
            v=masks[name]
            check(v['n']==r['n'],'file size')
            keep=v['status']=='kept'
            t=tables[repo][name]
            subsets['all'].append(t)
            subsets['kept' if keep else 'excluded'].append(t)
            if keep and v['score']<.60:
                subsets['strict'].append(t)
        summary_group={k:summary(v) for k,v in subsets.items()}
        complete=len(files)==len(masks)==64
        result=report['repos'][repo]
        result.update(statuses=dict(Counter(v['status'] for v in masks.values())),
                      missing=[k for k in masks if k not in files],complete=complete,sections=summary_group)
        for k in ('passing','continued'):
            result[k]=complete and all(summary_group[v][k] for v in ('all','kept'))
        print(repo,result['statuses'],result['passing'],result['continued'])
        print(summary_group['all'].get('macro'),summary_group['kept'].get('macro'))
    for k in ('passing','continued'):
        report[k]=all(r[k] for r in report['repos'].values())
    save(out,report)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    parser.add_argument('--data',type=Path,default=HERE/'data')
    parser.add_argument('--raw',type=Path)
    args=parser.parse_args()
    run(args.data,args.out,args.raw)
