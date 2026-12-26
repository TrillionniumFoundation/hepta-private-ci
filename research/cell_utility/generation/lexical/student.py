"""A shared state for action logits and lexical block probabilities."""
from dataclasses import dataclass

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from ..data import require
from .language import BACK
from .records import WIDTH

SEEDS = (24122901, 24122902, 24122903)
CANDIDATES = dict(full=("joint","pooled","sham","blind"), gpt=("gpt",), claude=("claude",),
                  equal=("matched","mixed"))
BRANCHED = {"joint","sham","matched"}


def configure():
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)


class Student(nn.Module):
    def __init__(self, n_actions, n_words):
        super().__init__()
        self.state = nn.Linear(WIDTH,64)
        self.tag = nn.Embedding(3,64,padding_idx=0)
        nn.init.zeros_(self.tag.weight)
        self.decision = nn.Linear(64,n_actions)
        self.embedding = nn.Embedding(n_words+2,16)
        self.output = nn.Sequential(nn.Linear(64+16*BACK+8,64),nn.GELU(),nn.Linear(64,n_words+1))

    def encode(self,x,tag):
        return F.gelu(self.state(x)+self.tag(tag))

    def words(self,state,context,offset):
        history = self.embedding(context).flatten(1)
        return self.output(torch.cat((state,history,offset),1))


def lexical_loss(output, target, logkn):
    logp = F.log_softmax(output,dim=1)
    raw = logp.gather(1,target[:,None]).ravel()
    direct = torch.where(target==output.size(1)-1,-torch.inf,raw)
    exact = torch.logaddexp(direct,logp[:,-1]+logkn)
    return -exact.mean()-.25*raw.mean()


@dataclass
class Data:
    x: torch.Tensor
    actions: torch.Tensor
    labels: torch.Tensor
    message: torch.Tensor
    words: torch.Tensor
    context: torch.Tensor
    offset: torch.Tensor
    tag: torch.Tensor
    sham: torch.Tensor
    na: int
    nw: int

    @property
    def steps(self):
        return (16*len(self.actions)+127)//128


def encode(rows,text,actions,vocab,sham=None):
    labels = {a:i for i,a in enumerate(actions)}
    active = [i for i,r in enumerate(rows) if r.action is not None]
    word,context = text.tokens(vocab)
    return Data(
        torch.from_numpy(np.array([r.state for r in rows],np.float32)),
        torch.tensor(active),
        torch.tensor([labels.get(rows[i].action,-1) for i in active]),
        torch.from_numpy(text.events[text.message]),
        torch.from_numpy(word),torch.from_numpy(context),
        torch.from_numpy(np.eye(8,dtype=np.float32)[np.minimum(text.offset,7)]),
        torch.tensor([1+r.teacher for r in rows]),
        torch.from_numpy(sham+1) if sham is not None else torch.empty(0,dtype=torch.int64),
        len(actions),len(vocab))


def train(data, variant, seed, logkn):
    require((data.tag>0).all() and (data.labels>=0).all(), "source training labels")
    tags = data.sham if variant=="sham" else data.tag
    if variant not in BRANCHED:
        tags = torch.zeros_like(tags)
    torch.manual_seed(seed)
    model = Student(data.na,data.nw)
    optimizer = torch.optim.AdamW(model.parameters(),lr=.003,weight_decay=.01)
    rng = torch.Generator().manual_seed(seed+1)
    route = torch.Generator().manual_seed(seed+2)
    logkn = torch.as_tensor(logkn,dtype=torch.float32)
    for _ in range(data.steps):
        a = torch.randint(len(data.actions),(128,),generator=rng)
        w = torch.randint(len(data.message),(1024,),generator=rng)
        index = torch.cat((data.actions[a],data.message[w]))
        selected = torch.randint(2,(len(index),),generator=route) * tags[index]
        optimizer.zero_grad(set_to_none=True)
        state = model.encode(data.x[index],selected)
        actor = model.decision(state[:128])
        visible = state[128:]
        if variant=="blind":
            visible = torch.zeros_like(visible)
        logits = model.words(visible,data.context[w],data.offset[w])
        loss = F.cross_entropy(actor,data.labels[a]) + lexical_loss(logits,data.words[w],logkn[w])
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(),2.,error_if_nonfinite=True)
        optimizer.step()
    return model.eval()


@torch.inference_mode()
def infer(model, data, variant, batch=2048):
    """No training tags or evaluation labels are consumed by either head."""
    routes = ((0,.5),(1,.25),(2,.25)) if variant in BRANCHED else ((0,1.),)
    states = [(model.encode(data.x,torch.full((len(data.x),),key)),p) for key,p in routes]
    actions = sum(p*model.decision(s[data.actions]).double().softmax(1) for s,p in states)
    yield actions.numpy()
    for i in range(0,len(data.message),batch):
        ix = slice(i,i+batch)
        def scores(s):
            z = s[data.message[ix]]
            if variant=="blind":
                z = torch.zeros_like(z)
            return model.words(z,data.context[ix],data.offset[ix]).double().softmax(1)
        yield sum(p*scores(s) for s,p in states).numpy()
