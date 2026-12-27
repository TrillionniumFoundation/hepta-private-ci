"""Pinned E64 damaged-input replay and exact terminal-layer activation storage."""
import argparse
from collections import Counter
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import sys
import time
import types

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from transformers import AutoModel, AutoProcessor
from transformers.video_utils import VideoMetadata

CODES="434853f1eee07fc0e66006516c7370045c3c4de9a62600c099bacefb773e744f"
META="c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc"
LOCK="134877d10ba094abe8f4ed26822d012e9273f3535f6edf37dabb33f8c50f6263"
ROOT=Path(__file__).resolve().parent


def require(ok,label):
    if not ok:
        raise ValueError(label)


def read(path,wanted):
    data=path.read_bytes()
    require(hashlib.sha256(data).hexdigest()==wanted,"fixed file")
    return data


def output(path,value):
    with path.open("x") as f:
        print(json.dumps(value,indent=2,sort_keys=True,allow_nan=False),file=f)


def assets(folder):
    import transformers
    lock=json.loads(read(ROOT/"encoder-assets.json",LOCK))
    require({str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file()}==
            {r['rfilename'] for r in lock['files']} and len(lock['files'])==15,"file set")
    base=Path(transformers.__file__).parent
    for k,v in lock['transformers'].items():
        read(base/k,v['sha256'])
    for k,v in lock['versions'].items():
        require(importlib.metadata.version(k)==v,"package "+k)
    for row in lock['files']:
        p=folder/row['rfilename']
        require(p.stat().st_size==row['size'] and not p.is_symlink(),"asset")
        if 'lfs' in row:
            with p.open('rb') as f:
                require(hashlib.file_digest(f,'sha256').hexdigest()==row['lfs']['sha256'],"large asset")
        else:
            h=hashlib.sha1(f"blob {row['size']}\0".encode()+p.read_bytes()).hexdigest()
            require(h==row['blobId'],"file identity")
    return lock['revision']


def stage(model,source):
    code=read(source/'source/neural_media_codecs.py',CODES)
    codec=types.ModuleType('original_codec')
    sys.modules['original_codec']=codec
    exec(compile(code,'neural_media_codecs.py','exec'),codec.__dict__)
    bank=source/'bank_01'
    rows=json.loads(read(bank/'BANK_MANIFEST.json',META))['packets']
    require([p['split'] for p in rows]==["eval"]*8+["train"]*8,"participants")
    revision=assets(model)
    proc=AutoProcessor.from_pretrained(str(model),local_files_only=True,trust_remote_code=False)
    require(proc.feature_extractor.sampling_rate==16000 and proc.feature_extractor.dither==0,
            "deterministic audio features")
    enc,load=AutoModel.from_pretrained(str(model),local_files_only=True,trust_remote_code=False,
                 dtype=torch.float32,attn_implementation='eager',output_loading_info=True)
    require(not any(load.get(n) for n in ("missing_keys","unexpected_keys","mismatched_keys","error_msgs")),
            "weight loading")
    enc.eval().requires_grad_(False)
    require(sum(p.numel() for p in enc.parameters())==744371488 and
            all(p.device.type=='cpu' and p.dtype==torch.float32 for p in enc.parameters()),"model")
    return rows,bank,codec,revision,proc,enc


def preprocess(mode,raw,codec,proc):
    valid,values,_=codec.decode(mode,raw)
    require(valid,"input codec")
    if mode==0:
        x=dict(text=[raw.decode()])
    elif mode==1:
        x=dict(images=[Image.frombytes("RGB",(32,32),bytes(values))],
               images_kwargs=dict(max_soft_tokens=70))
    elif mode==2:
        x=dict(audio=[np.asarray(values,dtype=np.int16).astype(np.float32)/32768],sampling_rate=16000)
    else:
        m=VideoMetadata(total_num_frames=4,fps=4.,width=32,height=32,duration=1.,
                        video_backend="canonical-dib-codec-v1",frames_indices=[0,1,2,3])
        x=dict(videos=[np.asarray(values,dtype=np.uint8).reshape(4,32,32,3)],
               videos_kwargs=dict(video_metadata=[m],do_sample_frames=False,max_soft_tokens=70,
                                  add_timestamps=False),return_metadata=True)
    t=proc(**x,return_tensors="pt",padding=True,truncation=False)
    t.pop('video_metadata',None)
    require(len(t["input_ids"])==1 and t["input_ids"].shape[1]<=1024 and
            all(torch.isfinite(y).all() for y in t.values()),"tokens")
    return t


def pool(h,mask):
    return F.normalize((h.float()*mask).sum(1)/mask.sum(1),dim=-1)


class Tail(torch.nn.Module):
    """References to the actual last language-layer PLE, RMSNorm and embedding projection."""
    def __init__(self,enc):
        super().__init__()
        top=enc.language_model
        cell=top.layers[-1]
        self.ple=cell.ple_block
        self.register_buffer('scale',cell.layer_scalar)
        self.norm=top.norm
        self.project=top.embedding_projection

    def forward(self,h,l):
        z=self.ple(h,l)*self.scale
        return self.project(self.norm(z))


def configure():
    os.umask(0o077)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.manual_seed(0)
    torch.use_deterministic_algorithms(True)


def input_bytes(bank,r):
    raw=read(bank/r['name'],r['sha256'])
    require(len(raw)==r['bytes'],"length")
    return raw


def collect(model,source,out,report):
    configure()
    start=time.perf_counter()
    out.mkdir(mode=0o700)
    rows,bank,codec,revision,proc,enc=stage(model,source)
    print("model loaded",revision,round(time.perf_counter()-start,2),flush=True)
    tail=Tail(enc)
    require(all(not p.requires_grad for p in enc.parameters()),"immutable")
    with (out/'initial.pt').open('xb') as f:
        torch.save(tail.state_dict(),f)
    n=Counter()
    def count(k):
        def fn(obj,args):
            n[k]+=1
        return fn
    hooks=[part.register_forward_pre_hook(count(k)) for part,k in [
           (enc.vision_tower,'vision'),(enc.audio_tower,'audio'),(enc.language_model,'language')]]
    stash=[]
    def capture(obj,args):
        require(len(args)==2,"PLE arguments")
        stash.append(tuple(z.detach().clone() for z in args))
    tap=tail.ple.register_forward_pre_hook(capture)
    loaded=time.perf_counter()-start
    delta,matched=0.,0
    total,seen=0,0
    digests=[]
    for i,row in enumerate(rows):
        ref=np.frombuffer(input_bytes(bank,row['embedding']),'<f4').reshape(4,768)
        for mode,r in enumerate(row['inputs']):
            raw=input_bytes(bank,r)
            t=preprocess(mode,raw,codec,proc)
            with torch.no_grad():
                stash.clear()
                target=enc(**t).last_hidden_state
                require(len(stash)==1 and target.shape==(1,t["input_ids"].shape[1],768),"capture")
                h,l=stash[0]
                mask=t['attention_mask'].unsqueeze(-1).float()
                pred=tail(h,l)
                require(torch.equal(target,pred),"suffix identity")
                unit=pool(target,mask)[0]
                require(bool(torch.isfinite(unit).all()),"numerics")
                delta=max(delta,float(np.max(np.abs(ref[mode]-unit.numpy()))))
                matched+=int(ref[mode].tobytes()==unit.numpy().tobytes())
                total+=int(mask.numel())
                loc=out/f"activation_{i:02d}_{mode}.pt"
                with loc.open("xb") as f:
                    torch.save((h,l,mask,unit),f)
                digests.append(hashlib.sha256(loc.read_bytes()).hexdigest())
                seen+=1
        print('completed',seen,'matched',matched,'seconds',round(time.perf_counter()-start,2),flush=True)
    tap.remove()
    for t in hooks:
        t.remove()
    require(n==dict(vision=32,audio=16,language=64) and seen==64,"tower counts")
    require(assets(model)==revision,"assets after")
    output(out/'private.json',dict(records=digests,initial=hashlib.sha256((out/'initial.pt').read_bytes()).hexdigest()))
    result=dict(model_revision=revision,trainable_encoder_blocks={k:p.numel() for k,p in tail.named_parameters()},
                original_parameters=sum(p.numel() for p in enc.parameters()),torch=str(torch.__version__),
                counts=dict(n),contexts=16,inputs=seen,total_positions=total,matched=matched,
                original_max_error=delta,suffix_exact=seen,targets_read=False,load_s=loaded,
                elapsed_s=time.perf_counter()-start,device='cpu')
    output(report,result)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for n in ('model','source','out','report'):
        parser.add_argument(n,type=Path)
    a=parser.parse_args()
    collect(a.model,a.source,a.out,a.report)
