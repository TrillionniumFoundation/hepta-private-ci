"""Post-registration integrity audit. Optionally repeat every mask perturbation."""
import re
from math import comb,fsum,log
import numpy as np
from registry import *
from operand import features,events
from extract import OPS
from continue_mixture import ALL,EXPERTS
from combine_reports import PRIMARY,accepted
from receiver import METHODS,digest


def check_labels(cache):
    for repo in ARMS:
        panel=load(HOME/'data'/(repo+'.json'))
        side=iter(unpack(HOME/'data'/(repo+'.npz'),{k:v for k,v in panel.items() if v}))
        total=0
        for name,blob,n in inventory()[repo]['files']:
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


def pairs(a,b):
    delta=[x-y for x,y in zip(a,b,strict=True)]
    w=sum(v<-1e-10 for v in delta)
    l=sum(v>1e-10 for v in delta)
    score=min(1.,2*sum(comb(w+l,i) for i in range(1+min(w,l)))/2**(w+l))
    omit=max((fsum(delta)-v)/(len(delta)-1) for v in delta)
    return w,l,score,omit,fsum(delta)/len(delta)


def review():
    out=HOME/'results'
    test=load(HOME/'report.json')
    dev=load(DEV/'results/report.json')
    mask=load(out/'audit.json')
    details=load(out/'mixture.json')
    controls=load(out/'controls.json')
    check(test['seal']==details['seal']==controls['seal']==sha(HOME/'FREEZE.sha256'),'seal')
    check(tuple(test['primary'])==PRIMARY,'primary choices')
    for i,repo in enumerate(ARMS):
        group=test['repos'][repo]
        origin=dev['repos'][repo]
        state=details['repos'][repo]
        rows=state['files']
        old=controls['repos'][repo]
        panel=load(HOME/'data'/(repo+'.json'))
        check(list(panel)==[r[0] for r in inventory()[repo]['files']]==list(mask[repo]),'intake')
        check(list(rows)==list(old)==[n for n,v in panel.items() if v],'all scored')
        check(group['complete']==(len(rows)==len(panel)),'coverage')
        check(state['warm']['head']==origin['state']['weight'] and
              state['warm']['wallet']==list(origin['files'].values())[-1]['wallet'],'origin')
        check(max(max(state[k].values()) for k in ('prefix','local_prefix','fresh_prefix'))<log(24)+1e-8,
              'regret')
        t=origin['events']+1
        source=state['warm']['source']
        seen=711
        opposite=sum(v['n']>=8 for v in mask[ARMS[1-i]].values())
        for path,v in rows.items():
            n=len(panel[path])
            o=old[path]
            a=mask[repo][path]
            check(n==a['n']==v['n']==o['n'] and t==v['start'],'events')
            check(o['receipt']['before']==source and v['source']==o['receipt']['after'],'calibration')
            check(o['previous']==106170+t-1 and o['receipt']['previous']==93936+t-1,'counts')
            for g in o['guard'].values():
                check(g['interval']<=log(2)+1e-9 and g['worst']<=log(4/3)+1e-12,'fallback')
            source=v['source']
            t+=n
            wallet=list(map(int,v['wallet']))
            check(len(wallet)==12 and min(wallet)>0 and sum(wallet)<=12*(2**40)*t*t,'wallet')
            if n>=8:
                check(a['prior']['total']==seen and a['opposite']['total']==opposite and
                      a['first_short']['total']==13 and a['older_short']['total']==16,'reference count')
                check(a['score']==max(a[k]['score'] for k in ('prior','opposite','first_short')) and
                      a['tiny_score']==max(a['score'],a['older_short']['score']),'screening')
                seen+=1
        target=out/state['state']['file']
        check(sha(target)==state['state']['sha'],'head file')
        with np.load(target,allow_pickle=False) as data:
            check(data['wallet'].tolist()==v['wallet'] and int(data['t'].item())==t and
                  digest(data['W'])==v['residual']==state['state']['weight'],'physical state')
        for key,item in group['groups'].items():
            names=[k for k,v in mask[repo].items() if accepted(key,v)]
            total=sum(len(panel[k]) for k in names)
            check(item['files']==len(names) and item['n']==total,'coverage')
            if not names:
                continue
            values={}
            for name in names:
                values[name]=dict(rows[name]['nll'])
                values[name].update({'prior_'+k:v for k,v in old[name]['nll'].items()})
            for method in item['macro']:
                x=[values[k][method] for k in names]
                check(abs(fsum(x)/len(x)-item['macro'][method])<1e-12,'macro')
                check(abs(fsum(values[k][method]*len(panel[k]) for k in names)/total-
                          item['micro'][method])<1e-12,'micro')
            if len(names)>=2:
                for b in PRIMARY:
                    w,l,p,omit,delta=pairs([values[k]['global'] for k in names],[values[k][b] for k in names])
                    rec=item['pairs']['global'][b]
                    check((w,l,p)==(rec['wins'],rec['losses'],rec['p']) and
                          abs(omit-rec['omit'][1])<1e-12 and abs(delta-rec['delta'])<1e-12,'pair')
                    passed=total>=150 and len(names)>=12 and p<.05 and omit<0 and delta<-.001
                    check(passed==item['verdict'][b],'verdict')
            check(item['passing']==all(item['verdict'].values()),'group')
        check(group['passing']==(group['complete'] and all(group['groups'][k]['passing']
                                                for k in ('all','kept'))),'overall')
        print(repo,len(rows),t-1-origin['events'],group['passing'])
    check(test['passing']==all(g['passing'] for g in test['repos'].values()),'joint')


if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('--cache',type=Path)
    arg.add_argument('--masks-only',action='store_true')
    args=arg.parse_args()
    verify()
    if args.cache:
        check_labels(args.cache)
    if not args.masks_only:
        review()
