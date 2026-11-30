"""Compare stochastic CCA against all 4,096 paired codewords and held-person signs."""
import itertools
import json
from pathlib import Path
import sys

import numpy as np
import torch
from study import cca,paired,statistics,word_prob,rank_metrics


def mathematical():
    torch.set_default_dtype(torch.float64);torch.set_num_threads(1);torch.manual_seed(601)
    x=torch.randn(7,6,3);z=torch.randn(7,6,3);a=torch.randn(1,4,requires_grad=True);b=torch.randn(1,4);f=torch.randn(64,4)
    p=word_prob(x,a);q=word_prob(z,b);xa,ga,oa=statistics(p,f,True);xb,gb,ob=statistics(q,f,True)
    joint=torch.einsum('ni,nj->ij',p[:,0],q[:,0])/len(x)
    ma=joint.sum(1)@f;mb=joint.sum(0)@f
    exact=(f-ma).T@joint@(f-mb)
    cov_a=(f-ma).T@(joint.sum(1)[:,None]*(f-ma));cov_b=(f-mb).T@(joint.sum(0)[:,None]*(f-mb))
    value=paired(x,z,a,b,f,True,True); expected=cca(cov_a,cov_b,exact,objective=True)
    deriv=torch.autograd.grad(value,a)[0][0,2]; eps=1e-5
    mask=torch.zeros_like(a);mask[0,2]=eps
    fd=(paired(x,z,a+mask,b,f,True,True)-paired(x,z,a-mask,b,f,True,True))/(2*eps)
    tests=dict(cross_cov=(xa.T@xb/len(x)-exact).abs().max().item(),within_cov=max((ga-cov_a).abs().max().item(),(gb-cov_b).abs().max().item()),
               objective=abs(value.item()-expected.item()),gradient_abs=abs(deriv.item()-fd.item()))
    harmonic=np.r_[0.,np.cumsum(1/np.arange(1,8))];ties=np.ones((7,7));v,_=rank_metrics(ties,ties.astype(bool),harmonic)
    tests['all_tied_random_ranking']=float(np.abs(v-[1/7,5/7,harmonic[-1]/7]).max())
    if max(tests.values())>1e-8:raise ValueError(tests)
    return tests


def paired_sign(results):
    pairs=[('priced_direct','priced_mean_only'),('priced_direct','noprice_direct'),('priced_bp','priced_direct'),('raw_cca','priced_bp')]
    out={}
    for x,y in pairs:
        a=results[x]['per_person']['within_person_activity'];b=results[y]['per_person']['within_person_activity']; ids=sorted(a,key=int)
        diff=np.array([a[k][0]-b[k][0] for k in ids]);mu=diff.mean()
        null=np.array(list(itertools.product((-1,1),repeat=len(diff))))@diff/len(diff)
        out[x+' minus '+y]=dict(metric='within-person/activity bidirectional Recall@1',mean=float(mu),positive=int((diff>0).sum()),negative=int((diff<0).sum()),
                              exact_unadjusted_sign_flip_p=float(np.mean(np.abs(null)>=abs(mu)-1e-15)),per_person=dict(zip(ids,diff.tolist())))
    return out


if __name__=='__main__':
    raw=json.loads(Path(sys.argv[1]).read_text());print(json.dumps(dict(numerical=mathematical(),paired=paired_sign(raw)),indent=2))
