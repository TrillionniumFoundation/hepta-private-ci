"""Exploratory amplitude selection on the validation panel. No gradients. Report both test panels."""
import os,sys
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
import numpy as np
import json,hashlib
from pathlib import Path as P
D=P(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'lit_extension'))
from transfer import parts,save_csv,gate,score,images
from stress import prepare
def work():
    key=prepare()
    plan=D/'stress_plans.json'
    assert hashlib.sha256(plan.read_bytes()).hexdigest()=='dc68b2b26d08ac2ef9d09ebff89c2efae048f8d7bce04637d37f2f4073564caf'
    q=json.loads(plan.read_text())
    rows=[];tot=[]
    for ds in ('mnist','fashion'):
        folder=D.parent/'lit_data'
        x,y,_,test,_,validation=parts(folder,ds)
        xx,yy=images(folder/ds,'t10k')
        sets={k:(x[i].astype(float)/255.,y[i])for k,i in [('validation',validation),('internal',test)]}
        sets['official']=(xx.astype(float)/255.,yy)
        for id,r in key.items():
            if r['ds']!=ds:continue
            with np.load(D/'masked'/(id+'.npz'))as f:a,b,w,c=[f[k] for k in ('A','b','W','c')]
            cache={}
            for k,(u,v) in sets.items():
                h=np.maximum(0.,u@a.T+b);logits=h@w.T+c
                cache[k]=(h,logits,np.argsort(r['cols'])[v],v)
            for item in [p for p in q if p['id']==id and p['mode']!='omit_healthy']:
                row=item['row']
                def menu(k):
                    h,z,target,v=cache[k]
                    if row<0:return [score(v,z.argmax(1)==target)]
                    step=h@(np.asarray(item['W'])-w[row])+item['c']-c[row]
                    z2=z.copy();z2[:,row]=-np.inf
                    alt=z2.argmax(1);best=z2.max(1)
                    def predict(s):
                        value=z[:,row]+s*step
                        return np.where((value>best)|((value==best)&(row<alt)),row,alt)
                    assert np.array_equal(predict(0),z.argmax(1))
                    return [score(v,predict(j/8)==target)for j in range(9)]
                val=menu('validation')
                choice={'fixed':len(val)-1}
                for cap in (.01,.02):
                    ok=[i for i,a0 in enumerate(val)if round(float((val[0]-a0).max()),14)<=cap]
                    choice['cap'+str(int(cap*100))]=max(ok,key=lambda i:(round(float(val[i].mean()),14),-i))
                for panel in ('internal','official'):
                    out=menu(panel)
                    for name,i in choice.items():
                        rows.append(dict(case=r['case'],setting=item['mode'],panel=panel,rate=item['rate'],policy=name,
                                    healthy=int(r['target']<0),amplitude=i/8,pass_gate=int(gate(out[0],out[i])),
                                    gain=100*(out[i]-out[0]).mean(),worst=100*max(0.,(out[0]-out[i]).max())))
    for t in ('internal','official'):
        for mode in ('with_healthy','siblings','isolated'):
            for r in (1,5,20):
                for policy in ('fixed','cap1','cap2'):
                    z=[x for x in rows if x['setting']==mode and x['panel']==t and x['rate']==r and x['policy']==policy]
                    h=[x for x in z if x['healthy']];a=[x for x in z if not x['healthy']]
                    assert len(a)==15
                    tot.append(dict(panel=t,mode=mode,rate=r,policy=policy,nonzero=sum(x['amplitude']>0 for x in a),
                            mean_scale=np.mean([x['amplitude']for x in a]),mean_gain=np.mean([x['gain']for x in a]),
                            passed=sum(x['pass_gate']for x in a),max_drop=max(x['worst'] for x in a),
                            healthy=len(h),changed_healthy=sum(x['amplitude']>0 for x in h)))
    save_csv(D/'results/dose.csv',rows)
    save_csv(D/'results/dose_totals.csv',tot)
if __name__=='__main__':work()
