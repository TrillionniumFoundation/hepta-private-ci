"""Independent integer rebuild from the string generator. No numerical solver or training calls."""
from base64 import b64encode
from collections import defaultdict
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns
import zlib

import numpy as np

from ..student_teacher_crosslaw import exact as source

HERE=Path(__file__).parent
CHECK=("flags","agree","partition","ordered","matrix")
ALG=("safe","strict","common")


def check(v):
    if not v:
        raise AssertionError("incorrect guard")


def order(data):
    aggregate={}
    den=data["common_denominator"]
    for j,gen in enumerate((source.appointments,source.library)):
        tables,meta=source.integrate(gen)
        rate=den//meta["weight"]
        check(rate*meta["weight"]==den)
        for k,rows in enumerate(tables):
            for key,(weights,default) in rows.items():
                if key not in aggregate:
                    aggregate[key]=[default,[[0]*8 for _ in range(4)]]
                check(default==aggregate[key][0])
                aggregate[key][1][j*2+k]=[x*rate for x in weights]
    check(len(aggregate)==data["matrix_count"])
    data_rows=sorted(aggregate.items())
    total=[sum(probs[s][act] for _,(act,probs) in data_rows) for s in range(4)]
    check(total==data["baseline"])
    return data_rows


def observations(raw,votes):
    c=(raw[16]!=0)+2*raw[3]
    agreement=sum((votes[i+1]==votes[0])<<i for i in range(8))
    unique=list(dict.fromkeys(votes))
    def packed(code):
        total=c*8**9+sum(j*8**(8-i) for i,j in enumerate(code))
        return total.to_bytes(4,"little")
    return bytes([c]),bytes([c,agreement]),packed([unique.index(i) for i in votes]),packed(votes),raw


def winner(changes,volume,method):
    options=[]
    for k in range(9):
        margins=[F(counts[k],qty) for counts,qty in zip(changes,volume,strict=True) if qty]
        worst=min(margins)
        if k and ((method=="safe" and worst<0) or (method=="strict" and worst<=0)):
            continue
        options.append((worst if method=="strict" else 0,sum(row[k] for row in changes),-k,worst))
    _,_,neg,lower=max(options)
    return -neg,lower


def verify(level,family,rows,meta):
    check(len(family)==meta["codes"])
    total=[0]*4
    details={name:[] for name in ALG}
    for symbol,lst in family.items():
        pool=[[0]*9 for _ in range(4)]
        volume=[0]*4
        for i,ideas in lst:
            _,(_,weight)=rows[i]
            for s,bins in enumerate(weight):
                volume[s]+=sum(bins)
                for j,action in enumerate(ideas):
                    pool[s][j]+=bins[action]-bins[ideas[0]]
        for s,v in enumerate(pool):
            total[s]+=max(v)
        for name in ALG:
            picked,minimum=winner(pool,volume,name)
            if picked:
                details[name].append((symbol,picked,minimum))
    check(total==meta["fully_labeled"])
    out={}
    for method,entries in details.items():
        bill=meta["methods"][method]
        check(len(entries)==bill["changed_codes"])
        frame=bytearray(b"AG01"+bytes([level,ALG.index(method)])+len(entries).to_bytes(4,"little"))
        gained=lost=0
        gains=[0]*4
        switches=[0]*4
        counterexample=None
        floor=None
        for symbol,picked,minimum in sorted(entries):
            if floor is None or minimum<=floor:
                floor=minimum
            frame.extend(symbol)
            frame.append(picked)
            for i,ideas in family[symbol]:
                if ideas[picked]==ideas[0]:
                    continue
                raw,(default,weight)=rows[i]
                check(default==ideas[0])
                for s,row in enumerate(weight):
                    yes=row[ideas[picked]]
                    no=row[default]
                    gains[s]+=yes-no
                    gained+=yes
                    lost+=no
                    switches[s]+=sum(row)
                    if no and counterexample is None:
                        # A conditional law concentrated on this supported outcome would reverse the sign.
                        counterexample=dict(code=sha256(symbol).hexdigest(),matrix=sha256(raw).hexdigest(),
                                            endpoint=s,occurrence_weight=no,chosen=ideas[picked],truth=default)
        check(gains==bill["gain"] and switches==bill["switch"] and
              (gained,lost)==(bill["gained_mass"],bill["lost_mass"]))
        check((str(floor) if floor is not None else None)==bill["minimum"])
        check(len(frame)==bill["bytes"] and sha256(frame).hexdigest()==bill["digest"])
        if entries:
            # Multiple keys may attain the smallest margin.
            check(any(sha256(k).hexdigest()==bill["witness"] and margin==floor for k,_,margin in entries))
        out[method]=dict(frame=bytes(frame),counterexample=counterexample)
    return out


def run():
    cpu,wall=process_time_ns(),perf_counter_ns()
    source_bytes=(HERE/"models.json").read_bytes()
    data=json.loads(source_bytes)
    for key,digest in data["files"].items():
        check(sha256((HERE/key).read_bytes()).hexdigest()==digest)
    archive=json.loads((HERE.parent/"student_teacher_crossmix"/"models.json").read_bytes())["models"]
    rows=order(data)
    x=np.array([list(raw) for raw,_ in rows],np.int64).reshape(-1,7,85)
    anchor={}
    examples={}
    count=0
    for tag in map("".join,product("012",repeat=3)):
        start=data["placement"][tag]
        heads=archive[tag]["full"]
        packet=np.array(heads,dtype="<i4").tobytes()
        check(sha256(packet).hexdigest()==start["heads"])
        raw=x@np.array(heads,np.int64).T
        scores=[raw[:,:,0]]+[sum(raw[:,:,j+1] for j in range(3) if (k>>j)&1) for k in range(1,8)]
        votes=np.stack(scores,axis=2).argmax(axis=1)
        depth=5 if tag=="012" else 4
        by=[defaultdict(list) for _ in range(depth)]
        for i,(word,(default,_)) in enumerate(rows):
            actions=[default,*map(int,votes[i])]
            for j,code in enumerate(observations(word,actions)[:depth]):
                by[j][code].append((i,actions))
        for j,part in enumerate(by):
            notes=verify(j,part,rows,start["table"][CHECK[j]])
            count+=len(notes)
            if tag=="012":
                anchor[CHECK[j]]={k:b64encode(zlib.compress(v["frame"],9)).decode() for k,v in notes.items()}
                examples[CHECK[j]]={k:v["counterexample"] for k,v in notes.items()}
    check(count==327)
    result=dict(models=sha256(source_bytes).hexdigest(),verified=count,tag="012",
                zlib_b64=anchor,adverse=examples)
    return result,dict(total=[process_time_ns()-cpu,perf_counter_ns()-wall])


if __name__=="__main__":
    check(len(sys.argv)==2)
    cold,clock=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(clock,sort_keys=True,indent=2),file=f)
    print(json.dumps(cold,sort_keys=True,indent=2))
