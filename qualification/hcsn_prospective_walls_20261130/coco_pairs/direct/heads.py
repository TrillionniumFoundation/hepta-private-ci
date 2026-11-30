"""Fit paired CCA and compile the direct image, token or frozen-representation maps."""
import numpy as np
from scipy.linalg import cholesky,solve_triangular,svd
import torch
from torch import nn
import torch.nn.functional as F


def token_frequencies(tokens,vocab):
    counts=np.zeros((len(tokens),vocab+2),dtype=np.float64)
    rows,cols=np.nonzero(tokens);np.add.at(counts,(rows,tokens[rows,cols]),1.)
    return counts/np.maximum(counts.sum(1,keepdims=True),1.)


def fit_pair(images,text,owners):
    a=np.asarray(images,dtype=np.float64)[owners];b=np.asarray(text,dtype=np.float64)
    ma=a.mean(0);mb=b.mean(0);a-=ma;b=b-mb;n=len(a)
    ca=a.T@a/n;cb=b.T@b/n;cross=a.T@b/n
    ca.flat[::len(ca)+1]+=.1;cb.flat[::len(cb)+1]+=.1
    la=cholesky(ca,lower=True);lb=cholesky(cb,lower=True)
    z=solve_triangular(la,cross,lower=True);z=solve_triangular(lb,z.T,lower=True).T
    u,s,vt=svd(z,full_matrices=False,lapack_driver='gesdd')
    wi=solve_triangular(la.T,u[:,:32]);wt=solve_triangular(lb.T,vt[:32].T)
    return {'wi':wi,'bi':-ma@wi,'wt':wt,'bt':-mb@wt,'s':s[:32]}


def apply_head(a,w,b):
    out=(np.asarray(a,dtype=np.float64)@w)+b
    return out/np.maximum(np.linalg.norm(out,axis=1,keepdims=True),1e-12)


class DirectPair(nn.Module):
    """Deployable shape-32 image and averaged-token encoder, written from paired examples."""
    def __init__(self,weights):
        super().__init__()
        self.image=nn.Linear(weights['wi'].shape[0],32,dtype=torch.float64)
        self.tokens=nn.Embedding(weights['wt'].shape[0],32,padding_idx=0,dtype=torch.float64)
        self.text_bias=nn.Parameter(torch.as_tensor(weights['bt'],dtype=torch.float64).clone())
        with torch.no_grad():
            self.image.weight.copy_(torch.as_tensor(weights['wi'].T));self.image.bias.copy_(torch.as_tensor(weights['bi']))
            self.tokens.weight.copy_(torch.as_tensor(weights['wt']))

    def img(self,x):return F.normalize(self.image(x.flatten(1).double()),dim=-1)
    def txt(self,x):
        keep=(x!=0).unsqueeze(-1)
        y=(self.tokens(x)*keep).sum(1)/keep.sum(1).clamp_min(1)
        return F.normalize(y+self.text_bias,dim=-1)


@torch.no_grad()
def front(tower,inputs):
    captured=[]
    def take(module,args):captured.append(args[0].cpu().numpy())
    handle=tower.readout.register_forward_pre_hook(take)
    try:
        tower.eval()
        for slab in inputs.split(64):tower(slab)
    finally:handle.remove()
    return np.concatenate(captured)
