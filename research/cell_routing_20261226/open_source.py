"""Pinned read-only local checkpoints. CUDA compiler and upstream model files stay separate."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from open_decoder import BASE,Engine,Shape,body,distance,reference,require
from open_tasks import LETTERS,SYSTEM,examples,fingerprint,render

SHAPES = {"q":Shape(1024,16,8,128,3072,28,True,1e-6,1000000),
          "s":Shape(960,15,5,64,2560,32,False,1e-5,100000)}
VOCAB = {"q":151936,"s":49152}
MANIFEST = json.loads((BASE/"open_weights.json").read_bytes())


def file_digest(path):
    h = sha256()
    with path.open("rb") as f:
        for part in iter(lambda:f.read(1048576),b""):
            h.update(part)
    return h.hexdigest()


def verify(folder,key,include_model):
    root = Path(folder).resolve(strict=True)
    for name,(length,expected) in MANIFEST[key]["files"].items():
        if name=="model.safetensors" and not include_model:
            continue
        p = root/name
        require(Path(name).name==name and p.resolve()==p and p.is_file() and
                p.stat().st_size==length and file_digest(p)==expected,"file "+name)
    s = SHAPES[key]
    config = json.loads((root/"config.json").read_bytes())
    want = (s.d,s.ff,s.heads,s.kv,s.layers,s.theta,s.eps,VOCAB[key])
    require(tuple(config[k] for k in ("hidden_size","intermediate_size","num_attention_heads",
                 "num_key_value_heads","num_hidden_layers","rope_theta","rms_norm_eps","vocab_size"))==want,
            "dimensions")
    require(config["hidden_act"]=="silu" and config["tie_word_embeddings"] and
            not config["attention_bias"] and not config.get("rope_scaling") and
            not config.get("use_sliding_window") and config.get("head_dim",s.d//s.heads)==s.width,
            "block type")
    require(body(fingerprint())+b"\n"==(BASE/"open_tasks.json").read_bytes(),"locked prompts")
    return root


def text_encoder(root):
    from tokenizers import Tokenizer
    tok = Tokenizer.from_file(str(root/"tokenizer.json"))
    def encode(text):
        return tuple(tok.encode(text,add_special_tokens=False).ids)
    letters = [encode(v) for v in LETTERS]
    require(len(set(letters))==5 and all(len(v)==1 for v in letters),"single token classes")
    return encode,[v[0] for v in letters]

def template_check(folder,key):
    """Run only on fixed template hashes in a trusted test environment."""
    from jinja2.sandbox import ImmutableSandboxedEnvironment
    root = verify(folder,key,False)
    encode,choices = text_encoder(root)
    template = json.loads((root/"tokenizer_config.json").read_bytes())["chat_template"]
    env = ImmutableSandboxedEnvironment(trim_blocks=True,lstrip_blocks=True)
    fmt = env.from_string(template)
    sizes = []
    trace = sha256()
    for _,text,_ in examples():
        for sequence in ("","A","AABC","ABCD","DDDD"):
            user = "Request: "+text+"\nCompleted letters: "+(", ".join(sequence) or "none")+"\nNext letter?"
            msg = [dict(role="system",content=SYSTEM),dict(role="user",content=user)]
            value = fmt.render(messages=msg,add_generation_prompt=True,enable_thinking=False)
            require(render(key,text,sequence)==value,"template")
            ids = encode(value)
            require(0<len(ids)<=512 and all(0<=v<VOCAB[key] for v in ids),"token")
            trace.update(body(ids))
            sizes.append(len(ids))
    return dict(count=len(sizes),span=[min(sizes),max(sizes)],actions=choices,ids=trace.hexdigest())


class Checkpoint:
    def __init__(self,folder,key):
        self.root = verify(folder,key,True)
        self.key = key
        self.shape = s = SHAPES[key]
        self.encode,self.ids = text_encoder(self.root)
        path = self.root/"model.safetensors"
        with path.open("rb") as data:
            size = int.from_bytes(data.read(8),"little")
            require(0<size<1000000,"header")
            header = json.loads(data.read(size))
        header.pop("__metadata__",None)
        expected = {k:d for _,k,d in s.params()}
        expected["model.embed_tokens.weight"] = (VOCAB[key],s.d)
        if key=="q":
            expected["lm_head.weight"] = (VOCAB[key],s.d)
        require(set(header)==set(expected),"model inventory")
        self.arrays = {}
        intervals = []
        for name,spec in header.items():
            dim = expected[name]
            require(spec["dtype"]=="BF16" and spec["shape"]==list(dim),"BF16 decoder")
            start,end = spec["data_offsets"]
            count = int(np.prod(dim))
            require(type(start) is int and type(end) is int and
                    0<=start<end<=path.stat().st_size-8-size and end-start==count*2,"bounds")
            intervals.append((start,end))
            self.arrays[name] = np.memmap(path,dtype="<u2",mode="r",offset=8+size+start,shape=dim)
        cursor = 0
        for start,end in sorted(intervals):
            require(start==cursor,"layout")
            cursor = end
        require(cursor==path.stat().st_size-8-size,"trailing")
        self.input = self.arrays["model.embed_tokens.weight"]
        self.output = self.arrays.get("lm_head.weight",self.input)
        require(self.output is self.input or
                all(np.array_equal(self.input[j:j+2048],self.output[j:j+2048])
                    for j in range(0,VOCAB[key],2048)),"tied readout")
        self.letters = self.unpack(self.output[self.ids])

    @staticmethod
    def unpack(x):
        words = x.astype("<u4")
        words <<= 16
        z = words.view("<f4")
        require(np.isfinite(z).all(),"finite")
        return z

    def __call__(self,name):
        return self.unpack(self.arrays[name])

    def embeds(self,ids):
        require(0<len(ids)<=512 and all(type(i) is int and 0<=i<len(self.input) for i in ids),"IDs")
        return self.unpack(self.input[list(ids)])

    def query(self,engine,text,history):
        tokens = self.encode(render(self.key,text,history))
        hidden = engine.prefill(self.embeds(tokens))[-1].copy()
        return hidden,self.letters@hidden,len(tokens)


def crosscheck(checkpoint,engine):
    """Short numeric prefixes and an actual request, before looking at evaluation outcomes."""
    bank = checkpoint
    a = list(bank.encode("One red pen."))
    b = list(bank.encode(render(bank.key,next(examples())[1],"")))
    rows = []
    for tokens in (a,b):
        x = bank.embeds(tokens)
        got = engine.prefill(x)
        gold = reference(bank.shape,bank,x)
        z = distance(got,gold)
        lhs = got[-1]@bank.letters.T
        rhs = gold[-1]@bank.letters.astype(np.float64).T
        gap = float(np.max(np.abs(lhs-rhs)))
        require(z<.001 and gap<.01 and np.argmax(lhs)==np.argmax(rhs),"CPU agreement")
        require(np.array_equal(got,engine.prefill(x)),"repeat")
        rows.append([len(tokens),z,gap,int(np.argmax(rhs))])
    return rows


if __name__=="__main__":
    mode,folder,key = sys.argv[1:4]
    if mode=="templates":
        print(body(template_check(folder,key)).decode())
    elif mode=="compare":
        model = Checkpoint(folder,key)
        with Engine(sys.argv[4],model.shape,model) as gpu:
            print(body(crosscheck(model,gpu)).decode())
    else:
        raise ValueError("mode")
