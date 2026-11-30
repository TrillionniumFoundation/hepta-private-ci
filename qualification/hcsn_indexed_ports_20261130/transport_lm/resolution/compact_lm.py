"""Frozen real-byte validation for the positive 16-scalar causal transport."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import torch
from torch.nn import functional as F

from compact_torch import CompactTransport
from resolution_physics import BASE, CONTROLS, VAR, kernel, nodes
from resolution_lm import compare, inference, load_file, quotes_at


@torch.no_grad()
def run_compact(net,ids,cell):
    value=net.embedding(ids)
    tr=[]
    for layer in net.layers:
        z=2*torch.tanh(layer.drive(layer.norm(value)))
        b,t,w=z.shape
        # Each neuron has its own five cells, three stored moments per cell and refractory.
        flat=z.permute(0,2,1).reshape(-1,t)
        q=torch.cat([cell(block) for block in flat.split(128)],0)
        q=q.reshape(b,w,t,3).permute(0,2,1,3).to(value.dtype)
        value=(q*layer.gains).sum(-1)+layer.bias
        tr.append((z.numpy(),q.numpy()))
    return net.readout(net.norm(value)),tr


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--upstream',type=Path,required=True)
    parser.add_argument('--pricing',type=Path,required=True)
    parser.add_argument('--previous',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    prev=json.loads(args.previous.read_text())
    root=args.upstream
    orig=load_file('model_reference',root/'model.py')
    finance=load_file('price_reference',args.pricing)
    bank=json.loads((root/'table.json').read_text())
    panel=root/'panels.npz'
    assert hashlib.sha256(panel.read_bytes()).hexdigest()=='1f3558f6c932f33fab84016e6ddfbcc50380f04196445464d77550462024ee3b'
    with np.load(panel) as archive:
        train=torch.tensor(archive['train'].astype('int64'))
        val=torch.tensor(archive['validation'][::8].astype('int64'))
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(1801)
    net=orig.build('prices',bank)
    optim=torch.optim.AdamW(net.parameters(),lr=.002,weight_decay=.01)
    draws=np.random.default_rng(1801).integers(0,len(train),size=(64,32))
    for idx in draws:
        net.train()
        optim.zero_grad(set_to_none=True)
        rows=train[idx]
        loss=F.cross_entropy(net(rows[:,:-1]).transpose(1,2),rows[:,1:])
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),1.)
        optim.step()
    checksum=hashlib.sha256()
    for k,valp in sorted(net.named_parameters()):
        checksum.update(k.encode()+b'\0')
        checksum.update(valp.detach().numpy().astype('<f4').tobytes())
    assert checksum.hexdigest()==prev['float32_le_named_parameters_sha256']
    net.eval()
    pricer=finance.Prices(finance.Contract(r=.065,payout=.02,sigma=np.sqrt(VAR)))
    scale=pricer.equity(.8)
    prices=np.array([pricer.equity(.005*i)/scale for i in range(901)])
    compact=CompactTransport(prices,.005,pricer.gamma)
    runs={}
    seconds={}
    for key,x in [('coarse',BASE),('fine',nodes(.05))]:
        tables=np.stack([kernel(x,z) for z in CONTROLS])
        quotes=quotes_at(x,bank,pricer,False)
        tic=time.perf_counter()
        runs[key]=inference(net,val[:,:-1],x,tables,quotes)
        seconds[key]=time.perf_counter()-tic
    tic=time.perf_counter()
    runs['compact']=run_compact(net,val[:,:-1],compact)
    seconds['compact']=time.perf_counter()-tic
    ref=runs['fine']
    report={k:compare(v,ref,val[:,1:]) for k,v in runs.items()}
    for result in report.values():
        result['mean_abs_window_delta_bpb']=float(np.mean(np.abs(result['window_delta_bpb'])))
    for key,prev_key in [('fine','dx050'),('coarse','coarse')]:
        assert abs(report[key]['bpb']-prev['metrics'][prev_key]['bpb'])<1e-9
    out=dict(metrics_against_dx050=report,compact_criterion=abs(report['compact']['delta_bpb'])<.002,
             timings_unoptimized_cpu=seconds,shared_trainable_weight_sha256=checksum.hexdigest(),
             validation_byte_targets=int(val[:,1:].numel()),
             argmax_counts={k:{str(int(a)):int(b) for a,b in zip(*torch.unique(
                 v[0].argmax(-1),return_counts=True))} for k,v in runs.items()})
    args.output.write_text(json.dumps(out,allow_nan=False,separators=(',',':'))+'\n')
    print({k:(m['bpb'],m['delta_bpb'],m['mean_abs_window_delta_bpb'],
             m['layers'][1]['control_mae']) for k,m in report.items()},out['compact_criterion'],seconds)


if __name__=='__main__':
    main()
