"""Offline byte-source verification, reproducible input streams and statistical-reference scores."""
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import torch

T=21;B=32


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def atomic_json(path,value):
    temp=path.with_suffix(path.suffix+".writing")
    temp.write_text(json.dumps(value,allow_nan=False,separators=(",",":"))+"\n")
    temp.replace(path)


def corpus(source,local,device):
    started={}
    meta=json.loads((source/"kaggle-input.json").read_text());arrays={};report={}
    for split,v in meta.items():
        if local is None:
            name=Path(v["file"]).name
            found=sorted(p for p in Path("/kaggle/input").rglob(name) if p.as_posix().endswith("/"+v["file"]))
            matches=[p for p in found if p.is_file() and sha(p.read_bytes())==v["raw_sha256"]]
            if not matches:raise ValueError(f"Missing pinned Kaggle {v['dataset']} version {v['version']} split {split}")
            path=matches[0];raw=path.read_bytes()
            if len(raw)!=v["raw_bytes"]:raise ValueError("Wrong pinned file length")
            lines=raw.splitlines(keepends=True);assert len(lines)==v["rows"]
            binary=b"".join(line if line.strip() else b"\n" for line in lines)
            note={"source":"Kaggle mounted dataset","mounted_path":str(path),"raw_sha256":sha(raw),"matched_paths":len(matches)}
        else:
            path=local/(split+".bytes");binary=path.read_bytes()
            note={"source":"verified canonical bytes (CPU smoke only)","path":str(path)}
        if sha(binary)!=v["target_sha256"]:raise ValueError(f"Canonical bytes changed in {split}")
        array=np.frombuffer(binary,dtype=np.uint8).copy()
        cpu=torch.from_numpy(array).unfold(0,T+1,T)
        arrays[split]=cpu
        report[split]={**note,"bytes":len(binary),"canonical_sha256":sha(binary),
                       "windows":len(cpu),"scorable_target_bytes":len(cpu)*T}
    panels={};panel_index={}
    for name in ("validation","test"):
        ids=torch.linspace(0,len(arrays[name])-1,512).round().long()
        panels[name]=arrays[name][ids].to(device);assert ids.unique().numel()==512
        panel_index[name]={"ids_sha256":sha(ids.numpy().astype("<i8").tobytes()),"data_sha256":sha(panels[name].cpu().numpy().tobytes())}
    return arrays,panels,report,panel_index


class Stream:
    def __init__(self,n,seed,stops,device):
        self.ids=np.random.default_rng(seed).integers(0,n,size=(max(stops),B),dtype=np.int64)
        self.tensor=torch.from_numpy(self.ids).to(device)
        self.digests={n:sha(self.ids[:n].astype("<i8",copy=False).tobytes()) for n in stops}
        self.distinct={n:int(np.unique(self.ids[:n]).size) for n in stops}
    def digest(self,step):
        return self.digests.get(step) or sha(self.ids[:step].astype("<i8",copy=False).tobytes())


def advance_counts(counts,rows,ids):
    for chunk in np.array_split(ids,max(1,math.ceil(len(ids)/256))):
        data=rows[chunk.reshape(-1)].astype(np.int32)
        keys=data[:,:-1]*256+data[:,1:]
        counts+=np.bincount(keys.ravel(),minlength=65536).reshape(256,256)


def statistical_score(logp,rows):
    if isinstance(rows,torch.Tensor):rows=rows.cpu().numpy()
    byrow=[]
    for k in range(0,len(rows),2048):
        block=rows[k:k+2048]
        byrow.extend((-logp[block[:,:-1],block[:,1:]]/math.log(2)).mean(1).tolist())
    return {"bpb":float(np.mean(byrow)),"target_count":len(rows)*T,"per_window_bpb_sha256":sha(np.asarray(byrow,dtype="<f8").tobytes())}
