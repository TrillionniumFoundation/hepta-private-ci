"""Extract a fixed request span and an unprompted mean, without retaining tokens in the report."""
from hashlib import sha256
from pathlib import Path
import sys
from time import perf_counter_ns as clock

import numpy as np

from open_decoder import Engine,body,require
from open_source import Checkpoint
from open_tasks import render
from transfer_inputs import data,digest


def select(offsets,begin,end):
    require(0<=begin<end and 0<len(offsets)<=512,"coordinates")
    selected = []
    coverage = set()
    for i,(lo,hi) in enumerate(offsets):
        require(0<=lo<=hi,"token span")
        if min(hi,end)>max(lo,begin):
            selected.append(i)
            coverage.update(range(max(lo,begin),min(hi,end)))
    require(coverage==set(range(begin,end)) and
            selected==list(range(selected[0],selected[-1]+1)),"complete request")
    return selected


def states(gpu,bank,tok,text):
    prompt = render(bank.key,text,"")
    before,rest = prompt.split("Request: ",1)
    require(rest.startswith(text+"\nCompleted letters: none\n"),"template")
    begin = len(before)+len("Request: ")
    nested = tok.encode(prompt,add_special_tokens=False)
    ids = tuple(nested.ids)
    require(ids==bank.encode(prompt) and len(ids)==len(nested.offsets),"input")
    idx = select(nested.offsets,begin,begin+len(text))
    h = gpu.prefill(bank.embeds(ids))
    p = np.stack([h[-1],h[idx].mean(axis=0,dtype=np.float64)])
    raw = bank.encode(text)
    h0 = gpu.prefill(bank.embeds(raw))
    q = h0.mean(axis=0,dtype=np.float64)
    return np.vstack([p,q]),(len(ids),idx[0],len(idx),len(raw)),(ids,idx,raw)


def collect(key,folder,out,lib,previous):
    from tokenizers import Tokenizer
    items = data()
    model = Checkpoint(folder,key)
    tok = Tokenizer.from_file(str(Path(folder)/"tokenizer.json"))
    h = np.load(Path(previous)/"embeddings.npy",allow_pickle=False)
    rows = []
    sizes = []
    record = sha256()
    with Engine(lib,model.shape,model) as gpu:
        start = clock()
        for i,(_,text,_) in enumerate(items):
            m,n,ids = states(gpu,model,tok,text)
            if i<64:
                require(np.array_equal(m[0],h[i]),"old hidden vectors")
            rows.append(m)
            sizes.append(n)
            record.update(body(ids))
        elapsed = clock()-start
        for i in [0,15,64,245,550,575]:
            require(np.array_equal(rows[i],states(gpu,model,tok,items[i][1])[0]),"repeat")
    a = np.array(rows,dtype="<f8")
    require(np.isfinite(a).all() and a.shape==(576,3,model.shape.d),"features")
    header = dict(key=key,width=model.shape.d,suite=digest(items),tokens=record.hexdigest(),
                  hidden=sha256(a.tobytes()).hexdigest(),elapsed=elapsed,
                  spans=[[min(v),max(v),sum(v)] for v in zip(*sizes,strict=True)])
    dest = Path(out)
    dest.mkdir(mode=0o700)
    np.save(dest/"frozen.npy",a,allow_pickle=False)
    (dest/"info.json").write_bytes(body(header)+b"\n")
    return header


if __name__=="__main__":
    print(body(collect(*sys.argv[1:])).decode())
