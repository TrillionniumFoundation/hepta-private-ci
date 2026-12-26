"""Exercise the maximum guaranteed width and its next neighbor on the old panels."""
from contextlib import contextmanager
from math import ceil
from pathlib import Path
from shutil import which
import json
import subprocess
import sys
from tempfile import TemporaryDirectory

from . import solve as f
from ..student_teacher_alphabet import tree

g,x,m,np,p,a,check,HERE=f.g,f.x,f.m,f.np,f.p,f.a,f.check,f.HERE
FILES=("measure.py","test_measure.py","solve.py","limits.json","../student_teacher_alphabet/tree.cc",
       "../student_teacher_alphabet/rank.hpp","../student_teacher_alphabet/tree.py",
       "../student_teacher_bit/selection.json","../student_teacher_bit/train.py")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


@contextmanager
def compiled():
    compiler=Path(which("g++"))
    text=(a.HERE/"tree.cc").read_text()
    old="(batch!=1 && batch!=16 && batch!=128)"
    check(text.count(old)==1)
    code=text.replace(old,"(batch<1 || batch>128)").encode()
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror"]
    with TemporaryDirectory() as folder:
        work=Path(folder)
        path=work/"exchange"
        (work/"batch.cc").write_bytes(code)
        subprocess.run([compiler,*flags,"-I",a.HERE,"batch.cc","-o",path],check=True,cwd=work)
        yield path,dict(compiler=x.digest(compiler.read_bytes()),source=x.digest(code),flags=flags,
                        executable=x.digest(path.read_bytes()),bytes=path.stat().st_size)


def wait(n,width):
    check(1<=width<=128 and n>0)
    position=np.arange(n)
    return np.minimum((position//width+1)*width,n)-1-position


def exchange(exe,bits,width):
    n=len(bits)
    check(bits.shape==(n,m.P) and bits.dtype==np.uint8 and bits.max()<=1 and 1<=width<=128)
    ticks=tree.a.a.bit.tree.child_cpu()
    start=x.source.timestamp()
    batches=ceil(n/width)
    extra=batches*width-n
    joined=np.pad(bits,((0,extra),(0,0)))
    raw=joined.reshape(batches,width,m.P).transpose(0,2,1).tobytes()
    info=subprocess.run([exe,str(batches),str(width),"2"],input=raw,stdout=subprocess.PIPE,check=True)
    ids=np.frombuffer(info.stdout,dtype=np.uint8).reshape(batches,m.P,width).transpose(0,2,1).reshape(-1,m.P)
    peers=(47-ids).astype(np.uint8)
    costs=p.interval(start)
    costs["children"]=tree.a.a.bit.tree.child_cpu()-ticks
    check(np.array_equal(peers,joined.sum(axis=1,keepdims=True)-joined))
    record=dict(width=width,panels=n,batches=batches,padded=extra,frames=batches*94,
                valid_bytes=n*94,pad_bytes=extra*94,host_bytes=len(raw)+len(info.stdout),
                wire_bytes=(n+extra)*94,peers=x.digest(peers[:n].tobytes()))
    return record,costs


def timing(first,width,additional=0):
    n=len(first)
    waits=wait(n,width)+additional
    check(first.shape==(n,m.P) and additional>=0 and m.B+waits.max()<m.N)
    adjusted=np.where(first>0,np.maximum(first,m.B+waits[:,None]),0)
    shifts=adjusted-first
    check((shifts>=0).all())
    return dict(wait=int(waits.sum()),worst_wait=int(waits.max()),delayed=int((shifts>0).sum()),
                opportunities_lost=int(shifts.sum()),max_loss=int(shifts.max()))


def run(source):
    files=identity()
    start=x.source.timestamp()
    limits=json.loads((HERE/"limits.json").read_bytes())
    check(limits["files"]==f.identity())
    boundary=limits["binary"]
    best=boundary["latest_batch"]
    check(1<best<128)
    witness=next(v for v in boundary["arms"] if v["time"]==best-1)
    previous=json.loads((a.bit.HERE/"selection.json").read_bytes())
    projection,*_=a.bit.r.sources()
    law=g.tables(projection)
    seed,commit=g.seed()
    check(previous["seed"]==commit and previous["files"]==a.bit.identity())
    records,clock={},{}
    noted=x.source.timestamp()
    with g.library() as (draw,compiler),compiled() as (exe,cc):
        check(projection["compiler"]==compiler)
        clock["build"]=p.interval(noted)
        for key,n in g.PANEL.items():
            ref=previous["conditions"][key]
            raw=source.read(n*m.P*4)
            check(x.digest(raw)==ref["choices"])
            first=np.frombuffer(raw,dtype="<u2").reshape(n,m.P,2)[:,:,0].astype(np.int64)
            check(first[first>0].min()>=m.B+best-1)
            bits=a.bit.messages(draw,law,seed,key,6)
            check(x.digest(bits.tobytes())==ref["all_bits"])
            records[key]={}
            clock[key]={}
            for width in (best,best+1):
                bill,clock[key][width]=exchange(exe,bits,width)
                check(bill["peers"]==ref["peers"])
                bill["wait"]=timing(first,width)
                if width==best:
                    check(bill["wait"]["delayed"]==0)
                records[key][width]=bill
        trial={}
        clock["constructed"]={}
        for width in (best,best+1):
            tape=np.zeros((width,m.P),dtype=np.int64)
            tape[0,0]=witness["at"]
            bits=np.zeros((width,m.P),dtype=np.uint8)
            bits[0,0]=witness["prefix"].count(6)>=6
            bits[0,1:1+witness["j"]]=1
            bill,clock["constructed"][width]=exchange(exe,bits,width)
            bill["wait"]=timing(tape,width)
            bill["extra_tick"]=timing(tape,width,1)
            check(bill["wait"]["opportunities_lost"]==width-best)
            check(bill["extra_tick"]["opportunities_lost"]==width-best+1)
            trial[width]=bill
    check(source.read(1)==b"" and files==identity())
    clock["all"]=p.interval(start)
    return dict(files=files,compiler=cc,groups=records,constructed=trial,maximum=best),clock


if __name__=="__main__":
    with Path(sys.argv[2]).open("rb") as old:
        report,clock=run(old)
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(report,indent=2,sort_keys=True))
