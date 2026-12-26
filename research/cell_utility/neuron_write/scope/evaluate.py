"""Evaluate the frozen registrations on all prompts in the chosen blocks."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess

import torch

from ..joint.bank import observe
from ..replay import check,save,timed
from ..semantic.gate import forward
from ..solve import batch,final,need
from .convert import identity
from .gates import MODES
from .registry import controls,words
from .score import POS,KEEP,lookup,qualify,similarity,tally
from .train import HERE,args,train


def held(folder):
    source = "from convert import examples,compact;from pathlib import Path;import sys;" \
             "sys.stdout.buffer.write(compact(examples(Path(sys.argv[1]))))"
    out = subprocess.check_output([os.environ["PYARROW_PYTHON"],"-B","-c",source,str(folder.resolve())],cwd=HERE)
    return json.loads(out),sha256(out).hexdigest()


def examples(bank,external,patterns,table,seed):
    rows = {k:[] for k in POS+KEEP}
    for j,c in enumerate(bank):
        a,b = external[str(c.index)]
        need(len(a)==2 and len(b)==10)
        close,random = controls(patterns,table,c,seed)
        for k,text in zip(POS+KEEP,([c.text],a,b,[close],[random]),strict=True):
            rows[k].extend((s,j) for s in text)
    return rows


def bank_score(net,tok,encoder,enrolled,rows,costs):
    cases,gate,keys,cols = enrolled
    new = torch.tensor([q.new for q in cases])
    old = torch.tensor([q.old for q in cases])
    data = defaultdict(lambda:defaultdict(Counter))
    drift = 0.
    concordant = 0
    def charge(name,fn):
        val,t = timed(fn)
        costs[name] += t["cpu_ms"]
        return val
    for kind,allrows in rows.items():
        for off in range(0,len(allrows),8):
            sample = allrows[off:off+8]
            text = [s for s,j in sample]
            x = charge("tokens",lambda:batch(tok,text))
            need(x["input_ids"].shape[1]<=net.config.max_position_embeddings)
            p = charge("base",lambda:observe(net,x))
            original = p.original
            route = charge("lexical",lambda:[gate.predict(s) for s in text])
            picks = {m:torch.tensor([r[m] for r in route]) for m in MODES}
            picks["minilm"] = charge("minilm",lambda:similarity(encoder(text)@keys.T))
            chosen = picks.pop("strict")
            def compute(idx,w):
                out = original.clone()
                use = idx>=0
                if use.any():
                    out[use] = final(net,p.base[use]+8*w[idx[use]])
                return out
            act = chosen[:,None]==torch.arange(len(cases))
            full = charge("full",lambda:forward(net,x,act,cols["main"]))
            out = {m:(idx,charge(m,lambda:compute(idx,cols["main"]))) for m,idx in picks.items()}
            out.update({m:(chosen,charge(m,lambda:compute(chosen,v))) for m,v in cols.items()})
            out["lookup"] = chosen,charge("lookup",lambda:lookup(original,chosen,new))
            out["base"] = torch.full_like(chosen,-1),original
            cached = out["main"][1]
            drift = max(drift,float((cached-full).abs().max()))
            need(drift<.005 and torch.equal(full.argmax(1),cached.argmax(1)))
            need(torch.equal(full[chosen<0],original[chosen<0]))
            concordant += len(sample)
            out["main"] = chosen,full
            reference = torch.tensor([j for s,j in sample])
            for m,(idx,z) in out.items():
                need(torch.isfinite(z).all())
                data[m][kind].update(tally(z,original,idx,kind,reference,new,old))
    return dict(raw=data,drift=drift,checked=concordant,**qualify(data))


@torch.no_grad()
def run(assets,lock,folder):
    net,base,tok,enc,banks,patterns,table = assets
    ext,digest = held(folder)
    clocks = Counter()
    overall = defaultdict(lambda:defaultdict(Counter))
    sets = defaultdict(set)
    blocks = []
    for i,b in enumerate(banks):
        rows = examples(b[0],ext,patterns,table,lock["seed"])
        for k,v in rows.items():
            sets[k].update(words(t) for t,_ in v)
        report = bank_score(net,tok,enc,b,rows,clocks)
        blocks.append(report)
        for m,row in report["raw"].items():
            for k,values in row.items():
                overall[m][k].update(values)
        check(net,base)
        print("block",i,report["checked"],report["drift"],flush=True)
    positive = set.union(*(sets[k] for k in POS))
    overlaps = {k:len(positive&sets[k]) for k in KEEP}
    unique = {k:len(s) for k,s in sets.items()}
    result = dict(seal=sha256((HERE/"sealed.json").read_bytes()).hexdigest(),examples=digest,
                  blocks=blocks,raw=overall,unique=unique,overlap=overlaps,
                  checked=sum(r["checked"] for r in blocks),restored=True,adoptions=0,**qualify(overall))
    return result,clocks


if __name__=="__main__":
    a,m,r,o = args()
    lock,t,assets = train(a,m,r)
    need(lock==json.loads((HERE/"sealed.json").read_bytes()))
    (result,cost),elapsed = timed(lambda:run(assets,lock,a))
    save(o/"results.json",result)
    save(o/"timing.json",dict(rebuild=t,evaluation=elapsed,cpu_ms=cost))
    print(result["complete"])
