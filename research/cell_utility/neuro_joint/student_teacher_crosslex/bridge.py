"""Integrate translations by grouping visible rows and functional word roles."""
from collections import Counter,defaultdict
import json
from pathlib import Path

import numpy as np

from ..student_teacher_crosslaw import exact as e
from ..student_teacher_crossguard import guard as g
from . import lex as t

HERE=Path(__file__).parent
check=t.check
METHODS=("attribute","routed","pool","equal")
LAYOUT=("equipment","library")


def staged():
    out={}
    words=t.resolve(t.pack(t.KNOWN,range(4)))
    for name,gen in zip(LAYOUT,(e.appointments,e.library),strict=True):
        mass=defaultdict(Counter)
        phrases=Counter()
        count=grammar=0
        for case,n in gen():
            original,changed=case.requests()
            normalized=t.translate(changed,words)
            check(normalized==original and e.view.r.policy.flags(changed)==(0,0,0))
            # Equality of the entire text, catalog and order implies identical observations.
            # Also check flags, marks and row fields on both sides.
            flags,m,fields,expert=e.scan(case,original)
            revised,marks,items,raw=e.scan(case,normalized)
            check((flags,m,fields,expert)==(revised,marks,items,raw))
            check(e.encode(flags,m,fields)==e.encode(revised,marks,items))
            tokens=original.split()
            pattern=sum(1<<j for j,word in enumerate(t.VOCAB) if word in tokens)
            check(tuple(int(bool(t.apply(pattern,t.ROLES)&(1<<j))) for j in range(3))==flags)
            targets=e.judge.outcomes(case)
            units=n*60//len(targets)
            check(units*len(targets)==60*n)
            for label in targets:
                mass[pattern,m,fields][label]+=units
            phrases[original]+=60*n
            grammar+=units*int(expert in targets)
            count+=1
        out[name]=(mass,phrases,count,grammar)
    return out


def summaries(course):
    source=HERE.parent/"student_teacher_crossmix"/"models.json"
    fixed=json.loads(source.read_bytes())["models"]["012"]
    arms=g.compiled(np.array(fixed["full"],np.int64))
    old=json.loads((HERE.parent/"student_teacher_crosslaw"/"law.json").read_bytes())
    summaries={}
    for name,(rows,phrases,n,grammar) in course.items():
        group=defaultdict(lambda:np.zeros((8,4),np.int64))
        for (pattern,marks,items),labels in rows.items():
            for i in range(8):
                code=tuple((i>>j)&1 for j in range(3))
                raw,attribute=e.encode(code,marks,items)
                x=np.frombuffer(raw,dtype="u1").reshape(7,85)
                acts=(x@arms.T).argmax(axis=0)
                index=fixed["route"][g.signature(x)]
                group[pattern][i]+=np.array([labels[attribute],labels[acts[index]],labels[acts[0]],labels[acts[7]]])
        summaries[name]=group
        prior=old["results"][name]
        check(prior["meta"]["grammar"]==grammar and sum(phrases.values())==prior["meta"]["weight"])
        for j,mapping in enumerate((t.ROLES,(0,0,0,0))):
            measured=score(group,mapping)
            reference=prior["variants"][j]["scores"]
            check(measured==[reference[i] for i in (49,24,25,26)])
    return summaries


def score(data,mapping):
    return sum(group[t.apply(pattern,mapping)] for pattern,group in data.items()).tolist()
