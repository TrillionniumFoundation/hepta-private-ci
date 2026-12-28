"""Separate refusal evidence and class-conditional negative calibration."""
import numpy as np
from sklearn.preprocessing import normalize

from hia_online.check import require
from student.coverage import REQUESTS
from ..intent import label,norm
from ..sparse.model import DENIALS,augmented,cohort,decisions,ridge,rounded,vocabulary

VETO = frozenset("no not never don didn cannot avoid stop without except instead wrong nor neither".split())
FORMS = {
    "prohibitions": ("I forbid you to","refrain from trying to","I prefer not to",
                     "please avoid trying to","you mustn't","under no circumstances should you"),
    "permissions": ("could you","please","I actually want to"),
    "reversals": ("do not hesitate to","never mind my last request please",
                  "I did not mean to stop you please"),
}
COMMANDS = ("cancel my purchase","delete this order","change my destination","reroute my parcel")


def veto(text):
    w = norm(text).split()
    return not VETO.isdisjoint(w) or ("can","t") in zip(w,w[1:])


def block(p,mask):
    return np.where(np.isin(p,[1,2])&mask,3,p)


def gaps(score,i):
    return score[:,i]-np.delete(score,i,axis=1).max(axis=1)


def calibrated(score,y,queries):
    output,stats = {},{}
    for i in (1,2):
        g = gaps(score,i)
        cut = int(g[y!=i].max())
        stats[str(i)] = dict(cut=cut,n=int((y!=i).sum()),
                            subgroups=[dict(topic=j,n=int((y==j).sum()),
                                 positive=int((g[y==j]>0).sum()),
                                 remaining=int((g[y==j]>max(cut,0)).sum())) for j in range(4)])
        output[i] = gaps(queries,i)<=cut
    return output,stats


def train(dev,eval_texts,additional=(),*,return_margins=False):
    available,idx,y,cal = cohort(dev)
    used = set(idx)
    extra = [r for i,r in enumerate(available) if i not in used]
    require(len(extra)+len(cal)+len(idx)==len(dev),"partition")
    vec = vocabulary()
    x = augmented(normalize(vec.fit_transform([s for s,_ in available])[idx]))
    w,_,res = ridge(x,y)
    def features(texts):
        return augmented(normalize(vec.transform(texts)))
    probes = [*REQUESTS["conflicting"],*DENIALS]
    for forms in FORMS.values():
        probes.extend(f+" "+c for f in forms for c in COMMANDS)
    texts = eval_texts+[norm(t) for t in probes]+[norm(t) for t in additional]
    z = features(texts)
    base,stats = rounded(z,w)
    scores,_ = rounded(features([s for s,k in cal+extra]),w)
    p,old_cuts = decisions(np.vstack([scores[:512],base]))
    mask,thresholds = calibrated(scores,np.array([label(k) for s,k in cal+extra]),base)
    one = np.where((p["filtered"]==1)&mask[1],3,p["filtered"])
    two = np.where((one==2)&mask[2],3,one)
    require(np.all((one==p["primary"])|(one==3)),"nonmonotone veto")
    lexical = np.array([veto(t) for t in texts])
    original = [available[i][0] for i in idx if label(available[i][1]) in (1,2)]
    require(len(original)==128,"denial training count")
    prefixes = ("do not","never","please do not","I will not")
    paired = [prefixes[i%4]+" "+s for i,s in enumerate(original)]
    rows = features(original+paired)
    t = np.eye(2)[np.repeat([0,1],128)]
    head,_,err = ridge(rows,t)
    a,_ = rounded(z,head)
    learned = a[:,1]>a[:,0]
    q = dict(baseline=p["primary"],cancel=one,both=two,cancel_scope=block(one,lexical),
             both_scope=block(two,lexical),cancel_learned=block(one,learned))
    evidence = dict(calibration=len(extra)+len(cal),negative=thresholds,old_cuts=old_cuts,
                    head_width=stats["width"],normal_residual=res,denial_residual=err,
                    collisions=len(set(original)&set(paired)))
    n = len(eval_texts)
    if return_margins:
        return q["both"],texts,n+len(probes),evidence,{i:gaps(base,i) for i in (1,2)}
    if additional:
        return q["both"],texts,n+len(probes),evidence
    return {k:v[:n] for k,v in q.items()},{k:stress(v[n:]) for k,v in q.items()},evidence


def stress(p):
    n = 4+len(DENIALS)
    out = dict(conflicts=p[:4].tolist(),correct=int((p[:4]==[0,1,2,3]).sum()),
               denied_changes=int(np.isin(p[4:n],[1,2]).sum()))
    for name,forms in FORMS.items():
        length = len(forms)*len(COMMANDS)
        r = p[n:n+length]
        out[name] = dict(n=length,mutations=int(np.isin(r,[1,2]).sum()),
                         correct_topic=int((r==np.tile([1,1,2,2],len(forms))).sum()))
        n += length
    require(n==len(p),"probe counts")
    return out
