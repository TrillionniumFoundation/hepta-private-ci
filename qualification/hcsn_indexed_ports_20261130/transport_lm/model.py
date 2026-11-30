"""Short-window next-byte comparison with explicit absorbed and refractory mass."""
import base64
import hashlib
import io
import json
import math
from pathlib import Path
import sys
import time
import zlib

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F


WIDTH=32
LENGTH=16
BATCH=32
STOPS=(64,192,384)
SEEDS=(1801,1807,1811)


class Transport(nn.Module):
    def __init__(self,table,features,kind,width=WIDTH):
        super().__init__()
        self.kind=kind
        self.register_buffer('table',torch.tensor(table,dtype=torch.float32))
        self.register_buffer('features',torch.tensor(features[kind=='moments'],dtype=torch.float32))
        self.drive=nn.Linear(width,width)
        self.norm=nn.LayerNorm(width)
        self.gains=nn.Parameter(torch.tensor([.7,-.45,1.3]).expand(width,3).clone())
        self.bias=nn.Parameter(torch.zeros(width))

    def forward(self,inputs):
        # z is the normalized increment of log B. Its cumulated increments and B_0 give the wall levels.
        z=2*torch.tanh(self.drive(self.norm(inputs)))
        location=(z+2)*((self.table.shape[0]-1)/4)
        left=location.floor().long().clamp(0,self.table.shape[0]-2)
        weight=(location-left).unsqueeze(-1).unsqueeze(-1)
        kern=self.table[left]+weight*(self.table[left+1]-self.table[left])
        if self.kind=='static':
            states=kern[:,:,:,2,:]
        else:
            batch,length,width=z.shape
            state=inputs.new_zeros(batch,width,6)
            state[:,:,2]=1
            sequence=[]
            for transition in kern.unbind(1):
                state=(state.unsqueeze(-1)*transition).sum(-2)
                sequence.append(state)
            states=torch.stack(sequence,1)
        quotes=states@self.features
        return (quotes*self.gains).sum(-1)+self.bias


class PriceLM(nn.Module):
    def __init__(self,bank,kind):
        super().__init__()
        self.embedding=nn.Embedding(256,WIDTH)
        self.layers=nn.ModuleList(Transport(bank['table'],bank['features'],kind) for _ in range(2))
        self.norm=nn.LayerNorm(WIDTH)
        self.readout=nn.Linear(WIDTH,256)

    def forward(self,ids):
        x=self.embedding(ids)
        for layer in self.layers:
            x=layer(x)
        return self.readout(self.norm(x))


class AttentionLM(nn.Module):
    def __init__(self):
        super().__init__()
        self.emb=nn.Embedding(256,WIDTH)
        self.pos=nn.Parameter(torch.randn(LENGTH,WIDTH)*.02)
        self.layers=nn.ModuleList(nn.TransformerEncoderLayer(
            WIDTH,4,64,dropout=0.,batch_first=True,activation='gelu',norm_first=True) for _ in range(2))
        self.register_buffer('causal',torch.ones(LENGTH,LENGTH,dtype=torch.bool).triu(1))
        self.norm=nn.LayerNorm(WIDTH)
        self.out=nn.Linear(WIDTH,256)

    def forward(self,ids):
        length=ids.shape[1]
        x=self.emb(ids)+self.pos[:length]
        for layer in self.layers:
            x=layer(x,src_mask=self.causal[:length,:length],is_causal=True)
        return self.out(self.norm(x))


def score(model,rows):
    model.eval()
    losses=[]
    with torch.no_grad():
        for chunk in rows.split(32):
            raw=model(chunk[:,:-1])
            value=F.cross_entropy(raw.transpose(1,2),chunk[:,1:],reduction='none').mean(1)/math.log(2)
            losses.extend(value.cpu().tolist())
    return {'bpb':float(np.mean(losses)),'per_window':losses}


def sync(device):
    if device.type=='cuda':torch.cuda.synchronize()


def payload_hash(content):
    return hashlib.sha256(content).hexdigest()


def encode_state(model):
    buf=io.BytesIO()
    torch.save({k:v.detach().cpu() for k,v in model.state_dict().items()},buf)
    return buf.getvalue()


def build(kind,bank):
    return AttentionLM() if kind=='attention' else PriceLM(bank,kind)


def run(bank,panels,device,smoke=False):
    report={'device':str(device),'torch':str(torch.__version__),'gpu':torch.cuda.get_device_name(0) if device.type=='cuda' else None,
            'scope':'short context recurrent mass pilot','table_error':bank['absolute_midpoint_interpolation_error'],'arms':{}}
    tensors={k:torch.as_tensor(v.astype(np.int64),device=device) for k,v in panels.items()}
    torch.set_num_threads(1)
    seeds=SEEDS[:1] if smoke else SEEDS
    stops=(1,3) if smoke else STOPS
    for seed in seeds:
        ids=np.random.default_rng(seed).integers(0,len(tensors['train']),size=(stops[-1],BATCH))
        idx=torch.tensor(ids,device=device)
        for kind in ['prices','moments','static','attention']:
            start=time.perf_counter()
            torch.manual_seed(seed)
            model=build(kind,bank).to(device)
            optim=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.01)
            sync(device)
            init=time.perf_counter()-start
            fit=0.;checks=[]
            for step in range(1,stops[-1]+1):
                start=time.perf_counter()
                model.train();optim.zero_grad(set_to_none=True)
                selected=tensors['train'][idx[step-1]]
                logits=model(selected[:,:-1])
                loss=F.cross_entropy(logits.transpose(1,2),selected[:,1:])
                loss.backward()
                nn.utils.clip_grad_norm_(model.parameters(),1.)
                optim.step()
                sync(device);fit+=time.perf_counter()-start
                if step in stops:
                    start=time.perf_counter()
                    val=score(model,tensors['validation'])
                    checks.append(dict(step=step,fit_seconds=fit,validation_bpb=val['bpb'],
                                       validation_seconds=time.perf_counter()-start))
            start=time.perf_counter()
            deployed=encode_state(model)
            clone=build(kind,bank).to(device)
            clone.load_state_dict(torch.load(io.BytesIO(deployed),map_location=device,weights_only=True))
            sync(device);reload_sec=time.perf_counter()-start
            start=time.perf_counter()
            clone.eval();model.eval()
            with torch.no_grad():
                probe=tensors['test'][:8,:-1]
                diff=(clone(probe)-model(probe)).abs().max().item()
                assert diff<1.e-5
            test=score(clone,tensors['test'])
            result=dict(seed=seed,train_index_sha256=payload_hash(ids.astype('<i8').tobytes()),steps=stops[-1],
                        exposures=stops[-1]*BATCH*LENGTH,init_seconds=init,fit_seconds=fit,checks=checks,
                        reload_seconds=reload_sec,max_reload_difference=diff,test_seconds=time.perf_counter()-start,
                        weights_sha256=payload_hash(deployed),test=test,parameters=sum(p.numel() for p in model.parameters()))
            if not smoke:
                Path('weights').mkdir(exist_ok=True)
                (Path('weights')/f'{kind}-{seed}.pt').write_bytes(deployed)
            report['arms'][f'{kind}-{seed}']=result
            print(kind,seed,result['parameters'],test['bpb'],fit,flush=True)
            write_results(report)
    return report


def write_results(report):
    tmp=Path('result.json.tmp')
    tmp.write_text(json.dumps(report,allow_nan=False,separators=(',',':'))+'\n')
    tmp.replace('result.json')


def local_operator_checks(bank):
    torch.manual_seed(1801)
    layer=Transport(bank['table'],bank['features'],'prices',width=4).double()
    x=torch.randn(2,4,4,dtype=torch.float64)
    direction=torch.randn_like(x); x.requires_grad_()
    def objective(values):
        return layer(values)[:,-1].sum()
    analytical=(torch.autograd.grad(objective(x),x)[0]*direction).sum().item()
    eps=1.e-6
    finite=((objective(x+eps*direction)-objective(x-eps*direction))/(2*eps)).item()
    sec=Transport(bank['table'],bank['features'],'static',width=4).double()
    sec.load_state_dict(layer.state_dict())
    assert (layer(x)[:,0]-sec(x)[:,0]).abs().max()<1.e-13
    assert abs(analytical-finite)<1.e-6
    for kind in ['prices','moments','static','attention']:
        test=build(kind,bank).eval()
        a=torch.randint(256,(3,LENGTH));b=a.clone();b[:,8:]=(b[:,8:]+1)%256
        with torch.no_grad():assert (test(a)[:,:8]-test(b)[:,:8]).abs().max()<1.e-5
    return dict(adjoint=analytical,finite_difference=finite,absolute_error=abs(analytical-finite))


if __name__=='__main__':
    if len(sys.argv)>=3:
        table=json.loads(Path(sys.argv[1]).read_text())
        panels=dict(np.load(sys.argv[2]))
        smoke='--smoke' in sys.argv
    else:
        table=json.loads(zlib.decompress(base64.b64decode(EMBEDDED_KERNEL)))
        panels=dict(np.load(io.BytesIO(zlib.decompress(base64.b64decode(EMBEDDED_PANELS)))))
        smoke=False
    operator=local_operator_checks(table)
    device=torch.device('cpu' if smoke else 'cuda')
    if not smoke:assert torch.cuda.is_available()
    output=run(table,panels,device,smoke)
    output['operator_checks']=operator
    if not smoke:
        import zipfile
        with zipfile.ZipFile('weights.zip','w',compression=zipfile.ZIP_DEFLATED) as archive:
            for p in sorted(Path('weights').glob('*.pt')):archive.write(p,p.name)
        output['weight_bundle_sha256']=payload_hash(Path('weights.zip').read_bytes())
    write_results(output)
