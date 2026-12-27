"""Post-hoc checks of AUC ties and rounding. No model selection."""
import replicate as main
from pathlib import Path
import json
import numpy as np
from sklearn.metrics import roc_auc_score
import data
from data import check,sha
import statistics_audit
import fit

EPS=2.**-46

def box(scores,y,radius):
    """Exact extrema on the represented interval box. Scores need not be probabilities."""
    check(radius>=0 and np.isfinite(radius),'radius')
    s=(2*y-1)*radius
    return np.array([roc_auc_score(y,scores-s),roc_auc_score(y,scores+s)])

def head_ties(a,b,y):
    aa=roc_auc_score(y,a)
    ab=roc_auc_score(y,b)
    lo,hi=box(a,y,EPS)
    check(abs(a-b).max()<EPS/2 and lo-1.e-14<=ab<=hi+1.e-14,'AUC envelope')
    quant=lambda p:roc_auc_score(y,np.round(p,12))
    return [aa-ab,quant(a)-quant(b),lo,hi]

def simple32(model,z,y,tr,te):
    m=model.clone()
    m.W=[w.astype('f') for w in model.W]
    m.b=[b.astype('f') for b in model.b]
    outcome=fit.bp(m,z[tr].astype('f'),y[tr])[200]
    check(outcome.W[0].dtype==np.float32,'single precision')
    outcome.W=[w.astype(float) for w in outcome.W]
    outcome.b=[b.astype(float) for b in outcome.b]
    return float(np.mean(outcome.logits(z[te]).argmax(1)==y[te]))

def audit():
    src=data.chain()
    book=json.loads((data.HERE/'outcomes.json').read_bytes())
    check(book['source_manifest']==src,'source')
    for k,v in book['files'].items():
        check(v==sha((data.HERE/k).read_bytes()),'code')
    rec=statistics_audit.receipt()
    anomalies=[]
    circles=[]
    warm=[]
    for j in (0,1):
        for t in data.TARGET:
            d,y,_=data.rows(t,j)
            for i in range(5):
                model,z,tr,te=main.reconstruct(t,j,i,d,y)
                ref=rec[data.name(t,j),i,'wsp']
                refwarm=rec[data.name(t,j),i,'wsp+finetune']
                inp=fit.prob(model.logits(z))[te,1]
                v=y[te]
                e=roc_auc_score(v,inp)-ref['roc_auc']
                if abs(e)>1.e-12:
                    lo,hi=box(inp,v,EPS)
                    anomalies.append(dict(dataset=data.name(t,j),split=i,delta=e,
                        published_inside=bool(lo-1.e-14<=ref['roc_auc']<=hi+1.e-14),
                        bounds=[lo,hi]))
                a,b,_=fit.head(model,z[tr],y[tr])
                scores=[fit.prob(m.logits(z))[te,1] for m in (a,b)]
                if t in data.STUDY:
                    circles.append(head_ties(*scores,v))
                warm.append(simple32(model,z,y,tr,te)-refwarm['accuracy'])
    x=np.array(circles).reshape(2,45,4)
    tests={}
    for k,a in zip(('named','blind'),x):
        tests[k]=dict(raw_above_1e_12=int(np.sum(abs(a[:,0])>1.e-12)),
                      raw_mean=float(a[:,0].mean()),raw_max=float(abs(a[:,0]).max()),
                      rounded_above_1e_12=int(np.sum(abs(a[:,1])>1.e-12)),
                      rounded_mean=float(a[:,1].mean()),rounded_max=float(abs(a[:,1]).max()),
                      independent_box_means=a[:,2:].mean(0).tolist())
    different=book['groups']['different']['tasks']
    gap=book['groups']['matched']['full_gap']*6
    fixed=gap+sum(book['tasks'][t]['named']['full']['wsp'][0] for t in different)
    return dict(code=sha(Path(__file__).read_bytes()),replay=sha((data.HERE/'outcomes.json').read_bytes()),
                radius=EPS,anomalies=anomalies,heads=tests,
                warm_numpy32=dict(max_abs=float(np.max(np.abs(warm))),n=len(warm),
                                  mean_abs=float(np.mean(np.abs(warm))),
                                  above_1e_10=int(np.sum(np.abs(warm)>1.e-10))),
                missing_blind_counterfactual=[(fixed-3)/9,fixed/9],
                lower_bound_positive_if_three_blind_mean_below=fixed/3)

if __name__=='__main__':
    print(json.dumps(audit(),indent=2,sort_keys=True))
