"""An independent read of previously learned heads at four native Cell participants."""
from base64 import b64encode
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
from struct import pack
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

from four_worker import VIEWS,eligible,one_window,validate
from native_life import exact,need,packet

CATALOG = "5fbf6355c057609ca86be943c0264f77606d6f2765c7d65e4e4a86bff3cfc099"


def readout(p,mode,base,binary,node,tool,root,part):
    saved = base["panels"][mode]["cells"][tool]
    need(saved["tool"]==tool and len(saved["panels"])==7,"checkpoints")
    g,head,prior = saved["panels"][3][:3]
    template = p["base"]
    keep = eligible(template["words"],template["train"][mode],tool,4)
    weights = exact(keep)
    tag = f"books-{mode}-{node}-{'ABCD'[tool]}"
    session = dict(domain=tag,round=201+part,generation=g,prior=prior,w=weights,n=512)
    with TemporaryDirectory(dir=root) as temp:
        scores,current,meta = one_window(binary,Path(temp),session,p["queries"][part*512:(part+1)*512],head,lambda:keep)
    need(weights==current and meta[:3]==[g,head,prior] and not meta[-1],"read only")
    return dict(tool=tool,receipt=meta,scores=scores)



def moment(words,pairs):
    # Each column is from this view only. No evaluation labels.
    data = [(w,s or q) for w,(s,q) in zip(words[:64],pairs,strict=True) if s or q]
    n = len(data)
    v = [sum(y>>k&1 for x,y in data) for k in VIEWS]
    matrix = []
    for j in range(64):
        vals = [y for x,y in data if (x>>j)&1]
        matrix.append([n*sum(y>>k&1 for y in vals)-len(vals)*v[k] for k in VIEWS])
    gram = [sum(z[k]*z[l] for z in matrix) for k in VIEWS for l in range(k,4)]
    return gram


def four_runs(p,mode,base,binary,node,tool,root):
    phases,all_scores = [],[]
    for part in range(4):
        result = readout(p,mode,base,binary,node,tool,root,part)
        phases.append(result["receipt"])
        all_scores.extend(result["scores"])
    return dict(tool=tool,panels=phases,scores=b64encode(pack("<2048i",*all_scores)).decode())


def launch(binary,inpath,root,base_path):
    raw = inpath.read_bytes()
    p = json.loads(raw)
    base = json.loads(base_path.read_bytes())
    validate(p["base"])
    i = p["view"]
    canonical = json.dumps(p["base"],sort_keys=True,separators=(",",":")).encode()+b"\n"
    need(set(p)=={"view","catalog","queries","base"} and p["catalog"]==CATALOG and
         base["view"]==i==p["base"]["view"] and sha256(canonical).hexdigest()==base["input"],"root")
    need(len(p["queries"])==2048 and all(type(x) is int and x&1 and 0<x<2**(1+len(range(i,245,4)))
         for x in p["queries"]),"payload")
    need(sha256(binary.read_bytes()).hexdigest()==base["executable"],"program")
    result = dict(view=i,input=sha256(raw).hexdigest(),panels={})
    with ThreadPoolExecutor(max_workers=4) as pool:
        for mode in ("script","single"):
            start = clock()
            pending = [pool.submit(four_runs,p,mode,base,binary,i,j,root) for j in VIEWS]
            cells = [u.result() for u in pending]
            result["panels"][mode] = dict(cells=cells,ns=clock()-start,
                                     gram=moment(p['base']['words'],p['base']['train'][mode]))
    return result


if __name__=="__main__":
    os.umask(0o077)
    exe,source,base,out = map(Path,sys.argv[1:5])
    v = launch(exe.resolve(strict=True),source,base,Path(sys.argv[5]))
    b = packet(v)+b"\n"
    with out.open("xb") as f:
        f.write(b)
    print(len(b),sha256(b).hexdigest())
