"""At the first proposed reminder, record what the receiver may already see."""
from hashlib import sha256
from struct import pack,unpack
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import json
import sys

from .adjacent import originals,read_model,start,execute,locked,seal
from .bridge import prepare
from .commit import elapsed
from .native import inventory
from .routes import CASES,HERE,encode,valid

SCHEMES=("Z","Z+first","Z+at","Z+past","Z+oracle","Z+id","Z+id+past",
         "occurrence","id","past")
TABLES=SCHEMES[:4]


def aliases(ordinal,keys,at,idx,occurrence):
    valid(0<=at<len(keys) and 0<=ordinal<256)
    prefix=keys[:at+1]
    return ((ordinal,),(ordinal,keys[0]),(ordinal,keys[at]),
            (ordinal,*prefix),(ordinal,at,*keys),(ordinal,idx),
            (ordinal,idx,*prefix),(occurrence,),(idx,),prefix)


def online(keys,actions):
    valid(len(keys)==len(actions)*2)
    at=actions.find(b"\x01")
    if at<0:
        return None
    lawful=keys[:2*(at+1)]
    return unpack("<"+"H"*(at+1),lawful)


def history(archive,case,model):
    heads,_=read_model(model["packet"],case)
    base=originals(CASES[case][0],len(archive))
    for i,order in enumerate(base):
        groups=[archive[j] for j in order]
        stream=prepare(groups)
        side,wait=start(stream,case)
        valid(model["sides"][i]==side)
        blocks,usage=execute(stream,heads[side])
        yield i,order,stream,side,wait,blocks,usage


def anchor(source,i,order,stream,side,wait,blocks,usage,model):
    seal(source,i,0,order,model["packet"],side,wait,blocks,usage)
    eligible=0
    for (_,keys,_),(_,_,answers) in zip(stream,blocks,strict=True):
        if answers:
            prefix=online(keys,answers)
            if prefix:
                eligible+=1
                source.update(pack("<H",len(prefix)))
                source.update(pack("<"+"H"*len(prefix),*prefix))
            else:
                source.update(pack("<H",0))
        else:
            source.update(pack("<H",0))
    return eligible


def scenario():
    raw=(HERE/"adjacent_heads.json").read_bytes()
    book=json.loads(raw)
    valid(book["files"]==locked())
    return sha256(raw).hexdigest(),book["cases"]


def build(repo):
    digest,models=scenario()
    archive=inventory(repo)
    rows={}
    for case,model in models.items():
        state=sha256()
        counts=[anchor(state,*entry,model) for entry in history(archive[CASES[case][0]],case,model)]
        rows[case]=[state.hexdigest(),len(counts),sum(counts)]
    return dict(source=digest,orders=rows)


if __name__=="__main__":
    start_time,cpu=perf_counter_ns(),process_time_ns()
    out=build(Path(sys.argv[1]))
    for suffix,body in (("",out),("_time",elapsed(start_time,cpu))):
        with (Path(sys.argv[2])/("defer_actions"+suffix+".json")).open("xb") as f:
            f.write(encode(body))
