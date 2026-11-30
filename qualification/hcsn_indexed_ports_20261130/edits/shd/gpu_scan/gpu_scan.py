"""Exact temporal prefix versus fused GPU recurrence for two layers coupled only by a moving financial wall."""
import argparse
import ctypes
import json
from pathlib import Path
import statistics
from time import perf_counter
import numpy as np
import torch

LIB=None


class Fused(torch.autograd.Function):
    @staticmethod
    def forward(ctx,table):
        K=table.contiguous();bc,T=K.shape[:2]
        out=torch.empty((bc,T,6),device=K.device,dtype=K.dtype)
        ok=LIB.scan_fwd(K.data_ptr(),out.data_ptr(),bc,T,int(K.dtype==torch.float64),torch.cuda.current_stream().cuda_stream)
        if ok:raise RuntimeError(('HIP forward',ok))
        ctx.save_for_backward(K,out);return out
    @staticmethod
    def backward(ctx,g):
        K,out=ctx.saved_tensors;up=g.contiguous();dk=torch.empty_like(K);bc,T=K.shape[:2]
        ok=LIB.scan_bwd(K.data_ptr(),out.data_ptr(),up.data_ptr(),dk.data_ptr(),bc,T,int(K.dtype==torch.float64),torch.cuda.current_stream().cuda_stream)
        if ok:raise RuntimeError(('HIP backward',ok))
        return dk


def tree(K,start):
    T=K.shape[1]
    if T==1:return (start[:,None,None,:]@K).squeeze(-2)
    n=T//2
    pair=K[:,:2*n:2]@K[:,1:2*n:2]
    ends=tree(pair,start)
    before=torch.cat([start[:,None],ends],1)[:,:n]
    odd=(before.unsqueeze(-2)@K[:,:2*n:2]).squeeze(-2)
    out=torch.stack((odd,ends),dim=2).flatten(1,2)
    if T%2:out=torch.cat([out,(ends[:,-1,None,None]@K[:,-1:]).squeeze(-2)],1)
    return out


def scan(K,method):
    b,c,t=K.shape[:3];p=K.reshape(b*c,t,6,6)
    if method=='fused':out=Fused.apply(p)
    else:
        initial=K.new_zeros(b*c,6);initial[:,2]=1
        out=tree(p,initial)
    return out.reshape(b,c,t,6)


def prepare(data,aux,ticks,dtype):
    conv=lambda x:torch.as_tensor(x,device='cuda',dtype=dtype)
    x=conv((np.log1p(data[str(ticks)].astype(float))-data['input_mu'])/data['input_sd'])
    bank=conv(data['kernel']);native=conv(aux['native']);kill=conv(aux['K'])
    return x,bank,bank.diff(dim=0),native,kill,conv(data['mix']),torch.tensor(data['labels'],device='cuda',dtype=torch.long)


def kernels(x,mix,bank,delta):
    z=32*(1+torch.tanh(x@mix[:,:20].T+mix[:,20]));ix=z.long().clamp(0,63);local=bank[ix]+(z-ix)[...,None,None]*delta[ix]
    return local.transpose(1,2).contiguous()


def evaluate(vals,method,params):
    x,bank,der,quotes,wall_k,_,labels=vals
    mix,gains,head,bias=params;KK=kernels(x,mix,bank,der);lo=scan(KK,method)
    b,c,t=lo.shape[:3];start=lo.new_zeros(b,c,1,6);start[...,2]=1
    prev=torch.cat([start,lo[:,:,:-1,:]],2);v=quotes[16,:,1]-quotes[16,:,0]+lo.new_tensor([0,0,0,0,0,1])
    m=prev@v
    m=.5*m+.25*torch.cat([m[:,:1],m[:,:-1]],1)+.25*torch.cat([m[:,1:],m[:,-1:]],1)
    # The positive wall is the only value entering the upper cell.
    nominal=68.69190646644452
    packet=nominal*torch.exp(.025*torch.tanh(gains[None,:,None]*m))
    return upper(packet,quotes,wall_k,method,head,bias,labels)


def upper(packet,quotes,wall,method,head,bias,labels):
    x=torch.log(packet/68.69190646644452);old=torch.cat([torch.zeros_like(x[:,:,:1]),x[:,:,:-1]],2)
    def index(v):
        a=(v+.025)/(.05/32);i=a.long().clamp(0,31);return i,(a-i)[...,None,None]
    i,u=index(old);j,v=index(x)
    p=wall[i,j];r=wall[i+1,j];a=p+v*(wall[i,j+1]-p);b=r+v*(wall[i+1,j+1]-r)
    K=a+u*(b-a);F=quotes[j]+v*(quotes[j+1]-quotes[j]);s=scan(K,method)
    port=(s.unsqueeze(-2)@F).squeeze(-2);n,c,T,_=port.shape
    pooled=port.reshape(n,c,6,T//6,3).mean(3).permute(0,2,1,3).reshape(n,360)
    logits=pooled@head+bias;loss=torch.nn.functional.cross_entropy(logits,labels)
    return loss,(packet,s,port,logits)


def timer(fn,repeats):
    fn();torch.cuda.synchronize();times=[];m=[]
    for _ in range(repeats):
        torch.cuda.synchronize();base=torch.cuda.memory_allocated();torch.cuda.reset_peak_memory_stats();t=perf_counter()
        val=fn();torch.cuda.synchronize();times.append(perf_counter()-t);m.append(torch.cuda.max_memory_allocated()-base);del val
    return {'seconds':times,'median_seconds':statistics.median(times),'max_extra_torch_allocated_bytes':max(m)}


def single(data,aux,ticks,dtype):
    vals=prepare(data,aux,ticks,dtype);device='cuda';rng=np.random.default_rng(552)
    mix=vals[-2].clone().requires_grad_();gain=torch.ones(20,dtype=dtype,device=device,requires_grad=True)
    w=torch.as_tensor(.05*rng.normal(size=(360,20)),dtype=dtype,device=device).requires_grad_();b=torch.zeros(20,dtype=dtype,device=device,requires_grad=True)
    params=(mix,gain,w,b)
    with torch.no_grad():K=kernels(vals[0],mix,vals[1],vals[2]).detach()
    K.requires_grad_();row={};reference=None
    both={}
    for method in ('fused','tree'):
        def forward():
            with torch.no_grad():return evaluate(vals,method,params)[0]
        def backward():
            l,_=evaluate(vals,method,params);return torch.autograd.grad(l,params)
        def kernel_fwd():
            with torch.no_grad():return scan(K,method)
        def kernel_bwd():
            s=scan(K,method);return torch.autograd.grad(s[:,:,:,2].sum(),(K,))
        l,inter=evaluate(vals,method,params);g=torch.autograd.grad(l,params)
        both[method]={'a':[v.detach().cpu().double().numpy() for v in inter],'g':[v.detach().cpu().double().numpy() for v in g],'loss':float(l.detach().cpu())}
        del l,inter,g
        row[method]={'kernel_fwd':timer(kernel_fwd,3),'kernel_fwd_bwd':timer(kernel_bwd,3),'two_layer_fwd':timer(forward,3),'two_layer_fwd_bwd':timer(backward,3)}
    def compare(a,b):
        return {'max_abs':float(np.max(abs(a-b))),'relative_l2':float(np.linalg.norm(a-b)/max(np.linalg.norm(a),1e-20))}
    A=both['fused'];B=both['tree'];row['comparison']={'loss':A['loss'],'loss_diff':abs(A['loss']-B['loss']),
         'outputs':{k:compare(v,z) for k,v,z in zip(('wall','upper_state','upper_native_ports','class_logits'),A['a'],B['a'])},
         'gradients':{k:compare(v,z) for k,v,z in zip(('lower_mixer','upper_gain','head_weight','head_bias'),A['g'],B['g'])}}
    refs={'outputs':A['a'],'gradients':A['g']}
    return row,refs


def main(q):
    global LIB
    LIB=ctypes.CDLL(str(q.shared));v=ctypes.c_void_p;i=ctypes.c_int
    LIB.scan_fwd.argtypes=[v,v,i,i,i,v];LIB.scan_fwd.restype=i;LIB.scan_bwd.argtypes=[v,v,v,v,i,i,i,v];LIB.scan_bwd.restype=i
    torch.set_num_threads(1);torch.backends.cuda.matmul.allow_tf32=False
    info=torch.cuda.get_device_properties(0);probe=torch.arange(128,dtype=torch.float32,device='cuda').reshape(8,16)
    ans={'device':torch.cuda.get_device_name(0),'torch':str(torch.__version__),'hip':str(torch.version.hip),'probe':float((probe@probe.T).sum().item()),
         'free_total_initial_bytes':list(torch.cuda.mem_get_info()),'properties':str(info),'rows':{}}
    data=np.load(q.data);aux=dict(np.load(q.aux));q.out.parent.mkdir(parents=True,exist_ok=True)
    for t in q.ticks:
        fp,ref=single(data,aux,t,torch.float32);ans['rows'][str(t)+'_float32']=fp
        if t<=240:
            dp,dref=single(data,aux,t,torch.float64);ans['rows'][str(t)+'_float64']=dp
            fp['fused_vs_float64']={k:[float(np.linalg.norm(a-b)/max(np.linalg.norm(b),1e-20)) for a,b in zip(ref[k],dref[k])] for k in ref}
        q.out.write_text(json.dumps(ans,indent=2,allow_nan=False)+'\n')
        print(t,{m:fp[m]['two_layer_fwd_bwd']['median_seconds'] for m in ('fused','tree')},fp['comparison']['gradients']['lower_mixer'],flush=True)

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('data',type=Path);a.add_argument('aux',type=Path);a.add_argument('shared',type=Path);a.add_argument('out',type=Path);a.add_argument('ticks',nargs='+',type=int);main(a.parse_args())
