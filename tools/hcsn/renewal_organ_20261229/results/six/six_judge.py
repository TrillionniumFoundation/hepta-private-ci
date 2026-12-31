"""Only score previously sealed arrays, emit aggregate results."""
from collections import defaultdict
from fractions import Fraction
from math import comb
import numpy as np,json
from six_blind import ARMS,read,legal,sha
from six_seal import open_seal
from six_pool import Binder,checked
from six_data import token
from six_second import score
from six_devscore import save,evaluate
DEV='e3028ef76b3dab73959590bf79b33bcb00e08fa10569819e2d648c1266ae596a'
SYN='f440e5fd635d2fad1a47de95ef2e1b2a34ad38b70a181b4bed135becaa9e61ef'
def targets(src):
    checked(src,'json')
    rows=[]
    for part in ('hold0','hold1'):
        tab=Binder(src,part,False)
        try:
            for who,r in tab.rows:
                y=token(r['UTTERANCE']if r['STATUS']=='CORRECT'else r['TRANSCRIPTION'])
                rows.append([who,int(r['COND']=='l')]+y)
        finally:tab.close()
    return np.asarray(rows,dtype='<i4')
def paired(t,y,a,b,count,nominal=False,four=False):
    by=defaultdict(lambda:[0,0,0])
    gains=losses=0
    for i,(who,mode,*ref)in enumerate(t.tolist()):
        if count>=0 and who%5!=count:continue
        def hit(k):
            p=y[k][i].tolist()
            return int(min(ref+p)>=0 and all(p[j]==ref[j]for j in ((0,1,3,4) if four else range(6))))
        r,s=hit(a),hit(b)
        z=by[who];z[0]+=1;z[1]+=r;z[2]+=s
        gains+=s>r;losses+=s<r
    pos=neg=0;delta=Fraction(0);n=0
    for m,r,s in by.values():
        if nominal:m=100
        n+=m;pos+=s>r;neg+=s<r;delta+=Fraction(s-r,m)
    delta/=len(by);m=pos+neg
    p=Fraction(sum(comb(m,j)for j in range(m+1)if abs(2*j-m)>=abs(pos-neg)),1<<m)
    return dict(n=n,gains=gains,losses=losses,net=gains-losses,delta=float(delta),up=delta>0,
        sign=[pos,neg,len(by)-m],p=[p.numerator,p.denominator])
def verify(t,y,report):
    extra={}
    for nom,name in enumerate(('actual','nominal')):
        tests=[]
        for fold,i in [('hold0',0),('hold1',1),('combined',-1)]:
            cell=report[name][fold]['all']
            for metric in ['six','four']:
                x=paired(t,y,'ediff4','hdiff4',i,nom,metric=='four')
                v=cell['pair'][metric];s=v['speaker_sign']
                if not (x['n']==cell['n']and all(x[k]==v[k]for k in ['gains','losses','net'])and
                        x['delta']==v['speaker_macro_delta'] and x['up']==v['macro_increased'] and
                        x['sign']==[s[k]for k in ('positive','negative','tie')] and
                        x['p']==[s['numerator'],s['denominator']]):raise ValueError('scorer disagreement')
                if metric=='six':
                    tests.append((x['up']and x['net']>0) if i>=0 else 20*x['p'][0]<x['p'][1])
            for a,b in [('hdiff0','hdiff4'),('ediff0','ediff4'),('duration','hdiff4'),('duration','ediff4')]:
                extra.setdefault(name,{}).setdefault(fold,{})[b+'_vs_'+a]=paired(t,y,a,b,i,nom)
        if all(tests)!=report[name]['primary']['passed']:raise ValueError('decision')
    return extra
def synth_result(p,wav,est):
    keys=json.loads(read(p,SYN))
    if len(keys)!=100:raise ValueError('synthetic length')
    labels=[];styles=[]
    for j,r in enumerate(keys):
        k='%03d.wav'%j
        if r['file']!=k or sha((wav/k).read_bytes())!=r['sha256']:raise ValueError('synthetic identity')
        labels.append(r['y']);styles.append(r['style'])
    truth=np.asarray(labels,dtype='<i4')
    if not legal(truth,100)or truth.min()<0 or len(set(styles))!=4:raise ValueError('synthetic labels')
    g={str(k):np.asarray(styles)==k for k in set(styles)}
    g['all']=np.ones(100,bool)
    return {k:{n:evaluate(truth[m],est[n][m])for n in ARMS} for k,m in g.items()}
def judge(jobs,pins,seal,lock,src,dev,key,wav,d):
    pred=open_seal(jobs,pins,seal,lock)
    t=targets(src)
    y={k:np.vstack([pred[part][k]for part in ('hold0','hold1')])for k in ARMS}
    read(dev,DEV)
    with np.load(dev,allow_pickle=False)as f:learn=f['meta']
    result=score(t,y,learn,'ediff4','hdiff4')
    extra=verify(t,y,result)
    for fold,sel in [('combined',slice(None)),('hold0',slice(1100)),('hold1',slice(1100,None))]:
        for n in ARMS:
            g=evaluate(t[sel,2:],y[n][sel]);r=result['actual'][fold]['all']['arms'][n]
            fields=('command','color','preposition','letter','digit','adverb')
            if g['slots']!=[r[k]['correct']for k in fields] or (g['complete'],g['action'],g['abstain'])!=(
                r['six']['correct'],r['four']['correct'],r['refused']):raise ValueError('counts')
    save(d,'grades.json',result)
    save(d,'secondary.json',extra)
    save(d,'synthetic_grades.json',synth_result(key,wav,pred['synth']))
