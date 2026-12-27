"""Pinned BF16 loader for the third, biased-projection, open checkpoint."""
import json
from pathlib import Path
import sys

import numpy as np

from bias_device import SHAPE,sizes
from open_decoder import BASE,body,require
from open_source import Checkpoint,file_digest,text_encoder

VOCAB = 151936
PIN = "3c74456c8bbb0eed541b28c6de5ec7c8f0da9c0c5b147f240a1accccec69c1bf"


def files(folder):
    manifest = BASE/"bias_weights.json"
    require(file_digest(manifest)==PIN,"manifest")
    spec = json.loads(manifest.read_bytes())
    root = Path(folder).resolve(strict=True)
    for name,(size,hash_) in spec["files"].items():
        p = root/name
        require(p.is_file() and p.resolve()==p and p.stat().st_size==size and
                file_digest(p)==hash_,"source file "+name)
    cfg = json.loads((root/"config.json").read_bytes())
    s = SHAPE
    want = dict(hidden_size=s.d,intermediate_size=s.ff,num_attention_heads=s.heads,
                num_key_value_heads=s.kv,num_hidden_layers=s.layers,rms_norm_eps=s.eps,rope_theta=s.theta,
                vocab_size=VOCAB,tie_word_embeddings=True,model_type="qwen2",
                hidden_act="silu",use_sliding_window=False,torch_dtype="bfloat16")
    require(all(cfg[k]==v for k,v in want.items()) and not cfg.get("rope_scaling") and
            cfg.get("head_dim",s.d//s.heads)==s.width,"configuration")
    return root


def inventory():
    expected = {name:shape for _,name,shape in SHAPE.params()}
    expected.update(dict(sizes(SHAPE)))
    expected["model.embed_tokens.weight"] = (VOCAB,SHAPE.d)
    return expected


def schema(header,total):
    expected = inventory()
    if "lm_head.weight" in header:
        expected["lm_head.weight"] = (VOCAB,SHAPE.d)
    require(set(header)==set(expected),"keys")
    sections = []
    for name,shape in expected.items():
        item = header[name]
        a,b = item["data_offsets"]
        require(item["dtype"]=="BF16" and item["shape"]==list(shape) and
                type(a) is int and type(b) is int and b-a==int(np.prod(shape))*2,"section")
        sections.append((a,b,name))
    cur = 0
    for a,b,_ in sorted(sections):
        require(cur==a and b>a and b<=total,"sections")
        cur = b
    require(cur==total,"length")
    return expected


class Third(Checkpoint):
    def __init__(self,folder):
        self.root = files(folder)
        self.key = "m"
        self.shape = SHAPE
        self.encode,self.ids = text_encoder(self.root)
        path = self.root/"model.safetensors"
        with path.open("rb") as f:
            size = int.from_bytes(f.read(8),"little")
            require(0<size<1000000,"header")
            header = json.loads(f.read(size))
        header.pop("__metadata__",None)
        self.arrays = {}
        expected = schema(header,path.stat().st_size-8-size)
        for name,shape in expected.items():
            start = header[name]["data_offsets"][0]
            self.arrays[name] = np.memmap(path,dtype="<u2",mode="r",offset=8+size+start,shape=shape)
        self.input = self.arrays["model.embed_tokens.weight"]
        self.output = self.arrays.get("lm_head.weight",self.input)
        require(self.output is self.input or
                all(np.array_equal(self.input[i:i+2048],self.output[i:i+2048])
                    for i in range(0,VOCAB,2048)),"readout")
        self.letters = self.unpack(self.output[self.ids])

    def query(self,*args):
        raise ValueError("use explicit chat strings and the bias-enabled decoder")


if __name__=="__main__":
    model = Third(sys.argv[1])
    print(body(dict(pin=PIN,parts=len(model.arrays),
                    count=sum(int(a.size) for a in model.arrays.values()),
                    bias=sum(int(model.arrays[k].size) for k,s in sizes(SHAPE)),
                    answer=[model.encode(w) for w in ("Yes","No")])).decode())
