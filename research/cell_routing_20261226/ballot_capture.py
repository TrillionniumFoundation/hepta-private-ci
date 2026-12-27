"""Collect eight fixed scores per request on a local, read-only checkpoint. Save integer margins."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

import numpy as np

from ballot_inputs import SYSTEM,UNITS,confirm,digest,inputs,message,triples
from open_decoder import Engine,body,distance,reference,require
from open_source import Checkpoint


def prompts(bank,queries):
    from jinja2.sandbox import ImmutableSandboxedEnvironment
    template = json.loads((bank.root/"tokenizer_config.json").read_bytes())["chat_template"]
    env = ImmutableSandboxedEnvironment(trim_blocks=True,lstrip_blocks=True)
    fmt = env.from_string(template)
    tokens = []
    record = sha256()
    for i,a,side,user in triples(queries):
        t = message(bank.key,user)
        official = fmt.render(messages=[dict(role="system",content=SYSTEM),dict(role="user",content=user)],
                              add_generation_prompt=True,enable_thinking=False)
        require(t==official,"template")
        ids = bank.encode(t)
        require(0<len(ids)<=512,"token count")
        tokens.append(ids)
        record.update(body(ids))
    return tokens,record.hexdigest()


def observe(bank,engine,tokens,indices):
    # Only two readout logits are needed. Keep the final reduction in float64.
    readout = bank.unpack(bank.output[indices]).astype(np.float64)
    val = readout[0]-readout[1]
    def measure(h):
        raw = float(val@h[-1])
        require(np.isfinite(raw) and abs(raw)<2**16,"margin")
        return raw
    probes = []
    for j in (8,9,8*65+6,8*65+7):
        x = bank.embeds(tokens[j])
        h = engine.prefill(x).copy()
        ref = reference(bank.shape,bank,x)
        diff = distance(h,ref)
        gap = abs(measure(h)-measure(ref))
        require(diff<.001 and gap<.01 and (measure(h)>0)==(measure(ref)>0),"CPU polarity")
        require(np.array_equal(h,engine.prefill(x)),"repeat")
        probes.append([j,len(x),diff,gap])
    rows = []
    ns = []
    for j,ids in enumerate(tokens):
        start = clock()
        h = engine.prefill(bank.embeds(ids))
        raw = measure(h)
        rows.append(round(UNITS*raw))
        ns.append(clock()-start)
        if (j+1)%256==0:
            print("positions",j+1,flush=True)
    for j in (0,1,len(tokens)//2,len(tokens)-1):
        require(round(UNITS*measure(engine.prefill(bank.embeds(tokens[j]))))==rows[j],"retry")
    return np.array(rows,dtype=np.int64).reshape(-1,4,2).tolist(),probes,ns


def capture(key,folder,lib,destination):
    lock = confirm()
    bank = Checkpoint(folder,key)
    answer = [bank.encode(x) for x in ("Yes","No")]
    require(all(len(v)==1 for v in answer) and answer[0]!=answer[1],"binary readout")
    ids = [v[0] for v in answer]
    tokens,tok = prompts(bank,inputs())
    with Engine(lib,bank.shape,bank) as engine:
        values,checks,ns = observe(bank,engine,tokens,ids)
    require(len(values)==143 and len(ns)==1144,"observations")
    info = dict(key=key,manifest=lock,answers=ids,ids=tok,checks=checks,
                tokens=sum(map(len,tokens)),positions=len(tokens),trace=digest(values),
                ns=[sum(ns),sum(ns[::2]),sum(ns[1::2])])
    payload = body(dict(profile=info,scores=values))+b"\n"
    with Path(destination).open("xb") as f:
        f.write(payload)
    print(body(info).decode(),flush=True)
    print(len(payload),sha256(payload).hexdigest(),flush=True)


if __name__=="__main__":
    capture(*sys.argv[1:])
