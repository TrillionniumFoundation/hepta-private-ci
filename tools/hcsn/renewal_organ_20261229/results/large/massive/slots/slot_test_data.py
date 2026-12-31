"""Additional post-study split. Its intents have already been scored in earlier work."""
from slot_data import *
from slot_terms import TAGS,T
from math import comb
import numpy as np
def project(d,source,prior,part):
    need(part=='test','split')
    X=read(prior,part,'x')
    Y=read(prior,part,'y')
    first=[set(),set()]
    if part=='test':
        for q in ('dev','train'):
            for row in read(prior,q,'x'):
                for j,x in enumerate(row):first[j].add(norm(x))
    for row in Extension().items:first[0].add(norm(row[1]))
    for line in (d/'requests.tsv').read_text().splitlines():
        for q in first:q.add(norm(line.split('\t')[1]))
    keys=[]
    for loc in LOCALES:
        raw=(source/(loc+'.jsonl')).read_bytes()
        need(sha(raw)==ARCHIVE['members'][loc+'.jsonl'][1],'member')
        group={}
        for line in raw.splitlines():
            row=json.loads(line)
            if row['partition']!=part:continue
            i=int(row['id'])
            t=row['utt']
            labels,ok=parse(row['annot_utt'],t)
            need(i not in group and loc==row['locale'],'group')
            group[i]=[t,LABELS.index(row['intent']),labels,ok]
        keys.append(group)
    need(keys[0].keys()==keys[1].keys()and len(keys[0])==len(X),'ids')
    y=[];keep=[]
    for i,item in enumerate(sorted(keys[0])):
        a=[group[item]for group in keys]
        need([r[0]for r in a]==X[i] and [r[1]for r in a]==Y[i],'identity')
        y.append([r[1:]for r in a])
        st=[norm(r[0])for r in a]
        keep.append(all(t and t not in first[j]for j,t in enumerate(st)))
        for j,t in enumerate(st):first[j].add(t)
    save(d,'slot_source.json',dict(part=part,n=len(X),novel=sum(keep),x=dump(d,'utterances.json',X),
        y=dump(d,'answers.json',y),keep=dump(d,'filter.json',keep)))

def pair(c,b,m):
    z=lambda f:int(np.count_nonzero(m&f))
    a=z(c&~b);d=z(b&~c)
    return dict(n=z(m),correct=z(c),old=z(b),win=a,loss=d,
        one_sided=sum(comb(a+d,i)for i in range(a,a+d+1))/2**(a+d))
def check(d,src,result,pin,part='test'):
    raw=(result/'slot_seal.json').read_bytes()
    need(sha(raw)==pin,'must seal predictions before grading')
    locked=json.loads(raw)
    need(locked['input']==sha((src/'utterances.json').read_bytes()),'inputs')
    need(locked['source']==sha((src/'slot_source.json').read_bytes()) and locked['part']==part,'panel')
    def load(name,key):
        b=(result/name).read_bytes()
        need(sha(b)==locked[key],'order')
        return json.loads(b)
    pred=load('routes.json','routes')
    terms=load('terms.json','terms')
    Y=[r for pair_y in get(src,'y')for r in pair_y]
    k=np.asarray(get(src,'keep'))
    n=len(k)
    need(n=={'test':2974}[part]==locked['n'] and len(Y)==2*n and k.dtype==bool,'size')
    labels=np.array([r[0]for r in Y])
    eligible=np.isin(labels,(2,9))
    truth=[[s for s in v if s[2]in TAGS]for j,v,ok in Y]
    timed=np.array([bool(t)for t in truth])&eligible
    exactclock=np.array([any(s[2]==T for s in t)for t in truth])&eligible
    support=np.array([ok for _,_,ok in Y])
    def score(key,slots):
        codes=np.array(pred[key])
        same=codes==labels
        chosen=np.isin(codes,(2,9))
        fields=terms[slots]
        correct=same&support&np.array([t==g for t,g in zip(truth,fields)])
        all_slots=same&support&np.array([t==r[1]for t,r in zip(fields,Y)])
        emit=chosen&np.array([bool(t)for t in fields])
        return dict(route=same,correct=correct,full=all_slots,chosen=chosen,emit=emit,
            wrong=chosen&~same,false=chosen&~eligible,false_timed=emit&(~eligible|~correct))
    arms={s:score(s,s if s in terms else 'hcsn')for s in pred}
    arms['simple_base']=score('base','simple')
    arms['chart_base']=score('base','chart')
    def aligned(f):return f.reshape(n,2).all(1)
    def grade_arm(row,old,mask):
        m=np.repeat(mask,2)
        panel={}
        for tag,query in [('en',np.arange(2*n)%2==0),('zh',np.arange(2*n)%2==1)]:
            idx=m&query
            tab={k:pair(row[z],old[z],idx&filter_)for k,z,filter_ in [
                ('intent','route',idx),('exact_time','correct',timed),('any_schedule','correct',eligible),
                ('full_slots','full',timed),('clock','correct',exactclock)]}
            for z in ('chosen','emit','wrong','false','false_timed'):
                tab[z]=int((idx&row[z]).sum())
            tab['new_wrong']=int((idx&row['wrong']&~old['wrong']).sum())
            tab['new_false']=int((idx&row['false']&~old['false']).sum())
            tab['fixed_wrong']=int((idx&~row['wrong']&old['wrong']).sum())
            panel[tag]=tab
        panel['both']={k:pair(aligned(row[z]),aligned(old[z]),mask&aligned(f))for k,z,f in [
            ('intent','route',m),('exact_time','correct',timed),('any_schedule','correct',eligible),
            ('full_slots','full',timed),('clock','correct',exactclock)]}
        return panel
    panels={}
    for label,mask in [('strict',k),('all',np.ones(n,bool))]:
        reports={s:grade_arm(v,arms['base'],mask)for s,v in arms.items()}
        comparison={s:grade_arm(arms['m1'],arms[s],mask)for s in ('ewma','reset','chart','both')}
        panels[label]=dict(n=int(mask.sum()),bad_annotations=int((np.repeat(mask,2)&eligible&~support).sum()),
            reports=reports,comparison=comparison)
        print(label,reports['m1']['both']['exact_time'],flush=True)
    save(d,'slot_test_report.json',dict(part=part,pin=pin,panels=panels))
