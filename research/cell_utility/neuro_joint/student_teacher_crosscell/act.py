"""Commit visible matrices and decisions before the separate evaluator chooses any latent intent."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from . import train,generator as gen,policy
from ..student_teacher_headstep import run as old

u=train.u
check=u.check
METHODS=tuple(f"{source}/{kind}" for source in u.CONFIG for kind in u.RANKINGS)+policy.BASIC
FILES=("generator.py","policy.py","act.py","judge.py","score.py","test_panel.py",
       "models.json","verified.json","../student_teacher_headminimum/branch.json")


def files():
    return {name:sha256((u.HERE/name).read_bytes()).hexdigest() for name in FILES}


def setup():
    raw=(u.HERE/"models.json").read_bytes()
    models=json.loads(raw)
    audit=json.loads((u.HERE/"verified.json").read_bytes())
    check(models["files"]==train.files() and audit["models"]==sha256(raw).hexdigest())
    policies=[]
    for key in u.CONFIG:
        record=models["models"][key]
        w=np.array(record["full"],np.int64)
        panel=np.array(record["heldout"],np.int64)
        policies.append(u.choose(w,panel))
    rules=np.array([old.direction(mode) for mode in ("prefix","scope")],np.int64)
    return np.array(policies,np.int64),rules


def seed(dry):
    if dry:
        return bytes(32)
    text=(u.HERE/"seed.txt").read_text()
    key=bytes.fromhex(text)
    check(len(key)==32 and key.hex()+"\n"==text and any(key))
    return key


def produce(key,n):
    check(len(key)==32 and n in (16,gen.N))
    weights,rules=setup()
    summaries={}
    outputs={}
    for name in gen.SERVICES:
        x=np.empty((n,2,7,85),np.uint8)
        actions=np.empty((n,2,len(METHODS)),np.uint8)
        calls=[0,0]
        for j in range(n):
            case=gen.request(key,name,j)
            for k,text in enumerate(case.requests()):
                service=gen.Reader(case,text)
                matrix,attribute,expert=policy.observe(service,text)
                check(service.listed and service.cursor==3)
                check(0<=matrix.min() and matrix.max()<=4)
                calls[0]+=1
                calls[1]+=service.cursor
                x[j,k]=matrix
                actions[j,k]=policy.predict(matrix,weights,rules,attribute,expert)
        check(actions.max()<7)
        summaries[name]=dict(queries=calls,matrix=sha256(x.tobytes()).hexdigest(),
                       choices=sha256(actions.tobytes()).hexdigest(),count=actions.size)
        outputs[name]=(x,actions)
    record=dict(files=files(),models=train.files(),services=gen.SERVICES,methods=METHODS,
        variants=["canonical","substitution"],units=n,seed=sha256(key).hexdigest(),runs=summaries)
    # Match JSON wire types in the in-process replay too.
    return json.loads(json.dumps(record)),outputs


def run(dry):
    stamp=u.now()
    record,_=produce(seed(dry),16 if dry else gen.N)
    return record,dict(total=u.elapsed(stamp))


if __name__=="__main__":
    check(len(sys.argv) in (2,3) and (len(sys.argv)==2 or sys.argv[2]=="--dry"))
    u.m.p.emit(*run(len(sys.argv)==3),Path(sys.argv[1]))
