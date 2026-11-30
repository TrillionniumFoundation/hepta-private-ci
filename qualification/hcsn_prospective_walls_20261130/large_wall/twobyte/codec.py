"""Analytically program the fourth six-bit wall bank to carry two-byte history."""
import math
from pathlib import Path
import sys
import numpy as np
import torch
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'direct'))
from compiler import program
from study import Model,C,D,T


def ordinary(tables):
    modified=dict(tables)
    k=np.arange(64);v=((k>>1)&1)+2*(k&1)+((k>>1)&1)*(k&1)
    modified['ordinary']=(modified['center']+modified['scale']*v).tolist()
    return modified


def affine_wall(table,p,q):
    w=table.reshape(16,2,2).mean(0)
    return (1-p)*(1-q)*w[0,0]+(1-p)*q*w[0,1]+p*(1-q)*w[1,0]+p*q*w[1,1]


def signed_basis():
    # Two independent mean-zero orthonormal contrast columns per triple of coordinates.
    # Sparse supports avoid summing 256 cancelling signed terms in each physical output.
    Q=np.zeros((D,C))
    for j in range(C//2):
        Q[3*j:3*j+3,2*j]=np.asarray([1.,-1.,0.])/np.sqrt(2)
        Q[3*j:3*j+3,2*j+1]=np.asarray([1.,1.,-2.])/np.sqrt(6)
    return Q


@torch.inference_mode()
def compile_model(ref,tables,which='full'):
    tb=ordinary(tables)
    m=program(np.zeros((256,256)),tb,arm=which)
    last=m.blocks[-1];last.send.weight.zero_();last.send.bias.zero_()
    last.receive.weight.zero_();last.receive.bias.zero_()
    table=last.table.double().numpy()
    current=ref['cur'];prior=ref['prev'];pairs=ref['pair_ids']
    features=np.zeros((C,C));base=np.empty(C)
    scale=1/math.sqrt((D-1)/D**2+last.after.eps)
    def bit(cell,j,byte,high,low):
        lo=math.log(low/(1.-low));hi=math.log(high/(1.-high));delta=hi-lo
        last.send.weight[6*cell+j,int(byte)]=delta/scale
        last.send.bias[6*cell+j]=lo+delta/D
    def f(p,q):return affine_wall(table,p,q)
    # Unary current, unary previous and then selected pair cells form a triangular response matrix.
    for j,k in enumerate(current):
        bit(j,5,k,.75,.25);base[j]=f(.5,.25);features[j,j]=f(.5,.75)-base[j]
    for a,k in enumerate(prior):
        j=len(current)+a;bit(j,4,k,.75,.5)
        base[j]=f(.5,.5);features[j,j]=f(.75,.5)-base[j]
    ip={v:len(current)+j for j,v in enumerate(prior)};ic={v:j for j,v in enumerate(current)}
    for a,pair in enumerate(pairs):
        prev,cur=divmod(int(pair),256);j=len(current)+len(prior)+a
        bit(j,4,prev,.75,.5);bit(j,5,cur,.75,.25)
        none=f(.5,.25);onlyp=f(.75,.25);onlyc=f(.5,.75);both=f(.75,.75)
        base[j]=none;features[j,ip[prev]]=onlyp-none;features[j,ic[cur]]=onlyc-none
        features[j,j]=both+none-onlyp-onlyc
    inv=np.linalg.inv(features)
    Q=signed_basis();proj=2*Q@inv
    last.receive.weight.copy_(torch.from_numpy(proj))
    last.receive.bias.copy_(torch.from_numpy(-proj@base-Q.sum(1)))
    # q(y|cur,prev) equals q_fallback times a current correction and a selected pair correction.
    effect=np.zeros((C,256));general=ref['base_logp'][-1]
    effect[:len(current)]=ref['base_logp'][:-1]-general
    for j,(pair,v) in enumerate(zip(pairs,ref['pair_logp'])):
        effect[len(current)+len(prior)+j]=v-ref['base_logp'][ic[int(pair)%256]]
    factor=np.sqrt(C/D+m.norm.eps)
    m.head.weight.copy_(torch.from_numpy(.5*factor*effect.T@Q.T))
    m.head.bias.copy_(torch.from_numpy(general+.5*effect.sum(0)))
    m.eval()
    return m,dict(mixed_difference=float(f(.75,.75)+f(.5,.25)-f(.75,.25)-f(.5,.75)),
                  triangular_condition=float(np.linalg.cond(features)),
                  orthogonal_error=float(np.linalg.norm(Q.T@Q-np.eye(C),ord=np.inf)),
                  mean_zero_error=float(np.abs(Q.sum(0)).max()))


def select_rows(ref,prev,cur):
    # Row indexes refer to 97 base rows followed by 128 trained pair rows.
    cb=np.full(256,len(ref['cur']),np.int16);cb[ref['cur']]=np.arange(len(ref['cur']))
    lookup=np.full(257*256,-1,np.int16);lookup[ref['pair_ids']]=len(ref['base_logp'])+np.arange(len(ref['pair_ids']))
    a=lookup[np.asarray(prev,dtype=np.int32)*256+cur.astype(np.int32)];return np.where(a<0,cb[cur],a)


def encoded_table(ref):
    return np.vstack((ref['base_logp'],ref['pair_logp']))


@torch.inference_mode()
def numerical_test(m,ref):
    # All previous/current combinations pass through the *stored* final readout and the
    # actual lower three blocks' unary outputs. Four constant front bits allow exact
    # marginalization of the fourth block's table in O(4) rather than 64 states.
    b=m.blocks[-1]
    z=m.embed(torch.arange(256)[:,None])+m.pos[None,:1,:]
    one=z.clone()
    for layer in m.blocks[:-1]:z=layer(z)
    unary_error=(z-one).abs().max().item()
    bit=b.send(b.after(z+b.ff(b.pre(z)))).reshape(256,C,6).sigmoid()
    assert torch.equal(bit[:,:,:4],torch.full_like(bit[:,:,:4],.5))
    four=b.table.reshape(16,2,2).mean(0)
    decoded=encoded_table(ref);worst=0.;bos_error=0.
    cur=np.arange(256,dtype=np.int32)
    for p in range(257):
        v=bit[p,:,4] if p!=256 else torch.full((C,),.5)
        w=bit[:,:,5]
        boundary=(1-v)*(1-w)*four[0,0]+(1-v)*w*four[0,1]+v*(1-w)*four[1,0]+v*w*four[1,1]
        logits=m.head(m.norm(b.receive(boundary))).log_softmax(-1).numpy()
        gap=float(np.max(np.abs(logits-decoded[select_rows(ref,np.full(256,p),cur)])))
        worst=max(worst,gap)
        if p==256:bos_error=gap
    rng=np.random.default_rng(90821)
    tokens=rng.integers(0,256,size=(96,T))
    # Also collect real high-frequency selected previous/current patterns in the full graph.
    for j,k in enumerate(ref['pair_ids']):
        i=j%96;t=2*(j//96)+1;tokens[i,t-1:t+1]=divmod(int(k),256)
    xs=torch.as_tensor(tokens)
    def native_scores(rows):return torch.cat([m(x) for x in rows.split(4)])
    original=native_scores(xs)
    native=original.log_softmax(-1).numpy()
    lag=np.column_stack((np.full(len(tokens),256),tokens[:,:-1]))
    native_gap=float(abs(native-decoded[select_rows(ref,lag,tokens)]).max())
    changed=xs.clone();changed[:,7:]=(changed[:,7:]+107)%256
    future=float((native_scores(changed)[:,:7]-original[:,:7]).abs().max())
    # Replace the exact fourth terminal wall; any input-dependent shortcut would survive.
    saved=b.boundary
    b.boundary=lambda x:torch.zeros((*x.shape[:2],C),dtype=x.dtype)
    clamped=float((native_scores(xs)-native_scores(changed)).abs().max())
    b.boundary=saved
    assert max(worst,native_gap)<.01 and future<1e-6 and clamped==0 and unary_error<1e-5
    return dict(unary_max=unary_error,all_65792_contexts_logp_max=worst,bos_logp_max=bos_error,
                full_forward_96_sequences_logp_max=native_gap,prefix_error=future,clamped_fourth_port_error=clamped)


@torch.inference_mode()
def native_metric(model,rows):
    model.eval();loss=[]
    for j in range(0,len(rows),4):
        token=torch.from_numpy(np.array(rows[j:j+4])).long()
        pred=model(token[:,:-1]);target=token[:,1:]
        point=torch.nn.functional.cross_entropy(pred.flatten(0,1),target.reshape(-1),reduction='none').reshape(len(token),-1)
        loss.extend((point.mean(1)/math.log(2)).tolist())
    return dict(bpb=float(np.mean(loss)),per_block_bpb=loss)
