"""Joined results only after prediction. No pooling across receiving repositories."""
from registry import *
from continue_mixture import ALL,EXPERTS
from receiver import METHODS
from controls import pair
import numpy as np

PRIMARY=('dual','static_bayes','ratio_only')
CONTROL=tuple('prior_'+k for k in METHODS)
FULL=ALL+CONTROL
GROUPS=('all','kept','excluded','strict','standard','tiny')
MATCH=dict(dual='rolling_dual',group='rolling_group',pole='rolling_pole',calibrated='rolling',
           guarded='rolling_guarded')


def accepted(group,row):
    if not row['n']:
        return False
    if group=='all':
        return True
    if group=='excluded':
        return row['status']!='kept'
    field={'kept':'score','strict':'score','standard':'standard','tiny':'tiny_score'}[group]
    return row.get(field,1.)<(.60 if group=='strict' else .80)


def analyze(names,merged,counts):
    n=len(names)
    if n==0:
        return dict(files=0,n=0,sufficient=False,passing=False)
    size=np.array([counts[k]['n'] for k in names])
    table=np.array([[merged[k][m] for m in FULL] for k in names])
    check(np.isfinite(table).all(),'loss')
    pairs={}
    if n>=2:
        for a in ('global','static_bayes','free_physical','reserved_fresh','file_reset'):
            pairs[a]={b:pair(table[:,FULL.index(a)],table[:,FULL.index(b)]) for b in FULL if b!=a}
    sufficient=bool(n>=12 and size.sum()>=150)
    verdict={b:bool(sufficient and pairs['global'][b]['nominal']) for b in PRIMARY}
    return dict(files=n,n=int(size.sum()),sufficient=sufficient,passing=all(verdict.values()),verdict=verdict,
                macro=dict(zip(FULL,table.mean(0).tolist(),strict=True)),
                micro=dict(zip(FULL,np.average(table,axis=0,weights=size).tolist(),strict=True)),pairs=pairs)


def run(results,out):
    verify()
    stamp=sha(HOME/'FREEZE.sha256')
    mix=load(results/'mixture.json')
    base=load(results/'controls.json')
    screen=load(results/'audit.json')
    check(mix['seal']==base['seal']==stamp,'seal')
    check(mix['identity']==base['identity']['field'],'identity')
    report=dict(seal=stamp,primary=PRIMARY,repos={})
    for repo,cohort in inventory().items():
        current=mix['repos'][repo]
        files=current['files']
        old=base['repos'][repo]
        masks=screen[repo]
        check([r[0] for r in cohort['files']]==list(masks),'scope')
        check(list(files)==list(old)==[k for k,v in masks.items() if v['n']>0],'rows')
        previous=current['warm']['source']
        t=current['warm']['clock']
        merged={}
        for name,row in files.items():
            prior=old[name]
            check(row['start']==t and row['n']==prior['n']==masks[name]['n'],'tick')
            check(prior['receipt']['before']==previous and row['source']==prior['receipt']['after'],'state')
            for a,b in MATCH.items():
                check(abs(row['nll'][a]-prior['nll'][b])<1e-11,'shared candidate '+a)
            merged[name]={**row['nll'],**{'prior_'+k:v for k,v in prior['nll'].items()}}
            t+=row['n']
            previous=row['source']
        groups={g:analyze([k for k,v in masks.items() if accepted(g,v)],merged,masks) for g in GROUPS}
        complete=len(files)==len(masks)
        sufficient=all(groups[k]['sufficient'] for k in ('all','kept'))
        passing=complete and all(groups[k]['passing'] for k in ('all','kept'))
        report['repos'][repo]=dict(complete=complete,sufficient=sufficient,passing=passing,groups=groups,
             statuses=dict(Counter(a['status'] for a in masks.values())),missing=[k for k in masks if k not in files])
        print(repo,complete,sufficient,passing)
        for g in ('all','kept'):
            print(g,groups[g]['files'],groups[g]['n'],groups[g].get('verdict'))
    report['passing']=all(v['passing'] for v in report['repos'].values())
    report['sufficient']=all(v['sufficient'] for v in report['repos'].values())
    save(out,report)


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('out',type=Path)
    a.add_argument('--results',type=Path,default=HOME/'results')
    opts=a.parse_args()
    run(opts.results,opts.out)
