"""Audit the selected objects and summary, optionally rotating all target tokens."""
import argparse
from pathlib import Path
import re
import numpy as np
from selection import HERE,PREVIOUS,ARMS,HOLD,select,check,load,unpack
from operand import features,events
from receiver import verify,METHODS,sha
from cohort import verified
from extract import OPS
from controls import pair


def check_labels(cache):
    for repo in ARMS:
        panel=load(HERE/'data'/(repo+'.json'))
        side=iter(unpack(HERE/'data'/(repo+'.npz'),{k:v for k,v in panel.items() if v}))
        total=0
        for name,blob,n in select()[repo]['files']:
            text=verified(cache,name,blob,n).decode()
            try:
                original=events(text)
            except ValueError:
                check(panel[name] is None,'unsupported')
                continue
            check(original==panel[name],'raw events')
            if original:
                prior,x=next(side)
                check(original==prior and x==features(text,prior),'raw signatures')
                def rotate(m):
                    return 'compare.'+OPS[(OPS.index(m.group(1))+1)%len(OPS)]
                changed=re.sub(r'compare\.(eq|ne|lt|ge|gt|le)\b',rotate,text)
                rows=events(changed)
                check(len(rows)==len(prior) and all(a[:2]==b[:2] and a[2]!=b[2] for a,b in
                                                       zip(rows,prior,strict=True)),'keys')
                check(features(changed,rows)==x,'signature')
                total+=len(rows)
        print(repo,'unchanged keys and signatures after label rotation',total)


def review():
    verify()
    report=load(HERE/'report.json')
    previous=load(PREVIOUS/'report.json')
    screen=load(HERE/'data/audit.json')
    check(report['lock']==sha(HERE/'FREEZE.sha256'),'seal')
    check(report['identity']['prior']==previous['initial'],'prior')
    restored=report['identity']['final']
    check(restored==list(previous['files'].values())[-1]['editor']['after'],'final')
    check(set(report['repos'])==set(ARMS) and not select()[HOLD]['files'],'scope')
    for i,repo in enumerate(ARMS):
        panel=load(HERE/'data'/(repo+'.json'))
        check(list(panel)==list(screen[repo])==[r[0] for r in select()[repo]['files']],'selected')
        names=[k for k,r in panel.items() if r]
        entry=report['repos'][repo]
        check(list(entry['files'])==names and entry['complete']==(len(names)==64),'coverage')
        head=restored
        n=0
        subset={key:[] for key in ('all','kept','excluded','strict')}
        for key in names:
            row=entry['files'][key]
            receipt=row['receipt']
            check(receipt['before']==head and row['previous']==106170+n and receipt['previous']==93936+n,
                  'reset or clock')
            head=receipt['after']
            a=screen[repo][key]
            check(row['n']==len(panel[key])==receipt['n']==a['n'],'sizes')
            check(max(receipt[k] for k in ('peak','error','protected','log_gap','silent'))<2e-4,'drift')
            if not n:
                check(row['nll']['rolling']==row['nll']['endpoint'],'first')
            n+=row['n']
            if row['n']>=8:
                check(a['score']==max(a['previous']['score'],a['other']['score']) and
                      (a['score']<.80)==(a['status']=='kept'),'screen')
                check(a['other']['total']==sum(v['n']>=8 for v in screen[ARMS[1-i]].values()),'cross check')
            for k,v in row['guard'].items():
                check(v['worst']<=np.log(4/3)+1e-12 and v['interval']<=np.log(2)+1e-9,'guard')
            for k,q in [('p128_head','p128_formula'),('endpoint','endpoint_formula'),('rolling','rolling_formula')]:
                check(abs(row['nll'][k]-row['nll'][q])<2e-4,'formula')
            subset['all'].append(row)
            subset['kept' if a['status']=='kept' else 'excluded'].append(row)
            if a['status']=='kept' and a['score']<.60:
                subset['strict'].append(row)
        for key,rows in subset.items():
            stats=entry['sections'][key]
            check(len(rows)==stats['files'] and sum(r['n'] for r in rows)==stats['n'],'subset')
            if not rows:
                continue
            vals={k:[r['nll'][k] for r in rows] for k in METHODS}
            for k,x in vals.items():
                check(abs(np.mean(x)-stats['macro'][k])<1e-12,'macro')
                check(sum(r['correct'][k] for r in rows)==stats['slices']['all']['correct'][k],'accuracy')
            for a,by in stats['pairs'].items():
                for b,v in by.items():
                    check(pair(vals[a],vals[b])==v,'paired')
            for prefix in ('endpoint','rolling'):
                rejected=stats['slices'][prefix+'_rejected']
                accept=stats['slices'][prefix+'_accepted']['n']
                check(accept+rejected['n']==stats['n'] and
                      accept==sum(r['guard'][prefix+'_guarded']['accepted'] for r in rows),'gate count')
                if rejected['n']:
                    check(rejected['micro'][prefix+'_guarded']==rejected['micro'][prefix+'_dual'],'fallback')
        print(repo,len(names),n,head)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--cache',type=Path)
    p.add_argument('--masks-only',action='store_true')
    opts=p.parse_args()
    if opts.cache:
        check_labels(opts.cache)
    if not opts.masks_only:
        review()
