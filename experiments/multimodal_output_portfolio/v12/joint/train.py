"""Pure synthetic Hepta and sigmoid training. Produces one small result.json."""
import base64
import hashlib
import itertools
import json
import math
from pathlib import Path
import time

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F


# Copied kernel and observation law from run_neural_portfolio.py at 7926896.
def passage(d, mu, sig, dt):
    scale = sig * math.sqrt(dt)
    safe = torch.where(d > 0, d, torch.ones_like(d))
    z, rz = (mu*dt-safe)/scale, (-mu*dt-safe)/scale
    mills = -math.log(2.)-.5*z.square()+torch.special.erfcx((-rz/math.sqrt(2.)).clamp_min(0)).log()
    direct = 2*mu*safe/sig.square()+torch.special.log_ndtr(rz)
    image_log = torch.where(rz <= 0, mills, direct)
    logcdf = torch.logaddexp(torch.special.log_ndtr(z), image_log).clamp_max(0)
    hit = torch.where(d > 0, logcdf.exp(), torch.ones_like(d))
    survive = torch.where(d > 0, -torch.expm1(logcdf), torch.zeros_like(d))
    image = torch.where(d > 0, image_log.exp(), torch.zeros_like(d))
    return hit, survive, image

class Core(nn.Module):
    def __init__(self, w, mode):
        super().__init__(); self.mode = mode
        self.drift = nn.Linear(w,w,bias=False); self.gates = nn.Linear(2*w,2*w)
        self.cin = nn.Linear(w,w); self.cs = nn.Linear(w,w,bias=False)
        self.out = nn.Linear(w,w,bias=False); self.norm = nn.LayerNorm(w)
        for name, value in [('diffusion',.7),('recovery',.7),('regeneration',.7),('adaptation',.2),('decay',.3),('rate',.2),('boundary',1.)]:
            setattr(self, name, nn.Parameter(torch.full((w,),math.log(math.expm1(value)))))
        self.bias = nn.Parameter(torch.full((w,),.35))
    def forward(self, x, state):
        c,v,a,e = state; signal = self.norm(x); dt = .5
        recovery, regeneration = self.gates(torch.cat([signal,c],-1)).sigmoid().chunk(2,-1)
        mu = self.bias+self.drift(signal).tanh()-F.softplus(self.recovery)*recovery*v+F.softplus(self.regeneration)*regeneration*e-a
        sig, barrier = F.softplus(self.diffusion)+1e-4, F.softplus(self.boundary)+1e-4
        if self.mode == 'hepta':
            event,survive,image = passage(barrier-v,mu,sig,dt)
            nv = (v+mu*dt)*survive-2*(barrier-v).clamp_min(0)*image
        else:
            event = ((dt*mu-(barrier-v))/(sig*math.sqrt(dt))).sigmoid(); nv=(1-event)*(v+dt*mu)
        na=a*torch.exp(-F.softplus(self.decay)*dt)+F.softplus(self.adaptation)*event
        candidate=(self.cin(signal)+self.cs(c)).tanh()
        write=1-(1-event)*torch.exp(-F.softplus(self.rate)*dt)
        nc=(1-write)*c+write*candidate
        return x+self.out(nc),(nc,nv,na,event)

def dataset(n, seed, ood, device):
    g=np.random.default_rng(seed); factors=[]
    while len(factors)<n:
        a,b,c=g.integers(0,4,size=3)
        if bool(a==3 and b==3)==ood: factors.append((a,b,c))
    f=np.array(factors); a,b,c=f.T; amp=.4+.15*c; phase=b/4
    tokens=np.stack([a,b,c,(a+b+c)%8],1)
    text=np.eye(8,dtype='float32')[tokens].reshape(n,32)
    t=np.arange(32)/32; audio=amp[:,None]*np.sin(2*np.pi*((a[:,None]+1)*t+phase[:,None]))
    y,x=np.mgrid[-1:1:6j,-1:1:6j]; cx=(a-1.5)/2; cy=(b-1.5)/2
    image=amp[:,None,None]*np.exp(-((x-cx[:,None,None])**2+(y-cy[:,None,None])**2)/.25)
    video=np.stack([amp[:,None,None]*np.exp(-((x-cx[:,None,None]-.15*k*(c[:,None,None]-1.5))**2+(y-cy[:,None,None])**2)/.25) for k in range(3)],1)
    ys=[text,audio,image.reshape(n,-1),video.reshape(n,-1)]
    xs=[q+g.normal(size=q.shape)*g.uniform(.03,.45,size=(n,1)) for q in ys]
    for q in xs: q *= (g.uniform(size=(n,1))>.15)
    return [torch.tensor(q,dtype=torch.float32,device=device) for q in xs], [torch.tensor(q,dtype=torch.float32,device=device) for q in ys]

# Measurement only, from generator_repair/run_generator_repair.py at 7926896.
def dictionary(device):
    """Measurement only; training and generation never use these templates."""
    factors = np.asarray(list(itertools.product(range(4), repeat=3)), dtype="int64")
    a, b, c = factors.T
    amp, phase = .4 + .15 * c, b / 4
    tokens = np.stack([a, b, c, (a + b + c) % 8], 1)
    text = np.eye(8, dtype="float32")[tokens].reshape(64, 32)
    t = np.arange(32) / 32
    audio = amp[:, None] * np.sin(2 * np.pi * ((a[:, None] + 1) * t + phase[:, None]))
    y, x = np.mgrid[-1:1:6j, -1:1:6j]
    cx, cy = (a - 1.5) / 2, (b - 1.5) / 2
    image = amp[:, None, None] * np.exp(-((x - cx[:, None, None]) ** 2
                                        + (y - cy[:, None, None]) ** 2) / .25)
    video = np.stack([
        amp[:, None, None] * np.exp(-((x - cx[:, None, None] - .15 * k
                                      * (c[:, None, None] - 1.5)) ** 2
                                     + (y - cy[:, None, None]) ** 2) / .25)
        for k in range(3)], 1)
    values = [text, audio, image.reshape(64, -1), video.reshape(64, -1)]
    return (torch.tensor(tokens, device=device),
            [torch.tensor(v, dtype=torch.float32, device=device) for v in values],
            torch.tensor(factors, device=device))


def semantic_scores(predictions, tokens, templates):
    logp = predictions[0].reshape(-1, 4, 8).log_softmax(-1)
    text = -torch.stack([logp[:, k, tokens[:, k]] for k in range(4)], 1).mean(1)
    scores = [text]
    for m in range(1, 4):
        scores.append((predictions[m][:, None] - templates[m][None]).square().mean(-1))
    return torch.stack(scores, 1)


# Everything below is new. No reference templates are used to build the heads.
SPLITS = dict(train=(4096, 990101, False), select=(1024, 990202, False),
              test=(1024, 990303, False), ood=(1024, 990404, True),
              new_test=(4096, 14073031, False), new_ood=(4096, 14073032, True))
ETA = 2.0


class Heads(nn.Module):
    """Bilinear layers U[a,c] * V[b,c]. Audio shares the b loading across frequencies."""
    def __init__(self):
        super().__init__()
        self.u = nn.ParameterList()
        self.v = nn.ParameterList()
        for dim, col, scale in [(40, 40, .45), (34, 2, .55), (36, 36, .25), (108, 108, .25)]:
            self.u.append(nn.Parameter(torch.randn(4, 1, 4, dim) * scale))
            self.v.append(nn.Parameter(torch.randn(1, 4, 4, col) * scale))

    def forward(self):
        tables = []
        for m, (u, v) in enumerate(zip(self.u, self.v)):
            if m <= 1:
                x = torch.view_as_complex(u.unflatten(-1, (-1, 2)))
                y = torch.view_as_complex(v.unflatten(-1, (-1, 2)))
                z = (x * y).reshape(64, -1)
                if m == 0:
                    z = z.reshape(64, 4, 5)
                z = torch.fft.irfft(z, n=(8 if m == 0 else 32), norm="ortho")
            else:
                z = u * v
            tables.append(z.reshape(64, -1))
        return tables


def make(name):
    x, y = dataset(*SPLITS[name], "cpu")
    labels = y[0].reshape(-1, 4, 8).argmax(-1)[:, :3] @ torch.tensor([16, 4, 1])
    return x, y, labels


def match(x, z):
    return ((x*x).sum(1, keepdim=True) - 2*x@z.T + (z*z).sum(1)).clamp_min(0)/x.shape[1]


def teacher(train):
    _, ys, labels = train
    seen = labels.unique()
    assert seen.numel() == 60
    first = torch.stack([torch.where(labels == j)[0][0] for j in seen])
    return seen, [y[first] for y in ys]


def reconstruction(tables, train_rows):
    ids, ys = train_rows
    return sum(((z[ids] - y).square()).mean() for z, y in zip(tables, ys))


class Joint(nn.Module):
    def __init__(self, mode, w=12):
        super().__init__()
        self.heads = Heads()
        self.embed = nn.Linear(16, w)
        self.core = Core(w, mode)
        self.scale = nn.Linear(w, 4)

    def forward(self, xs, tables, fixed=False):
        # A profile likelihood per candidate. The four precision multipliers
        # can jointly depend on every observed channel through the core.
        evidence, features = [], []
        for x, z in zip(xs, tables):
            present = x.abs().sum(1) > 0
            d = match(x, z)
            best = d.topk(2, largest=False, sorted=True).values
            features.extend([present.float(), best[:, 0].sqrt(), best[:, 1].sqrt(),
                             x.square().mean(-1).sqrt()])
            ll = -(.5*x.shape[1])*torch.log(d+.002)
            evidence.append((ll - ll.max(1, keepdim=True).values)*present[:, None])
        e = torch.stack(evidence, dim=1)
        if fixed:
            return e.sum(1)
        h = self.embed(torch.stack(features, 1)).tanh()
        zero = torch.zeros_like(h)
        h, state = self.core(h, (h, zero, zero, zero))
        h, _ = self.core(h, state)
        weight = .1 + 1.8*self.scale(h).sigmoid()
        return (weight[:, :, None]*e).sum(1)


def payoff(ys, tables):
    # Per-request utility for each of 64 emitted portfolios, independently of
    # the match likelihood. A soft text probability is used only in settlement.
    t = tables[0].reshape(-1, 4, 8).clamp_min(0)+1e-6
    logp = (t/t.sum(-1, keepdim=True)).log().flatten(1)
    losses = [(-ys[0] @ logp.T)/(4*math.log(8))]
    losses.extend(match(ys[m], tables[m].clamp(-1 if m == 1 else 0, 1))
                  * (1 if m == 1 else 4) for m in range(1, 4))
    q = torch.exp(-torch.stack(losses, -1))
    return .55*q.mean(-1) + .45*q.prod(-1)


def checksum(values):
    h = hashlib.sha256()
    for value in values:
        h.update(value.detach().contiguous().numpy().tobytes())
    return h.hexdigest()


def fit(seed, mode, train):
    torch.manual_seed(seed)
    net = Joint(mode)
    rows = teacher(train)
    optimizer = torch.optim.Adam(net.heads.parameters(), lr=.04)
    for _ in range(400):
        loss = reconstruction(net.heads(), rows)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()
    warm = {k: v.clone() for k, v in net.state_dict().items()}
    xs, ys, labels = train
    opt = torch.optim.Adam([{"params": net.heads.parameters(), "lr": .0002},
                            {"params": list(net.core.parameters()) +
                             list(net.embed.parameters()) + list(net.scale.parameters()), "lr": .003}])
    changes = []
    for epoch in range(10):
        for ix in torch.randperm(len(labels)).split(256):
            tables = net.heads()
            logits = net([x[ix] for x in xs], tables)
            utility = payoff([y[ix] for y in ys], tables)
            risk = ((-ETA*utility).exp()*logits.softmax(-1)).sum(1).mean().log()/ETA
            loss = risk + .05*F.cross_entropy(logits, labels[ix]) + 10*reconstruction(tables, rows)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(), 1., error_if_nonfinite=True)
            opt.step()
        changes.append(float(loss.detach()))
    moves = {k: float(sum((v-warm[n]).square().sum() for n, v in net.state_dict().items()
                        if n.startswith(k)).sqrt()) for k in ("heads", "core", "embed", "scale")}
    state = {k: v.clone() for k, v in net.state_dict().items()}
    return net, state, warm, changes, moves


@torch.no_grad()
def evaluate(net, ds, dictionary_values, fixed=False):
    xs, ys, labels = ds
    tokens, templates, _ = dictionary_values
    tables = net.heads()
    scores = net(xs, tables, fixed=fixed)
    selected = scores.argmax(1)
    table = payoff(ys, tables)
    q = table.gather(1, selected[:, None]).ravel()
    # Decode actual media arrays, never just compare the internal code.
    p = tables[0].reshape(64, 4, 8).clamp_min(0)+1e-6
    media = [p.log().flatten(1)] + [z.clamp(-1 if i == 1 else 0, 1)
                                     for i, z in enumerate(tables[1:], 1)]
    decoded = semantic_scores(media, tokens, templates).argmin(-1)
    correct = decoded[selected] == labels[:, None]
    return dict(n=len(labels), correct=correct.sum(0).tolist(),
                joint=int(correct.all(1).sum()), semantic=int((selected == labels).sum()),
                head_roundtrip=(decoded == torch.arange(64)[:, None]).sum(0).tolist(),
                utility=float(q.double().mean()), ce=float(-(-ETA*q.double()).exp().mean().log()/ETA),
                posterior_ce=float(F.cross_entropy(scores, labels)),
                errors=base64.b64encode(np.packbits(~correct.all(1).numpy())).decode())


def main():
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    samples = {k: make(k) for k in SPLITS}
    result = dict(torch=torch.__version__, numpy=np.__version__,
                  inputs={k: checksum(v[0]+v[1]+[v[2]]) for k,v in samples.items()}, runs=[])
    settlers = dictionary("cpu")
    for seed in (11, 23, 37):
        for mode in ("ordinary", "hepta"):
            begin = time.perf_counter()
            net, state, warm, changes, moves = fit(seed, mode, samples["train"])
            row = dict(seed=seed, mode=mode, seconds=time.perf_counter()-begin,
                       parameters=sum(p.numel() for p in net.parameters()),
                       changes=changes, moves=moves, warm=checksum(warm.values()),
                       final=checksum(state.values()))
            for kind, weights in (("trained", state), ("static", warm)):
                if kind == "static" and mode == "hepta":
                    continue
                net.load_state_dict(weights)
                row[kind] = {k: evaluate(net, ds, settlers, fixed=kind == "static")
                             for k, ds in samples.items() if k != "train"}
            result["runs"].append(row)
    return result


if __name__ == "__main__":
    Path("result.json").write_text(json.dumps(main(), separators=(",", ":"), allow_nan=False))
