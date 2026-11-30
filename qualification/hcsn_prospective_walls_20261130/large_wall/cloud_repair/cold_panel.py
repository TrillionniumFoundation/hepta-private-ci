"""Independent CPU load/score of an original ZIP first member or newly collected single-model files."""
from pathlib import Path
import argparse
import ast
import gc
import hashlib
import io
import json
import math
import os
import struct
import time
import zlib


def digest(raw):return hashlib.sha256(raw).hexdigest()

def weights(path,original):
    data=path.read_bytes()
    if original:
        assert digest(data)=='5423971a983e5689130d9b0bc9fb57b097deb72eb06132cc0d35451e260a34cb'
        hdr=struct.unpack_from('<IHHHHHIIIHH',data)
        magic,ver,flags,method,_,_,crc,size,total,fn,ex=hdr
        assert magic==0x04034b50 and flags==method==0 and size==total
        assert data[30:30+fn]==b'full.pt'
        raw=data[30+fn+ex:30+fn+ex+size];assert zlib.crc32(raw)&0xffffffff==crc
        assert digest(raw)=='cdd81c6fa334b7ebcca58c2e5b026eff70c8ea70854121ab5b70c548ca4ab147'
        return raw
    return data

def main(args):
    import numpy as np
    import torch
    import torch.nn.functional as F
    os.nice(15);torch.set_num_threads(1)
    cpu=os.sched_getaffinity(0);os.sched_setaffinity(0,{max(cpu)})
    raw=weights(args.state,args.original);sha=digest(raw)
    if args.expected:assert sha==args.expected
    with args.source.open('rb') as f:source=f.read()
    expected='15975a4017236858b1cdea312d5354acd2d20ba193605c319606d7cb43207409' if args.original else '94f342a43ed5b4beb7071c6c9c5f622124e58767be1f4ae8fff0d7da349a41a4'
    assert digest(source)==expected
    tree=ast.parse(source.decode());last=tree.body.pop();assert last.value.func.id=='study';tables=ast.literal_eval(last.value.args[0])
    namespace={'__file__':str(args.source)};exec(compile(tree,'frozen-model-source','exec'),namespace)
    start=time.perf_counter();net=namespace['Model'](args.arm,tables).eval();w=torch.load(io.BytesIO(raw),weights_only=True,map_location='cpu');net.load_state_dict(w);del w,raw;gc.collect()
    panels=np.load(args.panels);scores={}
    with torch.inference_mode():
        for key in ('validation','test'):
            blocks=torch.from_numpy(panels[key]).long();assert blocks.shape==(512,22)
            arr=[]
            for row in blocks.split(4):
                logits=net(row[:,:-1]);labels=row[:,1:]
                losses=F.cross_entropy(logits.flatten(0,1),labels.reshape(-1),reduction='none').reshape_as(labels)
                arr.extend((losses.mean(1)/math.log(2.)).double().tolist())
            assert np.isfinite(arr).all();scores[key]=dict(bpb=float(np.mean(arr)),per_block_bpb=arr,targets=int(len(arr)*21),array_sha256=digest(panels[key].tobytes()))
    out=dict(arm=args.arm,state_sha256=sha,source_sha256=expected,device='cpu',inference='fp32 operations on exported fp16 checkpoint reconstructed into fp32 module',parameters=sum(p.numel() for p in net.parameters()),
             original_partial_archive=bool(args.original),scores=scores,torch=str(torch.__version__),cold_model_rebuild_and_fixed_panel_seconds=time.perf_counter()-start)
    args.output.write_text(json.dumps(out)+'\n');print({k:v['bpb'] for k,v in scores.items()},flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--state',type=Path,required=True);p.add_argument('--source',type=Path,required=True);p.add_argument('--arm',required=True);p.add_argument('--original',action='store_true');p.add_argument('--expected');p.add_argument('--panels',type=Path,required=True);p.add_argument('--output',type=Path,required=True);main(p.parse_args())
