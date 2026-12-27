"""Three native prefill paths. Expose only fixed-point Yes/No margins on public synthetic prompts."""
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
from three_panel import SYSTEM,TEACHERS,UNITS,digest,prompt,prompts,stamp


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
    two = [bank.encode(a) for a in ("Yes","No")]
    require(len(positions)==2816 and all(len(z)==1 for z in two) and two[0]!=two[1],"token support")
    return positions,[v[0] for v in two],record.hexdigest()


def project(bank,machine,cpu,seq,classes):
    readout = bank.unpack(bank.output[classes]).astype(np.float64)
    row = readout[0]-readout[1]
    checks = []
    for i in (0,9,253,255):
        x = bank.embeds(seq[i])
        r = machine.prefill(x)
        u = cpu(bank.shape,bank,x)
        delta = distance(r,u)
        error = float(abs(row@r[-1]-row@u[-1]))
        require(delta<.001 and error<.01 and (row@r[-1]>0)==(row@u[-1]>0),"host check")
        require(np.array_equal(r,machine.prefill(x)),"second run")
        checks.append((i,len(x),delta,error))
    def trial(ids):
        value = float(row@machine.prefill(bank.embeds(ids))[-1])
        require(np.isfinite(value) and abs(value)<65536,"score")
        return round(UNITS*value)
    scores = []
    ns = []
    for i,ids in enumerate(seq):
        tic = perf_counter_ns()
        scores.append(trial(ids))
        ns.append(perf_counter_ns()-tic)
        if (i+1)%512==0:
            print("positions",i+1,flush=True)
    for i in (0,255,256,583,767,768,1441,2001,2815):
        require(scores[i]==trial(seq[i]),"repetition")
    return np.array(scores).reshape(704,4).tolist(),checks,[sum(ns[:256]),sum(ns[256:768]),sum(ns[768:])]


def run(key,folder,lib,out):
    require(key in TEACHERS,"model")
    register = stamp()
    if key=="m":
        bank,device,cpu,pin = Third(folder),Biased,host,M_PIN
    else:
        bank,device,cpu,pin = Checkpoint(folder,key),Engine,reference,file_digest(BASE/"open_weights.json")
    seq,readout,token_pin = encode(bank)
    with device(lib,bank.shape,bank) as engine:
        values,tests,time = project(bank,engine,cpu,seq,readout)
    if key!="m":
        old = json.loads((BASE/("ballot_"+key+".json")).read_bytes())
        require(values[:64]==[[a for a,b in r] for r in old["scores"][1:65]],"exact calibration")
    profile = dict(catalog=register,key=key,source=pin,readout=readout,ids=token_pin,checks=tests,ns=time,
                   positions=len(seq),tokens=sum(map(len,seq)),scores=digest(values))
    payload = body(dict(profile=profile,margins=values))+b"\n"
    with Path(out).open("xb") as f:
        f.write(payload)
    print(body(profile).decode(),flush=True)
    print(len(payload),sha256(payload).hexdigest(),flush=True)


if __name__=="__main__":
    run(*sys.argv[1:])
