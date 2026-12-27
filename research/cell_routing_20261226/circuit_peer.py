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

CATALOG = "0a8d4a410d69bb57dd7b80c4de55084be07e47a2a5a742e2e132e408e655928c"


def readout(p,mode,base,binary,node,tool,root):
    saved = base["panels"][mode]["cells"][tool]
    need(saved["tool"]==tool and len(saved["panels"])==7,"checkpoints")
    g,head,prior = saved["panels"][3][:3]
    template = p["base"]
    keep = eligible(template["words"],template["train"][mode],tool,4)
    weights = exact(keep)
    tag = f"books-{mode}-{node}-{'ABCD'[tool]}"
    session = dict(domain=tag,round=105,generation=g,prior=prior,w=weights,n=512)
    with TemporaryDirectory(dir=root) as temp:
        scores,current,meta = one_window(binary,Path(temp),session,p["queries"],head,lambda:keep)
    need(weights==current and meta[:3]==[g,head,prior] and not meta[-1],"read only")
    return dict(tool=tool,receipt=meta,scores=b64encode(pack("<512i",*scores)).decode())


def launch(binary,inpath,root,base_path):
    raw = inpath.read_bytes()
    p = json.loads(raw)
    base = json.loads(base_path.read_bytes())
    validate(p["base"])
    i = p["view"]
    canonical = json.dumps(p["base"],sort_keys=True,separators=(",",":")).encode()+b"\n"
    need(set(p)=={"view","catalog","queries","base"} and p["catalog"]==CATALOG and
         base["view"]==i==p["base"]["view"] and sha256(canonical).hexdigest()==base["input"],"root")
    need(len(p["queries"])==512 and all(type(x) is int and x&1 and 0<x<2**(1+len(range(i,245,4)))
         for x in p["queries"]),"payload")
    need(sha256(binary.read_bytes()).hexdigest()==base["executable"],"program")
    result = dict(view=i,input=sha256(raw).hexdigest(),panels={})
    with ThreadPoolExecutor(max_workers=4) as pool:
        for mode in ("script","single"):
            start = clock()
            pending = [pool.submit(readout,p,mode,base,binary,i,j,root) for j in VIEWS]
            cells = [u.result() for u in pending]
            result["panels"][mode] = dict(cells=cells,ns=clock()-start)
    return result


if __name__=="__main__":
    os.umask(0o077)
    exe,source,base,out = map(Path,sys.argv[1:5])
    v = launch(exe.resolve(strict=True),source,base,Path(sys.argv[5]))
    b = packet(v)+b"\n"
    with out.open("xb") as f:
        f.write(b)
    print(len(b),sha256(b).hexdigest())
