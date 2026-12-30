"""Recompose the one non-standalone fragment among the first 4000 Python sources.

The recipe is implemented here as data transformations. No historical file is run.
"""
from pathlib import Path
from hashlib import sha1,sha256
import json
import ast
import argparse
import history_python

TIP="c405650b4e45fee90ad2198a35421283e91b792a"


def run(queue,cache):
    raw=queue.read_bytes()
    if sha256(raw).hexdigest()!=history_python.QUEUE:
        raise ValueError("unverified queue")
    rows=json.loads(raw)
    sources={}
    def read(i):
        path,oid,_,tip=rows[i-1]
        data=(cache/oid).read_bytes()
        if sha1(b"blob %d\0"%len(data)+data).hexdigest()!=oid or tip!=TIP:
            raise ValueError("unexpected source")
        sources[path]=oid
        return data.decode()
    main=read(3713)
    piece=read(3792)
    intro=read(3793)
    recipe=read(3899)
    golden=read(3848)
    if "descent.py" not in recipe:
        raise ValueError("not the expected build recipe")
    prefix=main.partition("arms=")[0]+"arms=['response','square','aligned','label']\n"
    prefix+="def sha"+main.partition("def sha")[2]
    model=prefix.partition("def tbl")[0]+"def centers"+prefix.partition("def centers")[2].partition("def design")[0]
    model+=intro.partition("    for tag in (arms")[0]+piece+"\ndef run(res):"+main.partition("def run(res):")[2]
    for old,new in [("    table,err=tbl()","    err=0."),("==10 for z","==17 for z"),("r8","r19")]:
        model=model.replace(old,new)
    parsed=ast.parse(model)
    return dict(sources=sources,tip=TIP,reconstructed=sha256(model.encode()).hexdigest(),
                bytes=len(model.encode()),function_count=sum(isinstance(n,ast.FunctionDef) for n in ast.walk(parsed)),
                golden_exact=model==golden,ast_equal=ast.dump(parsed)==ast.dump(ast.parse(golden)),
                executed=False)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("queue",type=Path)
    p.add_argument("cache",type=Path)
    args=p.parse_args()
    print(json.dumps(run(args.queue,args.cache),sort_keys=True,indent=2))
