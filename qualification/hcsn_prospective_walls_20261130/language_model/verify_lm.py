"""Independent enumeration and differentiation for packet law, masks, and source index shifts."""
from pathlib import Path
import argparse
import json
import math
import torch
from lm import Model,T,bern,split,table_tensor


def verify(raw,features):
    torch.set_num_threads(1);torch.manual_seed(120)
    table=table_tensor(features).double()
    reshaped=table.reshape(8,8,4).permute(1,0,2).reshape(8,32)
    bits=((torch.arange(64)[:,None]>>torch.arange(6))&1).bool()
    def fast(q):
        return ((bern(q[:,:3])@reshaped).reshape(-1,8,4)*bern(q[:,3:]).unsqueeze(-1)).sum(1)
    def full(q):
        return torch.where(bits,q[:,None],1-q[:,None]).prod(-1)@table
    corner=(fast(bits.double())-table).abs().max().item()
    q=torch.rand(128,6,dtype=torch.float64).requires_grad_()
    probes=torch.randn(128,4,dtype=q.dtype)
    err=(fast(q)-full(q)).abs().max().item()
    grad=(torch.autograd.grad((fast(q)*probes).sum(),q)[0]-
          torch.autograd.grad((full(q)*probes).sum(),q)[0]).abs().max().item()
    assert corner==0 and err<1e-12 and grad<1e-12
    parts,source=split(raw)
    dic={v:k for k,v in enumerate(source["vocab"])}
    for samples,(lo,hi) in zip(parts,source["target_ranges_inclusive"]):
        all_targets=torch.tensor([dic[x] for x in raw[lo:hi+1]],dtype=torch.uint8)
        assert torch.equal(samples[:,1:].reshape(-1),all_targets)
    sizes={}; causal={}
    for arm in ("hepta","lif","transformer"):
        m=Model(arm,table.float(),len(dic))
        x=parts[1][:2,:-1].long()
        z=m(x).log_softmax(-1)
        early={}
        for j in [1,7,16,31]:
            with torch.no_grad():
                e=(z[:,:j]-m(x[:,:j]).log_softmax(-1)).abs().max().item()
            # Retain gradients on per-position embeddings independently of repeated character ids.
            embed=m.embed(x).detach().requires_grad_(True)
            out=m.head(m.norm(m.blocks(embed+m.pos[:x.shape[1]])))
            grad_x=torch.autograd.grad(out[:,j-1,:].square().sum(),embed)[0]
            future=float(grad_x[:,j:].abs().max())
            assert e < 1e-4 and future==0
            early[j]={"truncation_error":e,"future_embedding_gradient":future}
        causal[arm]=early
        sizes[arm]=sum(p.numel() for p in m.parameters())
    assert max(sizes.values())/min(sizes.values())<1.05
    return {"physical_interpolation_error":err,"physical_gradient_error":grad,
            "physical_vertex_error":corner,"target_ranges_checked":source["target_ranges_inclusive"],
            "parameter_counts":sizes,"parameter_ratio":max(sizes.values())/min(sizes.values()),
            "prefix_truncation_and_gradients":causal}

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("corpus",type=Path);ap.add_argument("table",type=Path)
    ap.add_argument("out",type=Path);a=ap.parse_args()
    out=verify(a.corpus.read_bytes(),json.loads(a.table.read_text()))
    a.out.write_text(json.dumps(out,indent=2,sort_keys=True,allow_nan=False)+"\n")
