"""Compile positive absorption-moment tables and compare FP64 inference in one native backend."""
import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import tempfile
import time

import numpy as np
import torch
from torch.nn import functional as F

from compact_transport import transported_atoms
from compact_torch import CompactTransport
from compact_lm import run_compact
from resolution_physics import BASE, CONTROLS, RESET, VAR, kernel, nodes
from resolution_lm import compare, load_file, quotes_at


def native(lib,margin,bank,feature,compact=False,gamma=0):
    ptr=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')
    if compact:
        f=lib.compact_price
        f.argtypes=[ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_double,ptr,ptr,ctypes.c_int,
                    ctypes.c_double,ptr,ctypes.c_double,ptr]
    else:
        f=lib.dense_price
        f.argtypes=[ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,ptr,ptr,ptr,ptr]
    f.restype=ctypes.c_int
    bank=np.ascontiguousarray(bank,np.float64)
    feature=np.ascontiguousarray(feature,np.float64)
    def compute(z):
        z=np.ascontiguousarray(z,np.float64)
        b,t=z.shape
        out=np.empty((b,t,3),np.float64)
        if compact:
            rc=f(b,t,len(margin),margin[1]-margin[0],z,bank,len(feature),.005,feature,gamma,out)
        else:
            rc=f(b,t,len(margin)+1,int(np.flatnonzero(margin==RESET)[0]),z,bank,feature,out)
        if rc: raise ValueError(f'Native transport domain error {rc}')
        return out
    return compute


@torch.no_grad()
def forward(net,ids,fn):
    value=net.embedding(ids)
    traces=[]
    for layer in net.layers:
        z=2*torch.tanh(layer.drive(layer.norm(value)))
        b,t,w=z.shape
        flat=z.permute(0,2,1).reshape(-1,t).numpy()
        arr=fn(flat)
        quote=torch.from_numpy(arr).reshape(b,w,t,3).permute(0,2,1,3).to(value.dtype)
        value=(quote*layer.gains).sum(-1)+layer.bias
        traces.append((z.numpy(),quote.numpy()))
    return net.readout(net.norm(value)),traces


def frozen(root,orig,bank,previous):
    panel=root/'panels.npz'
    assert hashlib.sha256(panel.read_bytes()).hexdigest()=='1f3558f6c932f33fab84016e6ddfbcc50380f04196445464d77550462024ee3b'
    with np.load(panel) as archive:
        train=torch.tensor(archive['train'].astype('int64'))
        val=torch.tensor(archive['validation'][::8].astype('int64'))
    torch.manual_seed(1801)
    net=orig.build('prices',bank)
    optim=torch.optim.AdamW(net.parameters(),lr=.002,weight_decay=.01)
    draw=np.random.default_rng(1801).integers(0,len(train),size=(64,32))
    for idx in draw:
        optim.zero_grad(set_to_none=True)
        row=train[idx]
        loss=F.cross_entropy(net(row[:,:-1]).transpose(1,2),row[:,1:])
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),1.)
        optim.step()
    sha=hashlib.sha256()
    for k,v in sorted(net.named_parameters()):
        sha.update(k.encode()+b'\0')
        sha.update(v.detach().numpy().astype('<f4').tobytes())
    assert sha.hexdigest()==previous['float32_le_named_parameters_sha256']
    return net.eval(),val


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--upstream',required=True,type=Path)
    p.add_argument('--pricing',required=True,type=Path)
    p.add_argument('--compact',required=True,type=Path)
    p.add_argument('--previous',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    args=p.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    root=args.upstream
    orig=load_file('lookup_lm_reference',root/'model.py')
    pricing=load_file('lookup_price_ref',args.pricing)
    bank=json.loads((root/'table.json').read_text())
    prev=json.loads(args.previous.read_text())
    net,val=frozen(root,orig,bank,prev)
    contract=pricing.Prices(pricing.Contract(r=.065,payout=.02,sigma=np.sqrt(VAR)))
    started=time.perf_counter()
    xquote=np.arange(901)*.005
    equity=np.array([contract.equity(x)/contract.equity(.8) for x in xquote])
    quote_seconds=time.perf_counter()-started
    prep_sec={}
    table_bytes={}
    source=Path(__file__).with_name('compact_kernels.cpp')
    flags=['-std=c++17','-O3','-march=native','-ffp-contract=off','-fPIC','-shared']
    with tempfile.TemporaryDirectory() as tmp:
        so=Path(tmp)/'transport.so'
        tic=time.perf_counter()
        subprocess.run(['g++',*flags,str(source),'-o',str(so)],check=True)
        compile_seconds=time.perf_counter()-tic
        so_obj=ctypes.CDLL(str(so))
        fns={}
        for k,x in [('coarse',BASE),('fine',nodes(.05))]:
            tic=time.perf_counter()
            mat=np.stack([kernel(x,z) for z in CONTROLS])
            price_array=quotes_at(x,bank,contract,False)
            fns[k]=native(so_obj,x,mat,price_array)
            prep_sec[k]=time.perf_counter()-tic
            table_bytes[k]=mat.nbytes+price_array.nbytes
        for name,spacing in [('lookup025',.025),('lookup010',.01)]:
            tic=time.perf_counter()
            x=np.arange(round(4.5/spacing)+1)*spacing
            def row(z):
                moments,hit=transported_atoms(x,z)
                return np.c_[moments.reshape(len(x),15),hit]
            mat=np.stack([row(z) for z in CONTROLS])
            assert abs(mat[:,:,:5].sum(2)+mat[:,:,15]-1).max()<1e-12
            fns[name]=native(so_obj,x,mat,equity,True,contract.gamma)
            prep_sec[name]=time.perf_counter()-tic
            table_bytes[name]=mat.nbytes+equity.nbytes
        results={k:forward(net,val[:,:-1],fn) for k,fn in fns.items()}
        exact_cell=CompactTransport(equity,.005,contract.gamma)
        results['exact_torch']=run_compact(net,val[:,:-1],exact_cell)
        ref=results['fine']
        quality={k:compare(v,ref,val[:,1:]) for k,v in results.items()}
        assert abs(quality['fine']['bpb']-prev['metrics']['dx050']['bpb'])<1e-7
        assert abs(quality['coarse']['bpb']-prev['metrics']['coarse']['bpb'])<1e-7
        with np.errstate(over='raise'):
            data=json.loads(args.compact.read_text())['trajectories']
            paths={k:v for group in data.values() for k,v in group.items()}
            z=np.array([v['z'] for v in paths.values()])
            truth=np.array([v['method']['moments']['events'] for v in paths.values()])
            phys={}
            for k in ['lookup025','lookup010']:
                flux=fns[k](z)[:,:,2]
                delta=(flux-truth).sum(1)
                phys[k]=dict(max_cumulative=float(np.max(abs(delta))),
                             median_cumulative=float(np.median(abs(delta))),
                             max_frame=float(np.max(abs(flux-truth))),
                             by_path=dict(zip(paths,delta.tolist())))
        labels=list(results)
        tms={k:[] for k in labels}
        for i in range(7):
            for k in np.random.default_rng(813062+i).permutation(labels):
                tic=time.perf_counter()
                if k=='exact_torch':
                    run_compact(net,val[:,:-1],exact_cell)
                else:
                    forward(net,val[:,:-1],fns[k])
                tms[k].append(time.perf_counter()-tic)
    perf={k:dict(median=float(np.median(v)),minimum=min(v),maximum=max(v),all=v) for k,v in tms.items()}
    passed={k:bool(phys[k]['max_cumulative']<.003 and abs(quality[k]['delta_bpb'])<.002 and
                   perf[k]['median']<perf['fine']['median']) for k in phys}
    out=dict(passed=passed,conditional_moment_error=phys,quality=quality,
             end_to_end_cpu_seconds=perf,lookup_plus_quote_table_bytes=table_bytes,
             bank_build_seconds=prep_sec,equity_precompute_seconds=quote_seconds,compile_seconds=compile_seconds,
             compiler=subprocess.check_output(['g++','--version'],text=True).splitlines()[0],
             flags=flags,cpu=platform.machine(),torch=str(torch.__version__),
             single_thread=True,torch_reader_fp32=True,kernels_fp64=True)
    args.output.write_text(json.dumps(out,separators=(',',':'),allow_nan=False)+'\n')
    print(passed,{k:(phys[k]['max_cumulative'],quality[k]['delta_bpb']) for k in phys})
    print({k:(v['median'],v['minimum'],v['maximum']) for k,v in perf.items()},table_bytes)


if __name__=='__main__':
    main()
