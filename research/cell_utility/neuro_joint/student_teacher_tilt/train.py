"""Two fixed blocks of hidden panels generated after locking the policy and constants."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import mean as h

e,r,x,np,check,HERE = h.e,h.c.r,h.x,h.np,h.check,h.HERE
u,g,p,b,k,m = r.u,r.g,r.p,r.b,r.k,r.m
CATEGORY = r.t.HIDDEN
BLOCK = 3072
PANEL_COUNT = 2*BLOCK
FILES = ("constants.json","certificate.py","mean.py","test_mean.py","train.py","evaluate.py",
         "test_train.py","../student_teacher_exchange/train.py",
         "../student_teacher_exchange/evaluate.py","../student_teacher_exchange/selection.json",
         "../student_teacher_exchange/seed.txt","../student_teacher_exchange/projection.json")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def seed():
    raw = (HERE/"seed.txt").read_bytes()
    x.source.b.d.t.parse(raw)
    data = bytes.fromhex(raw.decode().strip())
    value = int.from_bytes(data,"little")
    check(len(data)==32 and value!=g.seed()[0])
    return value,x.digest(raw)


def position(number,j):
    check(0<=j<PANEL_COUNT and 0<=number<1<<256)
    index = j%BLOCK
    check(index<g.PANEL[CATEGORY])
    return number+((1+j//BLOCK)<<256),index


def profiles(number,j):
    value,index = position(number,j)
    return g.profiles(value,CATEGORY,index)


def run(target):
    files = identity()
    start = x.source.timestamp()
    number,commit = seed()
    h.load()
    prior = json.loads((r.HERE/"selection.json").read_bytes())
    projection,previous,(earlier,_,(_,structure,_)) = r.sources()
    check(prior["files"]==r.identity() and prior["columns"]==list(u.METHODS+u.MODES))
    law = g.tables(projection)
    check(x.digest(law[1].astype("<u8").tobytes())==projection["cumulative"])
    noted = x.source.timestamp()
    times,costs = {},{}
    observed,choices = sha256(),sha256()
    u.relative.cache_clear()
    with g.library() as (draw,cc),u.a.library() as (compute,response_cc),k.library() as (fn,prior_cc),b.c.library() as (dll,risk_cc):
        check(cc==projection["compiler"] and response_cc==previous["compiler"])
        check(prior_cc==structure["compiler"] and risk_cc==earlier["compiler"])
        check(g.endpoints(draw,law)==projection["endpoints"])
        times["build"] = p.interval(noted)
        table,metadata,times["prepare"] = b.prepare(dll,compute,earlier)
        check(metadata==previous["profiles"])
        noted = x.source.timestamp()
        for j in range(PANEL_COUNT):
            value,index = position(number,j)
            codes,record,phases = r.panel(draw,law,value,CATEGORY,index,table,fn)
            observed.update(codes.tobytes())
            body = record.tobytes()
            target.write(body)
            choices.update(body)
            for key,clock in phases.items():
                costs.setdefault(key,Counter()).update(clock)
            if (j+1)%256==0:
                print(j+1,PANEL_COUNT,round(p.interval(noted)["wall"]/1e9,2),file=sys.stderr,flush=True)
        info = u.relative.cache_info()
        times.update(total=p.interval(noted),phases=costs,cache_rows=info.currsize,
                     cache_hits=info.hits,cache_bytes=info.currsize*96*np.dtype(k.F).itemsize)
    check(files==identity() and seed()[1]==commit)
    times["all"] = p.interval(start)
    return dict(files=files,seed=commit,projection=projection["cumulative"],numpy=np.__version__,
                columns=(*u.METHODS,*u.MODES),panels=PANEL_COUNT,devices=PANEL_COUNT*m.P,
                events=PANEL_COUNT*m.P*m.N,observations=observed.hexdigest(),
                choices=choices.hexdigest(),bytes=PANEL_COUNT*r.PANEL_BYTES),times


if __name__=="__main__":
    with Path(sys.argv[2]).open("xb") as stream:
        result,clock = run(stream)
    with Path(sys.argv[1]).open("x") as output:
        print(json.dumps(clock,indent=2,sort_keys=True),file=output)
    print(json.dumps(result,indent=2,sort_keys=True))
