"""Independent scalar and recursive point-pricing of the finite head family. No candidate operator imports."""
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import hashlib,itertools,json,math,sys
import numpy as np
T,RAW,FIT,OUT=map(Path,sys.argv[1:])
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def law(logits,s):
    v=np.exp(s*(logits-np.max(logits,axis=-1,keepdims=True)))
    return v/v.sum(axis=-1,keepdims=True)
def near(x,br):
    assert br[0]<=x<=br[1],(x,br)
def kernel(d):
    return sum(np.exp(-c*d) for c in (50.,50./9,.5))/3
def pows(a,b):
    return (a*b,(1-a)*b+a*(1-b),(1-a)*(1-b))
def histkey(h):return json.dumps(h,separators=(',',':'))
act=('shared','image','audio','video','text');features=('image','audio','video')
def table_for_indices(words,rows,ids):
    tab={}
    for j,i in enumerate(ids):
        w=words[i];e=rows[j][i]['events']
        for d in range(len(w)+1):
            h=tuple(zip(w[:d],e[:d]));choice=w[d] if d<len(w) else 'stop'
            assert tab.setdefault(h,choice)==choice
    return tab
def run():
    OLD=T/'run';fits=read(FIT/'FIT_ALL_72.json');main=read(FIT/'RESULT.json')
    assert sha(FIT/'RESULT.json')=='a149ef5329012eee369a2c7bed876204003c20c48fb083051659c152455553a4'
    words=[tuple(w) for w in read(OLD/'words.json')];wi={w:i for i,w in enumerate(words)};y=dict(np.load(OLD/'target.npz'))
    assert len(fits)==72 and len(wi)==156
    cross=[];cert=[]
    for fold in ('fit','test'):
        rows=[read(OLD/fold/f'seed-{i:02d}.json')['records'] for i in range(16)]
        original=[dict(np.load(OLD/fold/f'seed-{i:02d}-observations.npz')) for i in range(16)]
        alt=[dict(np.load(RAW/f'{fold}-{i:02d}'/'variant-array.npz')) for i in range(16)]
        z=np.load(T/'joint-head-control-v1'/'decoder-coordinates-v2'/(fold+'.npz'))['logits']
        options=fits if fold=='fit' else [dict(v['frozen_TEST'],gain=v['gain'],control=name) for name,v in main['frozen_test'].items()]
        for row in options:
            gain=row['gain'];ii=np.array(row['word_indices'])
            fair=[law(a,gain[-1]) for a in np.split(z,[63],axis=-1)]
            eq=[p[:,:,int(l)] for p,l in zip(fair,y['text'])]
            phys={k:np.stack([x[k] for x in (original if g==1 else alt)]).reshape(16,156,-1).astype(np.int64) for k,g in zip(features,gain)}
            d=0;ppdist=0
            for k in features:
                x=phys[k];scale=32767 if k=='audio' else 255;den=x.shape[-1]*scale**2
                d=d+((x-y[k].reshape(1,1,-1).astype(np.int64))**2).sum(-1)/den
                pick=x[np.arange(16),ii];ppdist=ppdist+((pick[:,None,:]-pick[None,:,:])**2).sum(-1)/den
            cost=np.array([[e['cost'] for e in r] for r in rows])
            vals=sum(p/(1+kernel(d+k)+(190-cost)/760) for k,p in enumerate(pows(*eq)))
            tmean=sum(p*kernel(d+k) for k,p in enumerate(pows(*eq)))[np.arange(16),ii].mean()
            picked=[p[np.arange(16),ii] for p in fair]
            jmean=sum(p*kernel(ppdist+k) for k,p in enumerate(pows(*[a@a.T for a in picked]))).mean()
            risk=1+jmean-2*tmean
            near(risk,row['R'])
            htab=table_for_indices(words,rows,ii)
            if fold=='test':
                parent=read(FIT/(row['control']+'-FROZEN_POLICY.json'))
                assert all(parent.get(histkey(h),'stop')==a for h,a in htab.items())
            @lru_cache(None)
            def calc(h,inds,opt):
                w=tuple(a for a,b in h);i=wi[w];stop=math.fsum(float(vals[j,i]) for j in inds)/len(inds)
                if len(h)==3:return stop
                choices=act if opt else (htab.get(h,'stop'),)
                v=[stop] if opt else []
                for a in choices:
                    if a=='stop':v.append(stop);continue
                    sw=wi[w+(a,)];children=defaultdict(list)
                    for j in inds:children[rows[j][sw]['events'][-1]].append(j)
                    term=math.fsum(len(ids)*calc(h+((a,bit),),tuple(ids),opt) for bit,ids in children.items())/len(inds)
                    v.append(1/(1/term+1/16))
                return min(v)
            inds=tuple(range(16));v=calc((),inds,False);near(v,row['W']);near(1/v,row['U'])
            dct={'fold':fold,'gains':gain,'control':row['control'],'W':v,'U':1/v,'R':risk,'max_distance_from_reported_midpoint':max(abs(v-sum(row['W'])/2),abs(risk-sum(row['R'])/2))}
            if fold=='fit' and row['control']=='bellman':
                lo=calc((),inds,True);assert row['unrestricted_lower']<=lo<=row['W'][1];cert.append(lo);dct['unrestricted_DP']=lo
            cross.append(dct)
    assert len(cross)==75 and len(cert)==24
    OUT.mkdir(exist_ok=False)
    p=OUT/'RESULT.json';p.write_text(json.dumps({'scope':'Independent binary64 point check, with exact int64 squared distances; primary interval proof supplies enclosure. No new confidence/population assertion.','frozen_result':sha(FIT/'RESULT.json'),'source':sha(Path(__file__)),'cases':cross,'fit_unrestricted_complete_DP':24,'fit_control_heldout':len(fits),'frozen_test':3,'max_midpoint_deviation':max(c['max_distance_from_reported_midpoint'] for c in cross)},sort_keys=True,indent=2)+'\n')
    print('PASS',sha(p)); 
if __name__=='__main__':run()
