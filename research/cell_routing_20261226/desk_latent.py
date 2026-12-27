"""Extract train-anchor inner products, retaining no raw hidden row on disk."""
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns as clock
import base64
import json
import sys
import zlib

import numpy as np

from desk_capture import load_bank
from desk_languages import INSTRUCTION,TEXT,render,stamp
from desk_panel import LETTERS,body,digest,require
from open_decoder import distance


def sequences(bank):
    from jinja2.sandbox import ImmutableSandboxedEnvironment
    config = json.loads((bank.root/"tokenizer_config.json").read_bytes())
    fmt = ImmutableSandboxedEnvironment(trim_blocks=True,lstrip_blocks=True).from_string(config["chat_template"])
    raw,chat = [],[]
    for s in TEXT:
        value = render(bank.key,s)
        messages = [dict(role="system",content=INSTRUCTION),dict(role="user",content=s)]
        require(value==fmt.render(messages=messages,add_generation_prompt=True,enable_thinking=False),
                "rendered instructions")
        raw.append(bank.encode(s))
        chat.append(bank.encode(value))
    require(all(0<len(t)<=512 for t in raw+chat),"tokens")
    labels = [bank.encode(c) for c in LETTERS]
    require(all(len(x)==1 for x in labels) and len({t[0] for t in labels})==5,"vocabulary")
    return [raw,chat],[x[0] for x in labels]


def pack(a):
    v = a-a[:30].mean(axis=0)
    norms = np.linalg.norm(v,axis=1)
    z = 4*v/np.where(norms>0,norms,1)[:,None]
    k = z@z[:30].T
    # Use one value per symmetric pair even when BLAS paths differ.
    k[:30] = (k[:30]+k[:30].T)*.5
    require(k.shape==(120,30) and np.isfinite(k).all() and abs(k).max()<16.0000001,"products")
    raw = np.asarray(k,dtype="<f8").tobytes()
    return dict(count=int(np.sum(norms==0)),hash=sha256(raw).hexdigest(),width=a.shape[1],
                matrix=base64.b64encode(zlib.compress(raw,9)).decode())


def study(key,folder,lib,dest):
    code = stamp()
    bank,device,cpu,pin = load_bank(key,folder)
    seq,ids = sequences(bank)
    w = bank.unpack(bank.output[ids]).astype(np.float64)
    with device(lib,bank.shape,bank) as engine:
        for setting,queries in enumerate(seq):
            samples = []
            for j in (0,29,56,70,103,119):
                x = bank.embeds(queries[j])
                out = engine.prefill(x)
                baseline = cpu(bank.shape,bank,x)
                d = distance(out,baseline)
                require(d<.001 and np.array_equal(out,engine.prefill(x)),"prefill")
                samples.append([j,len(x),d])
            start = clock()
            values = []
            for ids0 in queries:
                block = engine.prefill(bank.embeds(ids0))
                values.append(block[-1].astype(np.float64) if setting else block.mean(axis=0,dtype=np.float64))
            elapsed = clock()-start
            x = np.stack(values)
            action = "".join(map(str,np.argmax(x@w.T,axis=1))) if setting else None
            tick = clock()
            gram = pack(x)
            price = clock()-tick
            mode = ("raw","chat")[setting]
            profile = dict(key=key,mode=mode,model=pin,program=code,token_pin=digest(queries),
                           checks=samples,tokens=sum(map(len,queries)),ns=elapsed,kernel_ns=price,
                           decisions=action)
            value = body(dict(profile=profile,basis=gram))+b"\n"
            target = Path(dest)/f"desk_{key}_{mode}.json"
            with target.open("xb") as f:
                f.write(value)
            print(target.name,len(value),sha256(value).hexdigest(),flush=True)


if __name__=="__main__":
    study(*sys.argv[1:])
