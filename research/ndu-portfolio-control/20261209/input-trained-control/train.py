"""Cross-fit public-state portfolio rules under proper-risk and service caps."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np

PROGRAM=('stop','history','shared-audio-video')
GAIN=(.5,1.,2.)
REF=4
RISK_PRICES=(0.,.125,.25,.5,1.,2.,4.,8.)
CREDIT_PRICES=(0.,.00025,.001)
ARMS=('original','fixed','mask','encoder')
def read(p):return json.loads(p.read_bytes())
def write(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
def key(x):return hashlib.sha256(('hepta-input-policy-CV-456586-v1|'+x).encode()).hexdigest()


def upper_cost(pi,h=()):
    a=pi.get(json.dumps(h,separators=(',',':')),'stop')
    if a=='stop':return 65+sum(40 if v=='shared' else 25 for v,_ in h)
    return max(upper_cost(pi,h+((a,i),)) for i in (0,1))


def feature(ctx,mask,arm):
    bits=[float(bool(mask&(1<<i))) for i in range(4)]
    return np.array((list(ctx) if arm=='encoder' else [])+bits)


def ridge(X,Y,w):
    weights=w/w.sum()
    center=weights@X;sd=np.sqrt(weights@((X-center)**2))
    sd=np.where(sd<1e-12,1.,sd)
    A=(X-center)/sd
    offset=weights@Y
    beta=np.linalg.solve(A.T@(weights[:,None]*A)+.1*np.eye(A.shape[1]),
                         A.T@(weights[:,None]*(Y-offset)))
    return {'center':center.tolist(),'scale':sd.tolist(),'weights':beta.tolist(),'intercept':offset.tolist()}


def predict(model,X):
    return (X-np.array(model['center']))/np.array(model['scale'])@np.array(model['weights'])+model['intercept']


def choose(rule,X,credit):
    if rule['type']=='constant':return np.full(len(X),rule['index'],dtype=int)
    z=predict(rule['fit'],X);W,R=np.split(z,2,axis=1)
    return (W+rule['risk_price']*R+rule['credit_price']*(credit-65)).argmin(1)


def metrics(data,ix,q,w):
    a=data[ix,q];p=w[ix]/w[ix].sum();v=p@a
    return {'W':float(v[0]),'U':float(1/v[0]),'R':float(v[1]),'credits':float(v[2]),'NLL':float(v[3])}


def main(t,out):
    out.mkdir(exist_ok=False);p=t/'joint-head-control-v1';study=p/'encoder-trained-across-inputs-v1'
    rows=read(study/'training-opportunities/ROWS.json');n=len(rows);assert n==560
    assert all([(v['program'],v['gain']) for v in r['options']]==[(s,g) for s in PROGRAM for g in GAIN] for r in rows)
    mask=np.array([r['mask'] for r in rows])
    w=np.array([int(r['prior'][0])/int(r['prior'][1]) for r in rows]);assert abs(w.sum()-1)<1e-12
    data=np.array([[[z['W'],z['R'],z['C'],z['NLL']] for z in r['options']] for r in rows])
    credit=np.repeat([65,upper_cost(read(p/'solved-v2/FIT-POLICY.json')),155],3)
    features={arm:np.stack([feature(r['encoder_initial'],r['mask'],arm) for r in rows]) for arm in ('mask','encoder')}
    fold=np.zeros(n,dtype=int)
    for m in range(1,16):
        group=sorted(np.where(mask==m)[0],key=lambda i:key(rows[i]['public_sha256']))
        for k,i in enumerate(group):fold[i]=(k+m)%5
    predictions={a:np.full(n,-1,dtype=int) for a in ARMS};frozen=[]
    for outer in range(5):
        te=np.where(fold==outer)[0];dv=np.where(fold==(outer+1)%5)[0];tr=np.where((fold!=outer)&(fold!=(outer+1)%5))[0]
        assert not (set(te)&set(tr) or set(te)&set(dv) or set(tr)&set(dv))
        zero={'type':'constant','index':REF}
        rules={'original':zero}
        cap=metrics(data,dv,np.full(len(dv),REF),w)
        selection={}
        for arm in ('fixed','mask','encoder'):
            if arm=='fixed':
                candidates=[zero]+[{'type':'constant','index':i} for i in range(9) if i!=REF]
            else:
                y=np.concatenate([data[tr,:,0],data[tr,:,1]],axis=1)
                model=ridge(features[arm][tr],y,w[tr])
                candidates=[zero]+[{'type':'linear','fit':model,'risk_price':r,'credit_price':c}
                                   for r in RISK_PRICES for c in CREDIT_PRICES]
            scores=[]
            for j,candidate in enumerate(candidates):
                X=features.get(arm,features['mask'])[dv]
                q=choose(candidate,X,credit);v=metrics(data,dv,q,w)
                if v['R']<=cap['R']+1e-12 and v['credits']<=cap['credits']+1e-12:scores.append((v['W'],j,v))
            _,j,criteria=min(scores,key=lambda x:(x[0],x[1]))
            rules[arm]=candidates[j]
            selection[arm]={'feasible_candidates':len(scores),'choice':j,'dev':criteria}
        for arm,rule in rules.items():
            q=choose(rule,features.get(arm,features['mask'])[te],credit)
            assert np.all(predictions[arm][te]<0)
            predictions[arm][te]=q
        frozen.append({'outer':outer,'FIT':tr.tolist(),'DEV':dv.tolist(),'TEST':te.tolist(),'rules':rules,'caps_from_dev':cap,'selection':selection})
    assert all(np.all(x>=0) for x in predictions.values())
    pred=[{'group':r['group'],'public_sha256':r['public_sha256'],'mask':r['mask'],'fold':int(fold[i]),
           'choices':{k:int(v[i]) for k,v in predictions.items()}} for i,r in enumerate(rows)]
    write(out/'FOLDS-AND-PARAMETERS.json',{'credit_upper':credit.tolist(),'features':'32 context coordinates then 4 least-to-most-significant original mask bits','folds':frozen})
    write(out/'FROZEN-560-PREDICTIONS.json',pred)
    def summarize(ix):
        result={}
        for a,q in predictions.items():
            v=metrics(data,ix,q[ix],w)
            v['choices']=np.bincount(q[ix],minlength=9).tolist();result[a]=v
        return result
    outp={'training_rows_sha256':hashlib.sha256((study/'training-opportunities/ROWS.json').read_bytes()).hexdigest(),
          'all_heldout':summarize(np.arange(n)),'mask':{str(m):summarize(np.where(mask==m)[0]) for m in range(1,16)},
          'evaluation':'One out-of-fold prediction for every original public tensor, no native prospective streams included yet.'}
    write(out/'OOF.json',outp);print(outp['all_heldout'],flush=True)


if __name__=='__main__':main(*(Path(x) for x in sys.argv[1:]))
