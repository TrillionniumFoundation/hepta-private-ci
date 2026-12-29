"""Retrospective exact-mass check and loss decomposition. No choice of model."""
import argparse
from pathlib import Path
from collections import defaultdict
import numpy as np
from selection import HERE,PREVIOUS,ARMS,sources,check,load,save,unpack
from base import Data,commit,train_data,support,WEIGHTS,INIT,softmax,Model,Q


def counters(name):
    with np.load(PREVIOUS/name,allow_pickle=False) as z:
        return z['actual'][0],z['expected'][0]


def nll(mass,y):
    return -np.log(mass[y]/mass.sum())


def reconstruct():
    _,old=train_data()
    first=old+[(r,x) for _,r,x in support()]
    previous=load(PREVIOUS/'data/events.json')
    records=first+unpack(PREVIOUS/'data/features.npz',previous)
    static=[Data(first),Data(records)]
    fixed=[counters('prior.npz'),counters('final.npz')]
    check([int(c.sum()) for c,e in fixed]==[44827,93936],'budgets')
    report=load(HERE/'report.json')['repos']
    screen=load(HERE/'data/audit.json')
    result={}
    for repo in ARMS:
        staged=Data(records)
        actual,expected=(x.copy() for x in fixed[-1])
        errors=defaultdict(float)
        files={}
        for name,(rows,side) in sources(HERE/'data',repo):
            record=report[repo]['files'][name]
            check(int(actual.sum())==record['receipt']['previous'],'counter')
            models=[Model(store) for store in static+[staged]]
            a=np.full((3,7),Q//2,dtype=np.int64)
            b=a.copy()
            dc=np.zeros_like(actual)
            de=np.zeros_like(expected)
            ratios=[np.sqrt((c+.25)/(e+.25)) for c,e in fixed+[(actual,expected)]]
            loss=defaultdict(float)
            for (_,j,y),x in zip(rows,side,strict=True):
                mass={}
                values=[]
                for index,model in enumerate(models):
                    v=model.predict(j,x)
                    values.append(v)
                    g=model.group
                    state=(b[index]+3*a[index])/(4*Q)-.5
                    p=softmax(INIT[g]+6.4*state)@v
                    addr=192*g+32*int(p.argmax())+j
                    prefix=('p128_','endpoint_','rolling_')[index]
                    mass[prefix+'group']=WEIGHTS[g]@v
                    mass[prefix+'dual']=p
                    mass[prefix+'power_only']=p**1.15
                    mass[prefix+'ratio_only']=p*ratios[index][addr]
                    mass[prefix+'formula']=p**1.15*ratios[index][addr]
                # The third and final iteration produced the rolling forecast.
                mass['rolling_frozen']=p**1.15*ratios[1][addr]
                for key,value in mass.items():
                    loss[key]+=float(nll(value,y))
                dc[addr,y]+=1
                de[addr]+=p
                ll=np.log(np.stack(values)[:, :,y])
                z=np.tanh((ll-ll.mean(1,keepdims=True))/4)
                b=(24*b+7*a+16)//32+Q//64
                a=(3*a+4)//8+np.floor(5*Q/16*(1+z)).astype(np.int64)
                for model in models:
                    model.reveal(y)
            actual+=dc
            expected+=de
            commit(staged,rows,side)
            metrics=files[name]={k:v/len(rows) for k,v in loss.items()}
            for k,v in metrics.items():
                if k in record['nll']:
                    error=abs(v-record['nll'][k])
                    check(error<1e-11,'formula '+k)
                    errors[k]=max(errors[k],error)
        groups={}
        for group in ('all','kept','excluded','strict'):
            panel=screen[repo]
            names=[k for k,d in panel.items() if group=='all' or d['status']==group
                   or (group=='excluded' and d['status']!='kept')
                   or (group=='strict' and d.get('score',1)<.60)]
            check(len(names)==report[repo]['sections'][group]['files'],'aggregate')
            groups[group]={key:float(np.mean([files[k][key] for k in names]))
                           for key in next(iter(files.values()))}
        print(repo,len(files),int(actual.sum()),max(errors.values()),flush=True)
        result[repo]=dict(max_errors=dict(errors),macro=groups)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path)
    args=p.parse_args()
    d=reconstruct()
    if args.out:
        save(args.out,d)
    else:
        for repo,record in load(HERE/'analysis.json').items():
            check(max(d[repo]['max_errors'].values())<1e-11,'errors')
            for group,row in record['macro'].items():
                for key,value in row.items():
                    check(abs(d[repo]['macro'][group][key]-value)<1e-11,'macro')
