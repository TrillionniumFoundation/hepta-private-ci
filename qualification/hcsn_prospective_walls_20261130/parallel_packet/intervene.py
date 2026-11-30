"""Paired single-packet inference after changing only the within-cell price drift."""
import json
from pathlib import Path
import sys

import numpy as np
import torch
import fit


def freeze_weights(x,y,target,features):
    w=fit.fisher(x,y,8).requires_grad_(); optimizer=torch.optim.Adam([w],lr=.03)
    for _ in range(40):
        p=fit.word_prob(x,w); h=fit.readout(p,features,target)
        optimizer.zero_grad(); fit.risk(p,features,h,target).backward(); optimizer.step()
    w=w.detach(); return w,fit.readout(fit.word_prob(x,w),features,target)


def score(p,h,features,truth):
    rng=torch.Generator().manual_seed(30659); results=[]
    tables=[f @ h[1:].reshape(8,f.shape[1],-1) for f in features]
    for i in range(0,len(p),10):
        part=p[i:i+10]; n=len(part); draws=4096
        uniforms=torch.rand(n,8,draws,generator=rng)
        codes=torch.searchsorted(part.cumsum(-1).contiguous(),uniforms).clamp(max=63)
        targets=truth[i:i+n,None].expand(-1,draws)
        outcomes=[]
        for table in tables:
            scores=table[torch.arange(8)[None,:,None],codes].sum(1)+h[0]
            acc=(scores.argmax(-1)==targets).double(); nll=-scores.log_softmax(-1).gather(-1,targets[:,:,None])[:,:,0]
            outcomes.append(torch.stack([acc,nll],dim=-1))
        delta=outcomes[0]-outcomes[1]
        results.append(torch.cat([outcomes[0].mean(1),outcomes[1].mean(1),delta.mean(1),delta.var(1)/draws],-1))
    return torch.cat(results).numpy()


def summarize(per):
    n=len(per);rng=np.random.default_rng(28471);indices=rng.integers(n,size=(4096,n))
    means=per.mean(0);boot=per[indices,4:6].mean(1)
    return dict(records=n,physical=means[:2].tolist(),off=means[2:4].tolist(),physical_minus_off=means[4:6].tolist(),
                packet_mc_se=(per[:,6:8].sum(0)**.5/n).tolist(),record_bootstrap_95=np.quantile(boot,[.025,.975],axis=0).T.tolist())


if __name__=='__main__':
    torch.set_default_dtype(torch.float64);torch.set_num_threads(1)
    source=json.loads(Path(sys.argv[1]).read_text()); tables=json.loads(Path(sys.argv[2]).read_text()); out=Path(sys.argv[3]); all_results={}
    features=[torch.from_numpy(np.array(tables[k])) for k in ('physical','off')]
    for name,data in source['corpora'].items():
        x=torch.tensor(data['train']['x']);y=torch.tensor(data['train']['y']);target=torch.nn.functional.one_hot(y,len(data['classes'])).double()
        w,h=freeze_weights(x,y,target,features[0]);p=fit.word_prob(torch.tensor(data['test']['x']),w)
        per=score(p,h,features,torch.tensor(data['test']['y']));all_results[name]=summarize(per)
        all_results[name]['paired_by_record']=per[:,4:6].round(10).tolist()
        out.write_text(json.dumps(all_results,indent=2)+'\n')
        print(name,all_results[name]['physical_minus_off'],flush=True)
