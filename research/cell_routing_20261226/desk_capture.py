"""Collect five frozen readout scores for each current observation without seeing a route."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from bias_device import Biased,host
from bias_model import PIN as M_PIN,Third
from open_decoder import BASE,Engine,body,distance,reference,require
from open_source import Checkpoint,file_digest
from desk_panel import LETTERS,SYSTEM,TEACHERS,UNITS,digest,prompt,prompts,stamp


def encode(bank):
    from jinja2.sandbox import ImmutableSandboxedEnvironment
    config = json.loads((bank.root/"tokenizer_config.json").read_bytes())
    env = ImmutableSandboxedEnvironment(trim_blocks=True,lstrip_blocks=True)
    fmt = env.from_string(config["chat_template"])
    positions,record = [],sha256()
    for request in prompts():
        messages = [dict(role="system",content=SYSTEM),dict(role="user",content=request)]
        text = prompt(bank.key,request)
        require(text==fmt.render(messages=messages,add_generation_prompt=True,enable_thinking=False),
                "template")
        ids = bank.encode(text)
        require(0<len(ids)<=512,"window")
        record.update(body(ids))
        positions.append(ids)
    five = [bank.encode(a) for a in LETTERS]
    require(len(positions)==480 and all(len(z)==1 for z in five) and len({z[0] for z in five})==5,"token support")
    return positions,[v[0] for v in five],record.hexdigest()


def score(bank,engine,seq,w):
    v = w@engine.prefill(bank.embeds(seq))[-1]
    require(v.shape==(5,) and np.isfinite(v).all() and np.max(np.abs(v))<16384,"finite scores")
    fixed = [round(UNITS*float(t)) for t in v-v[0]]
    require(np.argmax(v)==np.argmax(fixed),"quantization near tie")
    return fixed


def load_bank(key,folder):
    require(key in TEACHERS,"model")
    if key=="m":
        return Third(folder),Biased,host,M_PIN
    return Checkpoint(folder,key),Engine,reference,file_digest(BASE/"open_weights.json")


def run(key,folder,lib,out):
    lock = stamp()
    bank,device,cpu,pin = load_bank(key,folder)
    pos,ids,token_hash = encode(bank)
    w = bank.unpack(bank.output[ids]).astype(np.float64)
    checks = []
    with device(lib,bank.shape,bank) as engine:
        for i in (0,43,213,240,421,479):
            x = bank.embeds(pos[i])
            a = engine.prefill(x)
            b = cpu(bank.shape,bank,x)
            d = distance(a,b)
            gap = float(np.max(np.abs(w@a[-1]-w@b[-1])))
            require(d<.001 and gap<.01 and np.argmax(w@a[-1])==np.argmax(w@b[-1]),"CPU comparison")
            require(np.array_equal(a,engine.prefill(x)),"repeat")
            checks.append([i,len(x),d,gap])
        start = perf_counter_ns()
        values = [score(bank,engine,x,w) for x in pos]
        dt = perf_counter_ns()-start
        for i in range(0,len(pos),31):
            require(values[i]==score(bank,engine,pos[i],w),"deterministic")
    profile = dict(key=key,source=pin,catalog=lock,readout=ids,tokens=sum(map(len,pos)),
                   token_hash=token_hash,checks=checks,ns=dt,actions=digest(values))
    payload = body(dict(profile=profile,values=values))+b"\n"
    with Path(out).open("xb") as f:
        f.write(payload)
    print(body(profile).decode(),flush=True)
    print(len(payload),sha256(payload).hexdigest(),flush=True)


if __name__=="__main__":
    run(*sys.argv[1:])
