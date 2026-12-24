"""CPU-only inference of the archived final PLE block. Requires existing activations."""
from pathlib import Path
import hashlib
import json
import os

import torch
from torch import nn
from torch.nn import functional as F
from prepare import bound
from saved import check


def configure():
    os.umask(0o077)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(0)


def config(folder):
    cfg=json.loads((folder/'config.json').read_bytes())['text_config']
    for name,v in dict(hidden_size=512,hidden_size_per_layer_input=512,embedding_dim=768,
                       hidden_activation='gelu_pytorch_tanh',rms_norm_eps=1.e-6).items():
        check(cfg[name]==v,'suffix configuration')
    return cfg


def read_data(cache):
    receipt=json.loads((cache/'private.json').read_bytes())
    def read(path,sha):
        bound(path.read_bytes(),sha)
        return torch.load(path,map_location='cpu',weights_only=True)
    state=read(cache/'initial.pt',receipt['initial'])
    data=[read(cache/f'activation_{i//4:02d}_{i%4}.pt',sha) for i,sha in enumerate(receipt['records'])]
    check(len(data)==64,'prior activations')
    return state,data,torch.stack([v[-1] for v in data]).reshape(16,4,768)


def seal(module):
    digest=hashlib.sha256()
    for key,tensor in sorted(module.state_dict().items()):
        digest.update((key+'\0').encode())
        digest.update(tensor.detach().contiguous().numpy().tobytes())
    return digest.hexdigest()


def normalize(h,gain):
    factor=(h.float().square().mean(-1,keepdim=True)+1.e-6).pow(-.5)
    return (h.float()*factor*gain.float()).to(h.dtype)


class Suffix(nn.Module):
    def __init__(self,cfg,state):
        super().__init__()
        check(cfg['rms_norm_eps']==1e-6,'eps')
        self.ple=nn.Module()
        self.ple.per_layer_input_gate=nn.Linear(512,512,bias=False)
        self.ple.per_layer_projection=nn.Linear(512,512,bias=False)
        self.ple.post_per_layer_input_norm=nn.Module()
        self.ple.post_per_layer_input_norm.register_buffer('weight',torch.ones(512))
        self.norm=nn.Module()
        self.norm.register_buffer('weight',torch.ones(512))
        self.project=nn.Linear(512,768,bias=False)
        self.register_buffer('scale',torch.ones_like(state['scale']))
        self.load_state_dict(state,strict=True)
        self.requires_grad_(False)
        self.eval()

    def forward(self,h,per_layer):
        branch=self.ple
        gain=F.gelu(branch.per_layer_input_gate(h),approximate='tanh')
        delta=branch.per_layer_projection(gain*per_layer)
        out=h+normalize(delta,branch.post_per_layer_input_norm.weight)
        return self.project(normalize(out*self.scale,self.norm.weight))


def group(model,rows):
    features=[]
    for h,x,mask,_ in rows:
        value=(model(h,x).float()*mask).sum(1)/mask.sum(1)
        features.append(F.normalize(value,dim=-1))
    return torch.cat(features).reshape(-1,4,768)
