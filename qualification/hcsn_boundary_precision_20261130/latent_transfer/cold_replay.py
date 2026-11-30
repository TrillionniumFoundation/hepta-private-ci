"""Replay each distinct best latent model on every test window through the priced port.

The native probabilities of each left/right three-word prefix are cached. Thus
all 64 priced terminal walls are still built from their actual full table.
"""
import argparse
import json
from pathlib import Path
import hashlib
import numpy as np
import torch
from study import EditableWallBank, read_data, mix_np

def plan(test):
    seven=np.zeros(len(test),dtype=np.int64)
    for j in range(7):seven=seven*27+test[:,j]
    seven,n=np.unique(seven,return_counts=True)
    context,y=seven//27,seven%27
    six,imap=np.unique(context,return_inverse=True)
    return six,imap,y,n


def decode(v,k):
    return (v[:,None]//(27**np.arange(k-1,-1,-1)))%27


@torch.no_grad()
def replay(p,q,net,six,imap,y,n):
    pts=torch.from_numpy(p)
    histories=pts[torch.from_numpy(decode(np.arange(27**3),3))]
    signs=net.bits[:8,-3:]
    toggled=torch.where(signs,1-histories[:,None],histories[:,None])
    def triple(i):
        return net._three_words(net.low[i:i+3]+(net.high[i:i+3]-net.low[i:i+3])*toggled)
    l=triple(0)@net.table;r=triple(3)
    out=np.empty((len(six),27));max_delta=0.
    for lo in range(0,len(six),512):
        code=six[lo:lo+512]
        left=torch.from_numpy(code//27**3);right=torch.from_numpy(code%27**3)
        wall=(l[left]@r[right].transpose(1,2)).reshape(-1,64)
        prob=net.readout((wall@net.sign[:,1:])/net.gain)
        if lo==0:
            raw=pts[torch.from_numpy(decode(code,6))]
            literal=net(raw)[0][:,-1]
            if float((literal-prob).abs().max())>1e-9:raise ValueError("native comparison")
        out[lo:lo+len(code)]=prob.numpy()
        direct=mix_np(p,decode(code,6))@q
        max_delta=max(max_delta,float(abs(direct-prob.numpy()).max()))
    if min(out.ravel())<=0:raise ValueError("nonpositive probability in replay")
    nll=float(-np.log2(out[imap,y])@n/n.sum())
    return dict(test_windows=int(n.sum()),unique_contexts=len(six),unique_pairs=len(imap),native_test_bits=nll,
                max_probability_difference=max_delta,minimum_probability=float(out.min()),
                max_probability_mass_error=float(abs(out.sum(1)-1).max()))

def main():
    a=argparse.ArgumentParser();a.add_argument("--data",type=Path,required=True);a.add_argument("--raw",type=Path,required=True)
    a.add_argument("--out",type=Path,required=True);args=a.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    test=read_data(args.data)[2]
    spec=plan(test); out={};memo={}
    for arm in ("direct","random_online","random_adam","supervised_online","supervised_adam"):
        for seed in (17,41,73):
            prefix=f"{arm}-{seed}"
            desc=json.loads((args.raw/(prefix+".json")).read_text())
            with np.load(args.raw/(prefix+".npz")) as z:p,q=z["best_p"],z["best_q"]
            key=hashlib.sha256(p.tobytes()+q.tobytes()).hexdigest()
            if key not in memo:
                net=EditableWallBank(27).set_vertex_values_(torch.from_numpy(q))
                memo[key]=replay(p,q,net,*spec)
            result=memo[key]
            diff=abs(result['native_test_bits']-desc['selected_test'])
            if diff>1e-8:raise ValueError((prefix,diff))
            out[prefix]=dict(**result,test_bits_absolute_error=diff,parameter_hash=key)
    args.out.write_text(json.dumps(out,indent=1)+"\n")

if __name__=="__main__":main()
