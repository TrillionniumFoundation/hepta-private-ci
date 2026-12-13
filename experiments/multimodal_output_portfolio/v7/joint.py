"""Supervised four-stream reconstruction + exact entropic policy gradients for GRID.
Private research inputs. No weights or media leave the original Linux host.
"""
import hashlib
import json
import math
import random
import sys
from pathlib import Path
import wave
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from PIL import Image

if 'compile_quota' not in globals():
    from round_quota import compile_quota

SEEDS = (19931, 22541, 38371)
STEPS = 120
GAMMA = 1.5


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cases(root, split):
    tag = split.upper() if split != 'fit' else 'ORIGINAL'
    names = {'ORIGINAL': ('.','ASR_192'), 'EXTERNAL': ('EIGHT_SPEAKERS','ASR_EXTERNAL_128'),
             'REPLICA': ('REPLICA_256_PACKETS','REPLICA_256_FULL')}
    sub, late = names[tag]
    read = lambda path: json.loads(path.read_bytes())
    items = read(root/sub/'PACKETS.json')['cases']
    early = read(root/f'CENSORED_CTC_{tag}_V1'/'PUBLIC.json')
    if split=='fit':
        items = [r for r in items if r['split']=='fit']
        early = [r for r in early if r['split']=='fit']
    late = {(r['speaker'],r['stem']):r['joint_law'] for r in read(root/late/'ASR.json')['rows']}
    n = len(items)
    assert n == dict(fit=96,external=128,replica=256)[split]
    rows = []
    for r,c in zip(items,early,strict=True):
        f = root/sub/'PACKETS'/r['packet']
        assert digest(f)==r['sha256']==c['packet']
        with np.load(f,allow_pickle=False) as z:
            label = z['target_text']
            assert ((0<=label)&(label<4)).all()
            rows.append([z['public_tokens'][0]-1, z['public_audio'], z['public_image']/255,
                         z['public_video']/255, c['clocks']['1.0']['law'], late[r['speaker'],r['stem']],
                         label[0]*4+label[1], z['target_audio']/32768,
                         z['target_image']/255, z['target_video']/255])
    tokens,a,i,v,early,late,t,ya,yi,yv = [torch.from_numpy(np.stack(c)) for c in zip(*rows)]
    feat = torch.cat((F.one_hot(tokens.long(),4),a.flatten(1),
                      i.flatten(1),v.flatten(1)),1).double()
    for p in (early,late):
        assert torch.all(p>=0) and torch.max(abs(p.sum(1)-1)) < 1.e-8
    return (feat,i,early,late), (t.long(),ya,yi,yv), [r['speaker'] for r in items]


class Budget(torch.autograd.Function):
    @staticmethod
    def forward(ctx, score):
        # A batch contains 32 requests and exactly 16 additional observations.
        x = score.view(-1,32)
        a,b = x.min(1,True).values-45,x.max(1,True).values+45
        for _ in range(60):
            mid=(a+b)*.5
            q=(x-mid).sigmoid()
            bigger=q.sum(1,True)>16
            a,b = torch.where(bigger,mid,a),torch.where(bigger,b,mid)
        assert torch.max(abs(q.sum(1)-16))<1.e-10
        ctx.save_for_backward(q)
        ctx.input_shape = score.shape
        return q.flatten()

    @staticmethod
    def backward(ctx, grad):
        q, = ctx.saved_tensors
        d = q*(1-q)
        g = grad.view_as(d)
        return (d*(g-(d*g).sum(1,True)/d.sum(1,True))).reshape(ctx.input_shape)


class Process(nn.Module):
    """Smooth voltage/reset approximation, not the sampled ancestor."""
    def __init__(self):
        super().__init__()
        self.encode = nn.Sequential(nn.Linear(4868,32),nn.LayerNorm(32),nn.Tanh())
        self.sense = nn.Linear(16,32)
        self.drift = nn.Linear(64,32)
        self.content = nn.Linear(64,32)
        self.heads = nn.ModuleList(nn.Linear(32,n) for n in (16,1024,768,3072))
        self.route = nn.Linear(35,1)
        self.temp = nn.Parameter(torch.zeros(2))

    def step(self,z,v,h,p):
        x = torch.cat((z,torch.tanh(self.sense(p))),1)
        u = .65*v + torch.tanh(self.drift(x)) - .12*h
        e = torch.sigmoid(5*(u-.35))
        c = torch.tanh(self.content(x))
        return z+.45*(.25+.75*e)*(c-z), (1-e)*u, .8*h+e

    def init(self,feat,p):
        c=self.encode(feat)
        s=self.step(c,torch.zeros_like(c),torch.zeros_like(c),p)
        top=p.topk(2,1).values
        score=self.route(torch.cat((s[0],top,-(p*p.clamp_min(1e-30).log()).sum(1,True)),1))
        return s,Budget.apply(6*torch.tanh(score/3))

    def emit(self,s,im,p,signal):
        c,_,_=self.step(*s,p)
        text,a,i,v = (head(c) for head in self.heads)
        temperature=(math.log(2)*torch.tanh(self.temp[signal])).exp()
        logits = p.clamp_min(1e-9).log()/temperature+.6*text
        image=(im+.06*i.tanh().view_as(im)).clamp(0,1)
        video=(im[:,None]+.06*v.tanh().view(-1,4,3,16,16)).clamp(0,1)
        return logits.softmax(1),.25*a.tanh(),image,video


def loss(out, y):
    probs,a,i,v = out
    t,ya,yi,yv = y
    correct=probs.gather(1,t[:,None]).flatten()
    sq=lambda x:x.square().flatten(1).mean(1)
    cost=torch.stack((sq(a-ya),sq(i-yi),sq(v-yv),sq((i-v[:,0])-(yi-yv[:,0]))),1)
    penalty=cost@torch.tensor([2.,30.,30.,10.])
    # Unit loss for the wrong text pair. Integrate this atom exactly.
    moment=(GAMMA*penalty).exp()*(correct+(1-correct)*math.exp(GAMMA))
    return torch.column_stack((moment,correct,cost))


def paired(model,x,y):
    feat,im,e,l=x
    s,w=model.init(feat,e)
    a=loss(model.emit(s,im,e,0),y)
    b=loss(model.emit(s,im,l,1),y)
    return a,b,w


def train_case(x,y,seed,adaptive,out):
    torch.manual_seed(seed)
    model=Process()
    opt=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.002)
    curve=[]
    for it in range(STEPS):
        opt.zero_grad()
        a,b,w=paired(model,x,y)
        if not adaptive:
            w=torch.full_like(w,.5)
        f=(a[:,0]+w*(b[:,0]-a[:,0])).mean().log()/GAMMA
        if it in (0,39,79,119):
            curve.append(f.item())
        f.backward()
        nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
        opt.step()
    checkpoint=out/f'net-{seed}-{int(adaptive)}.pt'
    torch.save(dict(model=model.state_dict(),optimizer=opt.state_dict()),checkpoint)
    copy=Process()
    copy.load_state_dict(torch.load(checkpoint,weights_only=True,map_location='cpu')['model'])
    assert all(torch.equal(x,y) for x,y in zip(model.parameters(),copy.parameters(),strict=True))
    return copy.eval(),dict(curve=curve,sha=digest(checkpoint))


def summarize(v):
    means=v.mean(0).clone()
    means[0]=means[0].log()/GAMMA
    means[2:]=means[2:].sqrt()
    return [round(t,9) for t in means.tolist()]


def study(root,out):
    out.mkdir(parents=True,exist_ok=False)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.set_default_dtype(torch.float64)
    torch.use_deterministic_algorithms(True)
    x,y,source=cases(root,'fit')
    torch.manual_seed(34311)
    test=torch.randn(32,1,requires_grad=True)
    assert torch.autograd.gradcheck(Budget.apply,(test,),eps=1e-5,atol=1e-7)
    models,metadata={},{}
    for s in SEEDS:
        for adaptive in (False,True):
            key=str(s)+('-live' if adaptive else '-fixed')
            models[key],metadata[key]=train_case(x,y,s,adaptive,out)
    result=dict(parameters=sum(t.numel() for t in models[key].parameters()),
                torch=str(torch.__version__),updates=len(models)*STEPS,training=metadata,
                fields=['entropic_loss','correct_probability','audio_rmse','image_rmse',
                        'video_rmse','image_frame_difference_rmse'])
    for split in ('external','replica'):
        x,y,people=cases(root,split)
        assert not set(people)&set(source)
        source+=people
        record={}
        with torch.no_grad():
            for name,m in models.items():
                a,b,w=paired(m,x,y)
                record[name]=dict(uniform=summarize(.5*(a+b)))
                if name.endswith('live'):
                    record[name].update(adaptive=summarize(a+w[:,None]*(b-a)),
                        permuted=summarize(a+w.view(-1,32).roll(16,1).reshape(-1,1)*(b-a)))
        result[split]=record
    (out/'results.json').write_text(json.dumps(result,sort_keys=True))
    print(json.dumps(result,separators=(',',':')),flush=True)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    study(*map(Path,sys.argv[1:]))
