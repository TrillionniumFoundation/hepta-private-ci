"""Scalar decisions, controller recheck, paired effects and weight replay."""
from collections import Counter,defaultdict
from fractions import Fraction
from statistics import mean
import json
import math
from editor import *


def scalar(seq):
    # Use explicit finite sums, in contrast to a recurrent state update.
    def total(j,n,r):
        return sum(WEIGHT[s,j]*(r**(n-k-1)) for k,s in enumerate(seq[:n]))*(1-r)/(1-r**n)
    return [(.65*total(j,len(seq),.92)+.35*max(total(j,n,.65) for n in range(1,len(seq)+1)))
           *[1.,1.,1.45,1.4][j]+[.010,.005,.002,0][j] for j in range(4)]


def vector_score(z):
    return max(range(4),key=z.__getitem__)


def counterfactual(rows):
    h=Counter(r['repo'] for r in rows)
    u=[[Fraction(0) for _ in range(4)] for _ in FAMILIES]
    for r in rows:
        base=scalar(r['events'])
        label=LABELS.index(r['label'])
        for i in r['markers']:
            if i==31:
                continue
            for k,g in enumerate(GAINS):
                out=vector_score([float(b+g*dv) for b,dv in zip(base,DIR[i])])
                d=int(out==label)-int(vector_score(base)==label)
                u[GROUP[i]][k]+=Fraction(d,2*h[r['repo']])
    return np.array(u,dtype=object)


def table(u):
    gains=[Fraction(0),Fraction(1,2),Fraction(1),Fraction(2)]
    def winner(row):
        return float(max(gains,key=lambda x:(100*row[gains.index(x)]-(x-1)**2/4,-abs(x-1),-x)))
    return [winner(r) for r in u]


def metrics(rows,pred):
    c=Counter()
    by=defaultdict(lambda:defaultdict(list))
    for r,z in zip(rows,pred,strict=True):
        y=LABELS.index(r['label'])
        c[y,z]+=1
        by[r['repo']][y].append(int(y==z))
    primary=mean(mean(mean(col) for col in b.values()) for b in by.values())
    return primary,[[c[i,j] for j in range(4)] for i in range(4)]


def verify():
    for line in (ROOT/'FREEZE.sha256').read_text().splitlines():
        h,p=line.split()
        check(sha(ROOT/p)==h,p)
    folder=ROOT/'results'
    d=data(ROOT/'development.json')
    rows=data(ROOT/'events.json')
    check_rows(rows,ROOT/'data2'/'sources.json')
    all_panels=split(rows)
    ed=data(folder/'editor.json')
    check(ed['events']==sha(ROOT/'events.json'),'events')
    td=counterfactual(d)
    ta=counterfactual(all_panels['A'])
    check(np.allclose(np.asarray(ta,float),ed['feedback_A'],atol=1e-13,rtol=0),'A')
    expected=dict(E0=table(0*td),E1=table(td),E2=table(td/2+ta),pooled=table(td+ta),reset=table(ta))
    check(expected==ed['choices']['B'] and ed['choices']['A']=={k:expected[k] for k in ['E0','E1']},'selection')
    differences={}
    total=0
    worst=0.
    for name in ['direct',*SIZES]:
        if name=='direct':
            controls={key:target(g) for key,g in expected.items()}
        else:
            m,route=load_model(name)
            h=primitive_keys(m,None)
            info=data(folder/(name+'_work.json'))
            path=folder/(name+'.npz')
            check(sha(path)==info['artifact'] and info['route']==digest(route),'identity')
            controls={}
            with np.load(path,allow_pickle=False) as model:
                for key,g in expected.items():
                    check(digest(model[key])==info['edits'][key]['sha256'],'weight')
                    # FP64 intentionally independent recomputation; compare errors before taking decisions.
                    v=h.astype('d')@model[key].astype('d').T
                    worst=max(worst,float(abs(v-np.vstack([target(g),np.zeros(4)])).max()))
                    controls[key]=corrections(h,model[key])
            del m
        for p,rs in all_panels.items():
            run=data(folder/(name+'_'+p+'.json'))
            z=run['base_scores']
            check(run['base_score_sha256']==digest(np.array(z)),'scores')
            if name=='direct':
                check(np.max(abs(np.array(z)-np.array([scalar(r['events']) for r in rs])))<1e-12,'direct')
            expected_predictions={'parent':[vector_score(v) for v in z],
                'votes':[vector_score([sum(WEIGHT[i,j] for i in r['events']) for j in range(4)]) for r in rs]}
            for choice in ed['choices'][p]:
                for j,route in enumerate(ROUTES):
                    pred=[]
                    for v,r in zip(z,rs,strict=True):
                        corr=controls[choice][r['markers'][j]]
                        pred.append(vector_score([a+b for a,b in zip(v,corr)]))
                    expected_predictions[route+'/'+choice]=pred
            check(run['decisions']==expected_predictions,'decision replay')
            direct_decisions=data(folder/('direct_'+p+'.json'))['decisions']
            differences[name+'_'+p]={}
            for arm,yhat in expected_predictions.items():
                total+=len(yhat)
                main,conf=metrics(rs,yhat)
                check(abs(main-run['scores'][arm]['primary'])<1e-14 and
                    conf==run['scores'][arm]['confusion'],'confusion')
                differences[name+'_'+p][arm]=sum(a!=b for a,b in zip(yhat,direct_decisions[arm],strict=True))
            c=run['selected']
            d0=run['primary']['against']
            check(abs(run['primary']['delta']-(run['scores'][c]['primary']-
                  run['scores'][d0]['primary']))<1e-14,'effect')
    check(worst<2e-5,'stored FP32 projection')
    return dict(audited_decisions=total,max_constraint_error=worst,disagreements=differences,
                choices=expected,unread_B_feedback=True,base_scores_replayed_from_archive=True)


if __name__=='__main__':
    print(json.dumps(verify(),indent=2,sort_keys=True))
