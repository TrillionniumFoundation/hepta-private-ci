"""A host-selected query span conveys no task label. Unknown and unpermitted inputs abstain."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

import torch
from torch.nn.functional import normalize
from ..solve import need,index
from .data import HERE,phrases

METHODS = ("semantic","adam","literal","words","full","unguarded","bare","one","original")


class Encoder:
    def __init__(self,directory):
        from transformers import AutoModel,AutoTokenizer
        spec = json.loads((HERE/"minilm.json").read_bytes())
        folder = Path(directory)
        for name,identity in spec["files"].items():
            path = folder/name
            need(not path.is_symlink() and sha256(path.read_bytes()).hexdigest()==identity)
        opts = dict(local_files_only=True,trust_remote_code=False)
        self.tokenizer = AutoTokenizer.from_pretrained(folder,**opts)
        self.model = AutoModel.from_pretrained(folder,use_safetensors=True,dtype=torch.float32,**opts)
        self.model.requires_grad_(False).eval()
        need(self.model.config.hidden_size==384 and self.model.config.num_hidden_layers==6)

    @torch.no_grad()
    def __call__(self,texts):
        rows = []
        for start in range(0,len(texts),24):
            tokens = self.tokenizer(texts[start:start+24],padding=True,return_tensors="pt")
            need(tokens["input_ids"].shape[1]<=256)
            state = self.model(**tokens).last_hidden_state
            mask = tokens["attention_mask"].float().unsqueeze(-1)
            rows.append(normalize((state*mask).sum(1)/mask.sum(1)))
        return torch.cat(rows)


def words(text):
    return Counter(re.findall(r"[a-z0-9]+",text.lower()))


def dot(left,right):
    # Compute both norms before intersecting the vocabulary.
    a = sum(x*x for x in left.values())
    b = sum(x*x for x in right.values())
    return sum(x*right[t] for t,x in left.items())/max(1,(a*b)**.5)


def choose(similarity,literal,permission):
    n = similarity.shape[1]-96
    need(n in (6,18) and torch.isfinite(similarity).all())
    peak = similarity[:,:n].reshape(len(literal),-1,6).amax(1)
    values,ids = peak.topk(2)
    runner = torch.maximum(values[:,1],similarity[:,n:].amax(1))
    allow = (values[:,0]>=.55)&(values[:,0]-runner>=.05)
    result = torch.zeros_like(peak,dtype=torch.bool)
    result[torch.arange(len(allow)),ids[:,0]] = allow
    result = torch.where(literal.any(1)[:,None],literal,result)
    need((result.sum(1)<=1).all())
    return result & torch.tensor(permission)[:,None]


class Match:
    def __init__(self,encoder,f,method):
        keys,neg = phrases(f)
        if method=="one":
            keys = keys[:6]
        self.mapping = {k:i%6 for i,k in enumerate(keys)}
        self.method = method
        self.encoder = encoder
        self.table = None
        if method=="words":
            self.table = list(map(words,keys+neg))
        elif method!="literal":
            self.table = encoder(keys+neg)

    def __call__(self,bundle):
        text = [row[0 if self.method in ("full","bare") else 1] for row in bundle]
        auth = [self.method in ("unguarded","bare") or row[2] for row in bundle]
        literal = torch.zeros(len(text),6,dtype=torch.bool)
        for j,s in enumerate(text):
            if s in self.mapping:
                literal[j,self.mapping[s]] = True
        if self.method=="literal":
            return literal & torch.tensor(auth)[:,None]
        if self.method=="words":
            matrix = torch.tensor([[dot(x,y) for y in self.table] for x in map(words,text)])
        else:
            matrix = self.encoder(text)@self.table.T
        return choose(matrix,literal,auth)


@torch.no_grad()
def forward(net,data,active,columns):
    idx = index(data)
    if columns is None or not active.any():
        return net(**data,use_cache=False).logits[idx]
    def inject(module,inputs,y):
        result = y.clone()
        result[idx] += (8.*active.float())@columns
        return result
    hook = net.gpt_neox.layers[5].mlp.register_forward_hook(inject)
    try:
        return net(**data,use_cache=False).logits[idx]
    finally:
        hook.remove()
