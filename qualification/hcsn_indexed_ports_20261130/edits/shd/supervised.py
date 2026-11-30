"""Matched 7,640-parameter SHD training with true hard-forward LIF and continuous transport."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import time
import zipfile
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

ARMS=('prices','moments','hard_lif','residual_lif')
SEEDS=(8117,8123)


class Hard(torch.autograd.Function):
    @staticmethod
    def forward(ctx,x):
        ctx.save_for_backward(x)
        return (x>=0).to(x.dtype)
    @staticmethod
    def backward(ctx,up):
        x,=ctx.saved_tensors
        return up/(1+x.abs()).square()


class Model(nn.Module):
    def __init__(self,arm,bank,capsule):
        super().__init__()
        self.arm=arm
        self.mixer=nn.Linear(20,20)
        self.classifier=nn.Linear(360,20)
        with torch.no_grad():
            self.mixer.weight.copy_(torch.eye(20));self.mixer.bias.zero_()
        def constant(name,x):
            self.register_buffer(name,torch.as_tensor(x,dtype=torch.float32))
        constant('bank',bank['table']);constant('delta',np.diff(bank['table'],axis=0))
        constant('features',bank['features'][int(arm=='moments')]);constant('theta',[.75,1,1.25])
        constant('mean',capsule[arm+'_mu']);prev=capsule[arm+'_sd'];curr=np.maximum(prev,.05)
        constant('scale',curr)
        with torch.no_grad():
            self.classifier.weight.copy_(torch.tensor((capsule[arm+'_w']*(curr/prev)[:,None]).T,dtype=torch.float32))
            self.classifier.bias.copy_(torch.tensor(capsule[arm+'_b'],dtype=torch.float32))

    def forward(self,logstd):
        z=2*torch.tanh(self.mixer(logstd))
        n=len(z)
        if self.arm in ('prices','moments'):
            location=(z+2)*16
            ix=location.long().clamp(0,63)
            K=self.bank[ix]+(location-ix).unsqueeze(-1).unsqueeze(-1)*self.delta[ix]
            state=z.new_zeros(n,20,6);state[...,2]=1
            records=[]
            for k in K.unbind(1):
                state=(state.unsqueeze(-1)*k).sum(-2)
                records.append(state@self.features)
        else:
            v=z.new_zeros(n,20,3);records=[]
            for cur in torch.sigmoid(z).unbind(1):
                candidate=.8*v+cur.unsqueeze(-1)
                s=Hard.apply(candidate/self.theta-1)
                v=candidate-s*self.theta
                records.append(s if self.arm=='hard_lif' else s+.25*torch.tanh(v/self.theta))
        feat=torch.stack(records,1).reshape(n,6,8,20,3).mean(2).reshape(n,360)
        return 5*self.classifier((feat-self.mean)/self.scale)


def synchronize(device):
    if device.type=='cuda':torch.cuda.synchronize(device)


def sha(v):return hashlib.sha256(v).hexdigest()


def predict(model,x):
    model.eval()
    with torch.no_grad():
        return torch.cat([model(a).argmax(1).cpu() for a in x.split(48)]).numpy()


def scores(p,truth,speakers):
    unseen=np.isin(speakers,[4,5])
    return {k:float(np.mean(p[ix]==truth[ix])) for k,ix in [('speaker4',speakers==4),('speaker5',speakers==5),
           ('unseen',unseen),('familiar',~unseen),('whole',np.ones(len(p),bool))]}


def prepare_bundle(root):
    data=np.load(root/'panels.npz');w=np.load(root/'official_weights.npz');pred=np.load(root/'pred_official.npz')
    d={k:data[k] for k in ('train_counts','train_label','test_counts','test_label','test_speaker')}
    for arm in ARMS:
        prefix='time_'+arm+'_ridge'
        for k in ('mu','sd','w','b'):
            d[arm+'_'+k]=w[prefix+'_'+k]
        d[arm+'_reference']=pred[prefix]
    np.savez_compressed(root/'supervision_input.npz',**d)


def fit_all(data,bank,device,root,selected):
    root.mkdir(parents=True,exist_ok=True)
    torch.set_num_threads(1)
    train=np.log1p(data['train_counts'].astype(float));test=np.log1p(data['test_counts'].astype(float))
    mu=train.mean((0,1));sd=np.maximum(train.std((0,1)),.05)
    xt=torch.as_tensor((train-mu)/sd,dtype=torch.float32,device=device)
    xe=torch.as_tensor((test-mu)/sd,dtype=torch.float32,device=device)
    yt=torch.as_tensor(data['train_label'].astype(np.int64),device=device)
    ye,sp=data['test_label'],data['test_speaker']
    base={'schema':'shd-supervised-1','device':str(device),'torch':str(torch.__version__),
          'gpu':torch.cuda.get_device_name(device) if device.type=='cuda' else None,'arms':{}}
    probe=torch.arange(128,device=device,dtype=torch.float32).reshape(8,16)
    base['device_probe']={'tensor_device':str(probe.device),'device_matrix_sum':float((probe@probe.T).sum().item())}
    weights={};predictions={}
    for seed in SEEDS:
        stream=np.random.default_rng(seed).integers(0,len(yt),(192,32),dtype=np.int64)
        for arm in selected:
            torch.manual_seed(seed);model=Model(arm,bank,data).to(device)
            assert sum(p.numel() for p in model.parameters())==7640
            initial=predict(model,xe);initial_err=int(np.sum(initial!=data[arm+'_reference']))
            # Tiny float32 discrepancies may affect exact ties; record any changed label.
            opt=torch.optim.Adam(model.parameters(),lr=.0025)
            start=time.perf_counter();grad_norms=[];losses=[]
            model.train();synchronize(device)
            for step,row in enumerate(stream):
                ix=torch.as_tensor(row,device=device)
                opt.zero_grad(set_to_none=True)
                loss=F.cross_entropy(model(xt[ix]),yt[ix]);loss.backward()
                if step in (0,63,127,191):
                    grad_norms.append(float(model.mixer.weight.grad.norm().item()));losses.append(float(loss.item()))
                nn.utils.clip_grad_norm_(model.parameters(),1.)
                opt.step()
            synchronize(device);elapsed=time.perf_counter()-start
            pred=predict(model,xe)
            buf=io.BytesIO();torch.save({k:v.detach().cpu() for k,v in model.state_dict().items()},buf);state=buf.getvalue()
            restored=Model(arm,bank,data).to(device);restored.load_state_dict(torch.load(io.BytesIO(state),map_location=device,weights_only=True))
            check=predict(restored,xe)
            assert np.array_equal(check,pred) and min(grad_norms)>0
            key=f'{arm}-{seed}';weights[key+'.pt']=state;predictions[key]=pred
            base['arms'][key]=dict(initial=scores(initial,ye,sp),final=scores(pred,ye,sp),initial_cpu_ridge_disagreements=initial_err,
                                   train_seconds=elapsed,steps=192,utterance_exposures=6144,mixer_gradient_norm=grad_norms,train_batch_loss=losses,
                                   index_sha256=sha(stream.astype('<i8').tobytes()),weights_sha256=sha(state),reload_disagreements=0,parameters=7640)
            print(key,elapsed,base['arms'][key]['final'],flush=True)
            (root/'result.json').write_text(json.dumps(base,allow_nan=False,indent=2)+'\n')
    np.savez_compressed(root/'predictions.npz',**predictions)
    with zipfile.ZipFile(root/'weights.zip','w',zipfile.ZIP_DEFLATED) as z:
        for k,v in weights.items():z.writestr(k,v)
    base['weights_bundle_sha256']=sha((root/'weights.zip').read_bytes());base['predictions_sha256']=sha((root/'predictions.npz').read_bytes())
    (root/'result.json').write_text(json.dumps(base,allow_nan=False,indent=2)+'\n')


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path);p.add_argument('--table',type=Path);p.add_argument('--device',default='cpu')
    p.add_argument('--out',type=Path);p.add_argument('--prepare',action='store_true')
    p.add_argument('--arms',nargs='+',choices=ARMS,default=ARMS)
    a=p.parse_args([] if 'EMBEDDED_DATA' in globals() else None)
    if a.prepare:
        prepare_bundle(a.root);return
    if a.root:
        bank=json.loads(a.table.read_text());data=dict(np.load(a.root/'supervision_input.npz'))
        dev=torch.device(a.device);out=a.out
    else:
        import zlib
        bank=json.loads(zlib.decompress(base64.b64decode(EMBEDDED_BANK)))
        source=base64.b64decode(EMBEDDED_DATA);assert sha(source)==EMBEDDED_SHA
        data=dict(np.load(io.BytesIO(source)))
        assert torch.cuda.is_available()
        dev=torch.device('cuda');out=Path('.')
    fit_all(data,bank,dev,out,a.arms)


if __name__=='__main__':
    main()
