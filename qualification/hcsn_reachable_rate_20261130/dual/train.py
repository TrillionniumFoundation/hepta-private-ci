"""Fit each modality using its own official training set, then emit held ten-way scores."""
import argparse
from contextlib import contextmanager
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import time
import zipfile

for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[k]='1'

import numpy as np
from scipy.linalg import solve_triangular
from scipy.spatial.distance import cdist, pdist
import torch
from torch import nn

HERE=Path(__file__).resolve().parent
PROTOCOL='3bb9b763cb98d921c6dd23ace199151bc0279fd4ca02e153c4cde16a3e600cc6'
SEEDS=(71,137,263)
STAGE_HASHES={'literal_fv.py':'5de0110fcc6f29e7ca2b1d47ad8965ceb2a46e491b8ba1f4ef95c1c4f831f4d2',
  'put_pricing.py':'f95f801fb0f80933bd3058ced4f40f1aafe9c8f9e5a0b0daabd843d53960c7ac',
  'study.py':'e3e09d612562cabdfa08a893d34d3479b1c1e736864a9401dc139ebeb3b8519a',
  'torch_fv.py':'5acfeb8f89a79f9ce5e6cf75d3144c0c6e9d77db02ff3a51726d50fdc2ee9497',
  'hepta_spiking/network.py':'da2a5ae3e2160c901820017323c65da868b54fa5a540ae15637442a6a8099d2b',
  'hepta_spiking/pricing.py':'fd5b687c3fc28cdd1451260d1f31cacf2b77e474e672466d47d2c06f300a1c35'}


@contextmanager
def timer(times,key):
    start=time.perf_counter()
    try:yield
    finally:times[key]=time.perf_counter()-start


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_data(args,study):
    if args.modality=='speech':
        assert digest(args.speech_dir/'spoken_arabic_digit.zip')=='3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d'
        tr,y,te,g,source=study.read_inputs(args.speech_dir)
        return tr.numpy(),y.numpy(),te.numpy(),g.numpy(),source
    assert digest(args.vision_zip)=='0d7b054fea010270e9b3f06411c654c5e59547732ad626381980baffe0a23fb0'
    with zipfile.ZipFile(args.vision_zip) as z:
        tr,te=[np.loadtxt(io.BytesIO(z.read('optdigits.'+part)),delimiter=',') for part in ('tra','tes')]
    assert tr.shape==(3823,65) and te.shape==(1797,65)
    x=tr[:,:64].reshape(-1,8,8)
    held=te[:,:64].reshape(-1,8,8)
    mean=x.mean((0,1));scale=x.std((0,1)).clip(1e-6)
    return ((x-mean)/scale).astype('float32'),tr[:,-1].astype(int),((held-mean)/scale).astype('float32'),te[:,-1].astype(int),dict(archive_sha256=digest(args.vision_zip))


def build_model(width,projection,bias,channel):
    from literal_fv import FinancialChannelFVNetwork
    physical=FinancialChannelFVNetwork(width,6,10,layers=2,risk_channel=channel,atoms=4,dt=.25,dtype=torch.float32)
    physical.head=nn.Identity()
    with torch.no_grad():
        lower,upper=physical.cells
        lower.input_projection.weight.copy_(torch.tensor(projection.T))
        lower.input_projection.bias.copy_(torch.tensor(bias))
        upper.input_projection.weight.copy_(torch.eye(6)/upper.log_wall_gain)
        upper.input_projection.bias.zero_()
        for cell in physical.cells:
            cell.recurrent.weight.copy_(.10*torch.eye(6));cell.flow_feedback.fill_(.25)
            cell.force_logits.fill_(-1.5)
    return physical.eval().requires_grad_(False)


def native_features(model,x):
    with torch.inference_mode():
        rows=[]
        for batch in torch.from_numpy(x).split(128):
            values,_=model(batch.transpose(0,1).contiguous())
            rows.append(values.transpose(0,1).contiguous().numpy())
    return np.concatenate(rows)


def tanh_features(x,projection,bias):
    lower=np.zeros((len(x),6));upper=lower.copy();out=[]
    for frame in x.transpose(1,0,2):
        lower=np.tanh(frame@projection+bias+.1*lower)
        upper=np.tanh(lower+.1*upper)
        out.append(np.concatenate((upper,2*upper**2-1,4*upper**3-3*upper,8*upper**4-8*upper**2+1),axis=1))
    return np.stack(out,axis=1)


class Attention(nn.Module):
    def __init__(self,features):
        super().__init__()
        width=48
        self.proj=nn.Linear(features,width)
        self.cls=nn.Parameter(torch.zeros(1,1,width))
        self.pos=nn.Parameter(torch.empty(1,9,width))
        nn.init.normal_(self.pos,std=.10)
        self.blocks=nn.ModuleList([nn.TransformerEncoderLayer(width,4,128,dropout=0.,
              activation='gelu',batch_first=True,norm_first=True) for _ in range(2)])
        self.final=nn.Sequential(nn.LayerNorm(width),nn.Linear(width,10))

    def forward(self,x):
        h=torch.cat([self.cls.expand(len(x),-1,-1),self.proj(x)],dim=1)+self.pos
        for block in self.blocks:h=block(h)
        return self.final(h[:,0])


def attention(x,y,held,seed,times):
    torch.manual_seed(seed)
    with timer(times,'optimizer'):
        model=Attention(x.shape[2]).train()
        optimizer=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.01)
        epochs=32
        scheduler=torch.optim.lr_scheduler.CosineAnnealingLR(optimizer,epochs*np.ceil(len(x)/128))
        tx=torch.from_numpy(x);ty=torch.from_numpy(y)
        loss_curve=[]
        for _ in range(epochs):
            error=0.
            for idx in torch.randperm(len(tx)).split(128):
                optimizer.zero_grad(set_to_none=True)
                loss=nn.functional.cross_entropy(model(tx[idx]),ty[idx])
                loss.backward();optimizer.step();scheduler.step()
                error+=len(idx)*float(loss.detach())
            loss_curve.append(error/len(x))
    with timer(times,'held_encode'):
        model.eval()
        with torch.inference_mode():
            scores=torch.cat([model(batch).softmax(-1) for batch in torch.from_numpy(held).split(128)]).numpy()
    return scores,dict(parameters=sum(p.numel() for p in model.parameters()),epochs=epochs,train_cross_entropy=loss_curve)


def nystrom(x,xt,y,seed,time_map):
    import linear_native as linear
    rng=np.random.default_rng(seed)
    with timer(time_map,'train_feature'):
        flat=x.reshape(len(x),-1).astype('float64')
        mean,scale=flat.mean(0),flat.std(0).clip(1e-6)
        z=(flat-mean)/scale
        centers=z[rng.choice(len(z),512,replace=False)]
        bandwidth=float(np.median(pdist(centers,'sqeuclidean')))
        C=np.exp(-cdist(centers,centers,'sqeuclidean')/bandwidth)
        chol=np.linalg.cholesky(C+np.eye(len(C))*1e-8)
        def encode(coord):
            kernel=np.exp(-cdist(coord,centers,'sqeuclidean')/bandwidth)
            return solve_triangular(chol,kernel.T,lower=True,check_finite=False).T
        feature=encode(z)
    with timer(time_map,'fit_head'):head=linear.ridge(feature,y)
    with timer(time_map,'held_encode'):
        zt=(xt.reshape(len(xt),-1)-mean)/scale
        scores=linear.offline(encode(zt),head)
    return scores,dict(centers=512,median_squared_distance=bandwidth)


def main(args):
    assert digest(HERE/'PROTOCOL.md')==PROTOCOL
    for p,h in STAGE_HASHES.items():assert digest(args.runner/'stage'/p)==h
    sys.path[:0]=[str(args.runner),str(args.runner/'stage')]
    import study
    import linear_native as linear
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
    args.out.mkdir(parents=True,exist_ok=True)
    total=time.perf_counter();times={};info={}
    with timer(times,'ingestion'):
        x,y,xt,yt,source=load_data(args,study)
    np.save(args.out/f'{args.modality}_labels.npy',yt,allow_pickle=False)
    def save(name,values):
        assert values.shape==(len(xt),10) and np.isfinite(values).all()
        np.save(args.out/f'{args.modality}_{name}.npy',values,allow_pickle=False)
    if args.group=='direct':
        with timer(times,'raw_teacher_fit'):teacher=linear.ridge(x,y)
        with timer(times,'raw_held'):save('raw',linear.offline(xt,teacher))
        with timer(times,'projection_fit'):
            slopes,_=linear.raw_affine(teacher)
            width=x.shape[-1]
            A=slopes.reshape(8,width,10).transpose(1,0,2).reshape(width,80)
            basis=linear.sign_fixed(np.linalg.svd(A,full_matrices=False)[0][:,:6])
            c=x.reshape(-1,width)@basis
            scale=c.std(0).clip(1e-6)
            projection=.60*basis/scale
            bias=-.60*c.mean(0)/scale
        for name in ('projected','tanh','off','american_put'):
            times[name]={};out=times[name]
            with timer(out,'build'):
                if name in ('american_put','off'):
                    model=build_model(width,projection,bias,name)
                    fn=lambda a:native_features(model,a)
                elif name=='tanh':fn=lambda a:tanh_features(a,projection,bias)
                else:fn=lambda a:a@projection+bias
            with timer(out,'train_feature'):feat=fn(x)
            with timer(out,'fit_head'):head=linear.ridge(feat,y)
            with timer(out,'held_encode'):score=linear.offline(fn(xt),head)
            save(name,score);info[name]={'readout_features':int(np.prod(feat.shape[1:]))}
            print(args.modality,name,flush=True)
    else:
        for seed in SEEDS:
            name=args.group+str(seed)
            times[name]={}
            if args.group=='attention':score,info[name]=attention(x,y,xt,seed,times[name])
            else:score,info[name]=nystrom(x,xt,y,seed,times[name])
            save(name,score)
            print(args.modality,name,flush=True)
    report=dict(protocol_sha256=PROTOCOL,modality=args.modality,group=args.group,train=len(y),held=len(yt),
                source=source,times=times,model_info=info,wall_seconds=time.perf_counter()-total,
                torch=torch.__version__,numpy=np.__version__,linear_native_sha256=digest(args.runner/'linear_native.py'))
    (args.out/f'{args.modality}_{args.group}.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--modality',choices=('vision','speech'),required=True)
    p.add_argument('--group',choices=('direct','rbf','attention'),required=True)
    p.add_argument('--runner',type=Path,required=True)
    p.add_argument('--speech-dir',type=Path,required=True)
    p.add_argument('--vision-zip',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    main(p.parse_args())
