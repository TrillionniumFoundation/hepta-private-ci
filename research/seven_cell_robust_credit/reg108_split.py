"""Evaluation machine. Exact V1 ID matching with C outcomes kept on the evaluator."""
from reg108_obtain import OBJECTS,PRIMARY,EXTRA,obtain
from lineage_source import check,wire,digest
from pathlib import Path
import json,sys


def strict(keys):
    obj=dict(keys)
    check(len(keys)==len(obj))
    return obj


def split():
    ids=json.loads(Path("reg108_ids.json").read_bytes())
    frame=json.loads(Path("reg108_frame.json").read_bytes())
    check(digest(ids)==frame["order"] and len(set(ids))==731)
    expected=set(ids)
    labels=[]
    rows=[]
    folder=Path("archive")
    hashes=obtain(folder)
    for idx,(_,n,h) in enumerate(OBJECTS):
        data=json.loads((folder/h).read_bytes(),object_pairs_hook=strict)
        check(type(data) is dict and all(type(v) is bool for v in data.values()))
        row="".join(("1" if data[i] else "0") if i in data else "-" for i in ids)
        labels.append(row)
        matched=sum(y!="-" for y in row)
        check(matched==len(expected.intersection(data)))
        rows.append([len(data),matched,len(data)-matched,731-matched,h,hashes[idx]])
    hidden=[]
    pos=0
    for a,b,v,t in frame["calendar"]:
        hidden+=[False]*(a+b+v)+[True]*t
        pos+=a+b+v+t
    check(pos==731 and sum(hidden)==184)
    public=["".join("?" if h else y for y,h in zip(line,hidden,strict=True)) for line in labels]
    status=[[sum(all(labels[j][i]!="-" for j in group) and h==flag for i,h in enumerate(hidden))
             for flag in (False,True)] for group in (PRIMARY,EXTRA)]
    return dict(files=rows,masked=public,common=status,seal=digest(labels)),labels


if __name__=="__main__":
    sys.stdout.buffer.write(wire(split()[0]))
