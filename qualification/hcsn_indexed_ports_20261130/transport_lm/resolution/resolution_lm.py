"""Freeze a 64-step upstream CPU PriceLM and substitute grid accuracy during validation."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import numpy as np
import torch
from torch.nn import functional as F

from resolution_physics import BASE, CONTROLS, VAR, RESET, kernel, nodes, interpolation


def load_file(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def sha(b):
    return hashlib.sha256(b).hexdigest()


def quotes_at(x, bank, pricer, bucket):
    if bucket:
        i = np.searchsorted((BASE[:-1]+BASE[1:])/2, x)
        data = np.asarray(bank['features'])[0][i]
    else:
        data = np.c_[[pricer.equity(float(p))/bank['pricing']['equity'][-1] for p in x],
                     np.exp(-pricer.gamma*(x-BASE[0])), np.zeros(len(x))]
    return np.r_[data, [[0.,0.,1.]]]


def transport(layer, controls, x, table, prices):
    batch, steps, width = controls.shape
    state = np.zeros((batch*width, len(x)+1))
    state[:, np.flatnonzero(x == RESET)[0]] = 1
    quotes = []
    for t in range(steps):
        idx, weight = interpolation(controls[:, t].reshape(-1).astype(float))
        dest = np.empty_like(state)
        for left in np.unique(idx):
            sel = np.flatnonzero(idx == left)
            w = weight[sel, None]
            s = state[sel]
            dest[sel] = (1-w)*(s @ table[left]) + w*(s @ table[left+1])
        state = dest
        quotes.append((state @ prices).reshape(batch, width, 3))
    q = torch.tensor(np.stack(quotes, axis=1),dtype=torch.float32)
    return (q*layer.gains).sum(-1)+layer.bias, q.numpy()


@torch.no_grad()
def inference(net, ids, x, table, prices):
    state = net.embedding(ids)
    traces = []
    for layer in net.layers:
        control = (2*torch.tanh(layer.drive(layer.norm(state)))).numpy()
        state, q = transport(layer, control, x, table, prices)
        traces.append((control, q))
    return net.readout(net.norm(state)), traces


def bpb(logits, targets):
    losses = F.cross_entropy(logits.transpose(1,2),targets,reduction='none')
    return losses.double().mean(1).numpy()/math.log(2)


def compare(item, ref, targets):
    output, tr = item
    base, bl = ref
    diff = (output-base).double()
    bound = (diff.amax(-1)-diff.amin(-1)).mean().item()/math.log(2)
    p, q = bpb(output,targets), bpb(base,targets)
    layers = []
    for (c, r), (co,ro) in zip(tr, bl):
        layers.append(dict(control_mae=float(np.abs(c-co).mean()),
                           control_max=float(np.abs(c-co).max()),
                           quote_mae=np.abs(r-ro).mean(axis=(0,1,2)).tolist(),
                           quote_max=np.abs(r-ro).max(axis=(0,1,2)).tolist()))
    flips=int((output.argmax(-1)!=base.argmax(-1)).sum())
    assert abs(p.mean()-q.mean())<bound+1e-6
    return dict(bpb=float(p.mean()), delta_bpb=float((p-q).mean()),
                window_delta_bpb=(p-q).tolist(), argmax_flips=flips,
                token_count=int(targets.numel()), mean_range_bound_bpb=bound,
                logits_abs_max=float(diff.abs().max()), layers=layers)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--upstream',type=Path,required=True,help='directory containing the pinned model.py, table.json, panels.npz')
    p.add_argument('--pricing',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    root=args.upstream
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    orig=load_file('pinned_cpu_price_lm',root/'model.py')
    pricing=load_file('pinned_reference_pricing',args.pricing)
    bank=json.loads((root/'table.json').read_text())
    panels=root/'panels.npz'
    assert sha(panels.read_bytes())=='1f3558f6c932f33fab84016e6ddfbcc50380f04196445464d77550462024ee3b'
    with np.load(panels) as pack:
        train=torch.tensor(pack['train'].astype('int64'))
        val=torch.tensor(pack['validation'][::8].astype('int64'))
    torch.manual_seed(1801)
    net=orig.build('prices',bank)
    opt=torch.optim.AdamW(net.parameters(),lr=.002,weight_decay=.01)
    idx=np.random.default_rng(1801).integers(0,len(train),size=(64,32))
    for batch in idx:
        net.train()
        opt.zero_grad(set_to_none=True)
        rows=train[batch]
        loss=F.cross_entropy(net(rows[:,:-1]).transpose(1,2),rows[:,1:])
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),1.)
        opt.step()
    net.eval()
    with torch.no_grad():
        gold=net(val[:,:-1])
    pricer=pricing.Prices(pricing.Contract(r=.065,payout=.02,sigma=np.sqrt(VAR)))
    tables={k:np.stack([kernel(x,z) for z in CONTROLS]) for k,x in
            [('coarse',BASE),('dx100',nodes(.1)),('dx050',nodes(.05))]}
    if not np.allclose(tables['coarse'],bank['table'],atol=1e-13,rtol=0):
        raise ValueError('kernel does not reproduce upstream')
    res={}
    for k,x in [('coarse',BASE),('dx100',nodes(.1)),('dx050',nodes(.05)),('dx050_bucket',nodes(.05))]:
        key=k.split('_')[0]
        quotes=quotes_at(x,bank,pricer,k.endswith('bucket'))
        if k=='coarse':
            assert np.max(abs(quotes - np.asarray(bank['features'])[0])) < 1e-11
        res[k]=inference(net,val[:,:-1],x,tables[key],quotes)
    error=(gold-res['coarse'][0]).abs().max().item()
    assert error<5e-5
    base_score=bpb(gold,val[:,1:])
    metrics={k:compare(v,res['coarse'],val[:,1:]) for k,v in res.items()}
    finer=compare(res['dx050'],res['dx100'],val[:,1:])
    pricing_effect=compare(res['dx050'],res['dx050_bucket'],val[:,1:])
    assert all(m['layers'][0]['control_max']==0 for m in metrics.values())
    weight_sha=hashlib.sha256()
    for k,v in sorted(net.named_parameters()):
        weight_sha.update(k.encode()+b'\0')
        weight_sha.update(v.detach().cpu().numpy().astype('<f4').tobytes())
    out=dict(torch_version=str(torch.__version__),numpy_version=np.__version__,price_seed=1801,steps=64,
             train_exposures=64*32*16,validation_windows=len(val),torch_reference_bpb=base_score.mean(),
             reference_vs_coarse_logits_max=error,train_index_sha256=sha(idx.astype('<i8').tobytes()),
             float32_le_named_parameters_sha256=weight_sha.hexdigest(),zone='validation only',
             exploratory_argmax_counts={str(int(k)):int(v) for k,v in zip(*torch.unique(
                 gold.argmax(-1),return_counts=True))},
             exploratory_correct_argmax=int((gold.argmax(-1)==val[:,1:]).sum()),
             metrics=metrics,fine_dx050_vs_dx100=finer,fine_continuous_vs_bucket_quotes=pricing_effect)
    args.output.write_text(json.dumps(out,allow_nan=False,separators=(',',':'))+'\n')
    print({k:(v['bpb'],v['delta_bpb'],v['argmax_flips']) for k,v in metrics.items()},flush=True)


if __name__=='__main__':
    main()
