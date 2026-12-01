"""Natural history truncations with positions held fixed; phase ablations and dynamical Jacobian."""
from pathlib import Path
import argparse
import json
import time
import numpy as np
import torch
from torch.nn import functional as F
from language import load_fused, ByteModel, FusedCell, WIDTH
from experiment import split, mean_bits, sha


def logits(net,ids,position0,intervention='standard'):
    n,t=ids.shape
    h=net.emb(ids)+net.pos[position0:position0+t]
    p=net.pre(h)
    if net.arm=='transformer':
        q,k,v=[el.view(n,t,4,WIDTH//4).transpose(1,2) for el in net.qkv(p).chunk(3,dim=-1)]
        temporal=F.scaled_dot_product_attention(q,k,v,is_causal=True).transpose(1,2).reshape(n,t,WIDTH)
    else:
        mode=2 if net.arm=='lif' else int(net.arm=='native-drive' or intervention=='remove_phase')
        temporal=FusedCell.apply(net.drive(p),mode)
    if intervention=='zero_temporal':
        temporal=torch.zeros_like(temporal)
    h=h+net.mix(temporal)
    h=h+net.ff(net.norm_ff(h))
    return F.linear(net.final(h),net.emb.weight,net.out_bias)


def dynamics(net,tok):
    h=net.emb(tok)+net.pos[:tok.shape[1]];d=net.drive(net.pre(h)).double()
    a=np.exp(-.2);v=torch.zeros_like(d[:,0]);logjac=torch.full_like(v,-.2*tok.shape[1]);count=0
    for g in d.unbind(1):
        f=a*v+(1-a)*g;hit=f>=.5
        den=torch.where(hit,g-.5,torch.ones_like(g))
        v=torch.where(hit,g*(f-.5)/den,f)
        logjac+=torch.where(hit,torch.log(g/den),torch.zeros_like(g))
        count+=int(hit.sum())
    return count,logjac.flatten().numpy()


def check(args):
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    load_fused(args.lib);train,dev,test=split(args.corpus.read_bytes())
    data=np.frombuffer(test,dtype=np.uint8)
    index=np.arange(32,len(test),16)
    full=torch.tensor(data[index[:,None]-np.arange(32,0,-1)],dtype=torch.int64)
    target=torch.tensor(data[index],dtype=torch.int64)
    seal=json.loads((args.study/'validation_seal.json').read_text())
    assert len(seal['workers'])==15
    result=dict(protocol_sha256=sha(Path(__file__).with_name('MEMORY_PROTOCOL.md')),target_count=len(index),rows=[])
    for file,digest in seal['workers'].items():
        path=args.study/'runs'/file; assert sha(path)==digest;row=json.loads(path.read_bytes())
        net=ByteModel(row['arm']);net.eval()
        w=row['state_files']['512'];f=args.study/'states'/w['filename'];assert sha(f)==w['sha256']
        with np.load(f,allow_pickle=False) as z:net.load_state_dict({p:torch.from_numpy(z[p]) for p in z.files})
        context={n:[] for n in (1,4,8,16,32)}
        intervene={name:[] for name in ('remove_phase','zero_temporal')}
        hits=0;jac=[];worst=0.
        start=time.perf_counter()
        with torch.no_grad():
            for i in range(0,len(index),64):
                xx=full[i:i+64];yy=target[i:i+64]
                for n,buckets in context.items():
                    score=logits(net,xx[:,-n:],32-n)
                    buckets.extend(F.cross_entropy(score[:,-1],yy,reduction='none').tolist())
                worst=max(worst,float((score-net(xx)).abs().max()))
                if row['arm'].endswith('phase'):
                    for mode,records in intervene.items():
                        score=logits(net,xx,0,mode)
                        records.extend(F.cross_entropy(score[:,-1],yy,reduction='none').tolist())
                    counts,j=dynamics(net,xx);hits+=counts;jac.append(j)
        assert worst<2e-6
        rec=dict(seed=row['seed'],arm=row['arm'],seconds=time.perf_counter()-start,
                 max_unperturbed_logit_error=worst,bpc_by_context={k:mean_bits(np.array(v)) for k,v in context.items()})
        if jac:
            rec.update(bpc_after_intervention={k:mean_bits(np.array(v)) for k,v in intervene.items()},
                       crossing_fraction=hits/(len(index)*WIDTH*32),total_hits=hits,
                       log_membrane_jacobian_quantiles=dict(zip(['min','p10','median','p90','p99','max'],
                                                               np.quantile(np.concatenate(jac),[0,.1,.5,.9,.99,1]).tolist())))
        result['rows'].append(rec);args.output.write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    a=argparse.ArgumentParser()
    for key in ('corpus','study','lib','output'):a.add_argument(key,type=Path)
    check(a.parse_args())
