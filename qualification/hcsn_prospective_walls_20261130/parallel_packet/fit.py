"""Independent six-bit boundary channels with exact factorized square risk."""
import argparse
import json
import math
from pathlib import Path
import time

import torch

GAIN = 0.2935240822179327
LOW = math.log1p(-GAIN)
SPAN = math.log1p(GAIN) - LOW
RIDGE = 0.001


def fisher(x, y, width):
    n, frames, d = x.shape
    within = x.new_zeros(d, d)
    between = x.new_zeros(d, d)
    for label in y.unique():
        subset = x[y == label]
        local = subset.mean(0)
        diff = local - x.mean(0)
        residual = (subset - local).reshape(-1, d)
        within += residual.T @ residual / (n * frames)
        between += (len(subset) / (n * frames)) * diff.T @ diff
    chol = torch.linalg.cholesky(within + .1 * torch.eye(d, device=x.device))
    whitened = torch.linalg.solve_triangular(chol, between, upper=False)
    whitened = torch.linalg.solve_triangular(chol, whitened.T, upper=False).T
    _, vectors = torch.linalg.eigh((whitened + whitened.T) / 2)
    vectors = torch.linalg.solve_triangular(chol.T, vectors.flip(1), upper=True)
    indices = vectors.abs().argmax(0)
    vectors = vectors * vectors[indices, torch.arange(d, device=x.device)].sign()
    out = []
    for j in range(width):
        direction = vectors[:, j % d]
        proj = x @ direction
        repeat_count = (width-1-j%d)//d + 1
        quantile = (j//d+1)/(repeat_count+1)
        scale = 1.5 / proj.std(correction=0).clamp(min=1e-7)
        out.append(torch.cat([direction * scale, (-torch.quantile(proj.reshape(-1), quantile)*scale).view(1)]))
    return torch.stack(out)


def word_prob(x, w):
    drive = x @ w[:, :-1].T + w[:, -1]
    prev = torch.zeros_like(drive[:,0])
    word = torch.ones_like(prev).unsqueeze(-1)
    for t in range(x.shape[1]):
        prev = torch.log1p(GAIN * torch.tanh(drive[:,t] + .5*prev))
        q = ((prev-LOW)/SPAN).unsqueeze(-1)
        word = torch.cat([word*(1-q),word*q], dim=-1)
    return word


def gram_rhs(p, f, target):
    n, width, _ = p.shape
    mu = p @ f
    mean_features = torch.cat([p.new_ones(n,1),mu.reshape(n,-1)],dim=1)
    gram = mean_features.T @ mean_features / n
    size = f.shape[1]
    cov = (f.T.unsqueeze(0) * p.mean(0).unsqueeze(1)) @ f - mu.permute(1,2,0) @ mu.transpose(0,1) / n
    for j in range(width):
        block = slice(1+j*size,1+(j+1)*size)
        gram[block,block] += cov[j]
    return gram, mean_features.T @ target / n


def readout(p, f, target):
    g, b = gram_rhs(p.detach(),f,target)
    g.diagonal()[1:] += RIDGE
    return torch.linalg.solve((g+g.T)/2,b)


def risk(p,f,h,target):
    width = p.shape[1]
    word_score = f @ h[1:].reshape(width,f.shape[1],-1)
    mean = torch.einsum('njz,jzc->njc',p,word_score)
    var = torch.einsum('njz,jz->nj',p,word_score.square().sum(-1)) - mean.square().sum(-1)
    return (mean.sum(1)+h[0]-target).square().sum(-1).mean() + var.sum(1).mean()


def measure(x, target, w, f, h, seed=1729, draws=1024):
    p = word_prob(x,w)
    width = len(w)
    sample_scores = f @ h[1:].reshape(width,f.shape[1],-1)
    gen = torch.Generator(device='cpu').manual_seed(seed)
    rows = []
    for i in range(0,len(x),32):
        part = p[i:i+32]
        # The same CPU uniforms per record, channel and draw in every arm and width.
        u = torch.rand(len(part),8,draws,device='cpu',dtype=torch.float64,generator=gen)[:,:width].contiguous().to(x.device)
        idx = torch.searchsorted(part.cumsum(-1).contiguous(),u).clamp(max=63)
        scores = (sample_scores[torch.arange(width,device=x.device)[None,:,None],idx]).sum(1)+h[0]
        truth = target[i:i+32].argmax(-1)[:,None].expand(-1,draws)
        correct = (scores.argmax(-1)==truth).to(x.dtype)
        nll = -scores.log_softmax(-1).gather(-1,truth[...,None]).squeeze(-1)
        rows.append(torch.stack([correct.mean(-1),nll.mean(-1),correct.var(-1)/draws,nll.var(-1)/draws],dim=-1))
    rows = torch.cat(rows)
    return dict(accuracy=rows[:,0].mean().item(),nll=rows[:,1].mean().item(),risk=risk(p,f,h,target).item(),
                conditional_mc_se_accuracy=rows[:,2].sum().sqrt().item()/len(rows),conditional_mc_se_nll=rows[:,3].sum().sqrt().item()/len(rows))


def fit(x, y, target, held, held_target, width, f):
    start = time.perf_counter()
    w = fisher(x,y,width).requires_grad_()
    h = readout(word_prob(x,w),f,target)
    if x.is_cuda: torch.cuda.synchronize()
    direct_time = time.perf_counter()-start
    with torch.no_grad():
        direct = measure(held,held_target,w,f,h)
        direct['train_risk'] = risk(word_prob(x,w),f,h,target).item()
    start = time.perf_counter()
    opt = torch.optim.Adam([w],lr=.03)
    for _ in range(40):
        p = word_prob(x,w)
        h = readout(p,f,target)
        loss = risk(p,f,h,target)
        opt.zero_grad(); loss.backward(); opt.step()
    with torch.no_grad():
        p = word_prob(x,w); h=readout(p,f,target)
        if x.is_cuda: torch.cuda.synchronize()
        refine_time = time.perf_counter()-start
        refined = measure(held,held_target,w,f,h)
        refined['train_risk'] = risk(p,f,h,target).item()
    return dict(direct=direct,refined=refined,direct_fit_seconds=direct_time,additional_bp_seconds=refine_time,parameters=w.numel()+h.numel())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fixture',type=Path); parser.add_argument('output',type=Path)
    parser.add_argument('--device',default='cpu'); args=parser.parse_args()
    torch.set_num_threads(1); torch.set_default_dtype(torch.float64)
    tic=time.perf_counter(); data=json.loads(args.fixture.read_text()); results=[]
    for name, corpus in data['corpora'].items():
        k=len(corpus['classes']); parts=[]
        for split in ('train','test'):
            x=torch.tensor(corpus[split]['x'],device=args.device); y=torch.tensor(corpus[split]['y'],device=args.device)
            parts.extend([x,y,torch.nn.functional.one_hot(y,k).to(x.dtype)])
        x,y,target,held,_,held_target=parts
        for width in (1,2,4,8):
            for arm,features in data['features'].items():
                f=torch.tensor(features,device=args.device,dtype=x.dtype)
                row=fit(x,y,target,held,held_target,width,f)
                row.update(corpus=name,width=width,arm=arm); results.append(row)
                args.output.write_text(json.dumps(dict(device=args.device,torch=torch.__version__,seconds=time.perf_counter()-tic,rows=results),indent=2)+'\n')
                print(name,width,arm,round(row['direct']['accuracy'],4),round(row['refined']['accuracy'],4),flush=True)


if __name__=='__main__':
    main()
