"""Parse observable words without generator tags. Preserve the old projection exactly."""
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from ..student_teacher_crosslaw import exact as old

HERE=Path(__file__).parent
CELL=HERE.parent/"student_teacher_crossmix"
check=old.check
FEATURES=("pending","delivered","status","plural","union","except")
SLICES=("equipment","equipment_changed","library","library_changed","equal")


def semantics(text):
    group=set(text.split())
    p=int(bool(group&{"cancel","release"}))
    d=int(bool(group&{"return","finish"}))
    check(not p*d)
    many=int(bool(group&{"all","every","both","duo"}))
    return p+2*d,many,int("or" in group),int("except" in group)


def predicates(atom):
    status,many,either,excluded=atom
    return int(status==1),int(status==2),int(status!=0),many,either,excluded


def bits(atoms):
    return {name:sum(predicates(atom)[j]<<k for k,atom in enumerate(atoms))
            for j,name in enumerate(FEATURES)}


def material():
    audit=json.loads((CELL/"audit.json").read_bytes())["counts"]
    cells={}
    names=set()
    grammar=[]
    total=max(v["summary"]["mass"] for v in audit.values())
    for side,(service,generate) in enumerate(zip(("equipment","library"),
                                                (old.appointments,old.library),strict=True)):
        summary=audit[service]["summary"]
        unit=total//summary["mass"]
        check(unit*summary["mass"]==total)
        grammar.extend([summary["grammar"]*unit]*2)
        for case,n in generate():
            target=old.judge.outcomes(case)
            amount=unit*60*n//len(target)
            check(amount*len(target)==unit*60*n)
            for j,text in enumerate(case.requests()):
                flags,marks,fields,_=old.scan(case,text)
                raw,default=old.encode(flags,marks,fields)
                atom=semantics(text)
                names.add(atom)
                if raw not in cells:
                    cells[raw]=(default,{})
                check(default==cells[raw][0])
                weight=cells[raw][1].setdefault((side*2+j,atom),[0]*8)
                for label in target:
                    weight[label]+=amount
    atoms=sorted(names)
    check(1<=len(atoms)<=12)
    keys=sorted(cells)
    masses=np.zeros((len(atoms),len(keys),4,8),np.int64)
    defaults=[]
    for i,raw in enumerate(keys):
        act,point=cells[raw]
        defaults.append(act)
        for (j,atom),row in point.items():
            masses[atoms.index(atom),i,j]=row
    check((masses.sum(axis=(0,1,3))==total).all())
    # Collapse the extra field. Require identical 85-column observations and target weights.
    values=masses.sum(axis=0)
    for j,service in enumerate(("equipment","equipment","library","library")):
        expected=audit[service]["variants"][j%2]["digest"]
        unit=total//audit[service]["summary"]["mass"]
        digest=sha256()
        for raw,default,row in zip(keys,defaults,values[:,j],strict=True):
            if row.sum():
                check(not (row%unit).any())
                digest.update(raw)
                digest.update(np.array([*(row//unit),default],dtype="<i8").tobytes())
        check(expected==digest.hexdigest())
    return atoms,keys,masses,defaults,total,[*grammar,sum(grammar)]


def ceiling(masses):
    # Each subset contributes independently once a symbol has identified it.
    width=len(masses)
    table=[[0]*5 for _ in range(1<<width)]
    for mask in range(1,1<<width):
        ix=[j for j in range(width) if mask&(1<<j)]
        grouped=masses[ix,:,:,:7].sum(axis=0)
        table[mask]=list(map(int,grouped.max(axis=2).sum(axis=0)))+[int(grouped.sum(axis=1).max(axis=1).sum())]
    return table


def witness(keys,weights,side):
    a=weights.sum(axis=2) if side==4 else weights[:,:,side]
    gap=a[:,:,:7].max(axis=2).sum(axis=0)-a[:,:,:7].sum(axis=0).max(axis=1)
    index=int(np.argmax(gap))
    if not gap[index]:
        return None
    active={k:row.tolist() for k,row in enumerate(a[:,index]) if row.sum()}
    check(not any(all(label[j]==max(label[:7]) for label in active.values()) for j in range(7)))
    return dict(matrix=sha256(keys[index]).hexdigest(),atoms=active,
                loss=int(gap[index]),sets=[np.flatnonzero(np.array(v[:7])==max(v[:7])).tolist()
                                           for v in active.values()])
