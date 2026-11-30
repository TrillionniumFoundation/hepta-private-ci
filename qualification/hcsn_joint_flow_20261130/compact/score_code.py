"""Score actual code-compressed tower outputs and audit perturbed address gradients."""
import argparse
import json
import sys
from pathlib import Path
from time import perf_counter
import numpy as np
import torch
from codebook import addresses,load_coded
from deploy import ORIGINAL
from run import digest,HERE


def gate_gradient_test(code):
    # A nonzero address on each side, away from the cutoff and saturation.
    c=code.double()
    rng=torch.Generator().manual_seed(129)
    x=torch.rand(8,generator=rng,dtype=torch.float64).requires_grad_(True)
    ids=torch.tensor([0,1,16,17,32,90,98,127])
    target=c[torch.tensor([0,17,19,18,64,95,97,126])]
    def evaluate(t):
        y=torch.sin(t[:,None]*(np.pi/2))*c[ids]
        return (y*target).sum()
    analytic=torch.autograd.grad(evaluate(x),x)[0]
    eye=torch.eye(8,dtype=x.dtype);h=1e-6
    fd=torch.stack([(evaluate(x.detach()+h*b)-evaluate(x.detach()-h*b))/(2*h) for b in eye])
    return float((analytic-fd).abs().max())


@torch.inference_mode()
def run(root):
    sys.path.insert(0,str(ORIGINAL))
    from fit import scores
    from save_models import load_model
    sys.path.insert(0,str(root/'independent/alphaedit'))
    from study import rank_one
    torch.set_num_threads(1)
    evidence=json.loads((HERE/'replay.json').read_text());prev=json.loads((HERE/'view_results.json').read_text())
    imgs=[];tokens=[];owners=[];ids=[];capids=[]
    for f,lo in [('cohort.npz',2304),('external_512.npz',0)]:
        p=root/'working'/f
        assert digest(p)==evidence['hashes'][f]
        with np.load(p) as d:
            mask=d['owners']>=lo
            owners.extend((d['owners'][mask]-lo+len(ids)).tolist())
            imgs.append(torch.from_numpy(d['images'][lo:].copy()))
            tokens.append(torch.from_numpy(d['captions'][mask].astype(np.int64)))
            ids.extend(d['image_ids'][lo:].tolist());capids.extend(d['caption_ids'][mask].tolist())
    owners=np.array(owners);imgs=torch.cat(imgs);tokens=torch.cat(tokens)
    info={};codes={}
    for width in (128,16,8):
        code=addresses(width);gram=code.double()@code.double().T
        gram.fill_diagonal_(-2)
        with torch.inference_mode(False),torch.enable_grad():
            err=gate_gradient_test(addresses(width))
        codes[width]=dict(positive_coherence=float(gram.max()),rank=int(torch.linalg.matrix_rank(code.double())),
            unit_error=float((code.norm(dim=1)-1).abs().max()),gate_grad_error=err,
            unique_gram_offdiag=sorted(set(float(round(z.item(),6)) for z in gram.unique() if z>=-1.001)))
    def bank(net):
        a=torch.cat([net.img(x) for x in imgs.split(64)])
        b=torch.cat([net.txt(x) for x in tokens.split(64)])
        return a,b,a@b.T
    for seed in (17,41,73):
        query=np.array([ids.index(i) for i in prev['rows'][str(seed)]['ordered_image_ids']])
        targets=np.array([capids.index(i) for i in prev['rows'][str(seed)]['target_caption_ids']])
        old_i=np.setdiff1d(np.arange(len(ids)),query);old_t=np.flatnonzero(~np.isin(owners,query))
        _,_,base=bank(load_model(ORIGINAL/'checkpoints.pt','price',seed))
        rows={};ref=None
        for width in (128,16,8):
            model=load_coded(seed,width)
            y,t,sim=bank(model)
            if ref is None:ref=sim
            with np.errstate(invalid='raise'):
                sc=scores(y.numpy(),t.numpy(),owners)
            vals=sim[query,targets];rivals=sim[query].clone();rivals[torch.arange(len(query)),targets]=-torch.inf
            gap=vals-rivals.max(1).values
            sem=[]
            for idx,target in zip(query,targets):
                ok=np.arange(len(t))!=target
                sem.append(rank_one(sim[idx,ok].numpy(),owners[ok]==idx)[0][1])
            for _ in range(3): y@t.T
            times=[]
            for _ in range(11):
                start=perf_counter();y@t.T;times.append(perf_counter()-start)
            rows[width]=dict(output_dim=y.shape[1],strict=int((gap>0).sum()),
                top_within_2e6=int((gap>=-2e-6).sum()),old_image_flips=int((base[old_i].argmax(1)!=sim[old_i].argmax(1)).sum()),
                old_caption_flips=int((base[:,old_t].argmax(0)!=sim[:,old_t].argmax(0)).sum()),
                semantic_i2t_r5=float(np.mean(sem)),true_bidirectional_r5=float(sc['mean'][1]),
                packed_float32_embedding_bytes=(y.numel()+t.numel())*4,score_seconds_median=float(np.median(times)),
                max_score_change_vs_one_hot=float((ref-sim).abs().max()))
        info[seed]=rows
    data=dict(codes=codes,seeds=info,counts=[len(imgs),len(tokens)],protocol_sha=digest(HERE/'CODE_PROTOCOL.md'),
        evaluator_sha=digest(Path(__file__)),model_sha=digest(HERE/'codebook.py'))
    (HERE/'code_results.json').write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
    print(json.dumps(info))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('coco_root',type=Path)
    run(p.parse_args().coco_root.resolve())
