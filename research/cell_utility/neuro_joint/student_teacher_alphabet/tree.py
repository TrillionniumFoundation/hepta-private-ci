"""Batched, framed counts with a per-direction exact rank on each tree edge."""
from contextlib import contextmanager
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory

from . import law as a

x,check,np,P = a.x,a.check,a.np,a.m.P
BATCHES = (1,16,128)


@contextmanager
def compiled():
    compiler=Path(which("g++"))
    source=a.HERE/"tree.cc"
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror"]
    version=subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip()
    with TemporaryDirectory() as folder:
        path=Path(folder)/"exchange"
        subprocess.run([compiler,*flags,source.name,"-o",path],check=True,cwd=a.HERE)
        yield path,dict(version=version,flags=flags,compiler=x.digest(compiler.read_bytes()),
                        executable=x.digest(path.read_bytes()),bytes=path.stat().st_size)


def width(n,d):
    choices=a.comb(n+d-1,d-1)
    check(1<=n<P and d in (2,3,4) and choices<=1<<16)
    return 1 if choices<=256 else 2


def ledger(n,d,batch):
    check(batch in BATCHES and n%batch==0 and n>0)
    sizes=[1]*P
    sends=[0]*P
    up=down=0
    for j in range(P-1,0,-1):
        parent=(j-1)//2
        sizes[parent]+=sizes[j]
        sends[j]+=width(sizes[j],d)
        sends[parent]+=width(P-sizes[j],d)
        up+=width(sizes[j],d)
        down+=width(P-sizes[j],d)
    check(sum(sends)==up+down and sizes[0]==P)
    return dict(up=up,down=down,panels=n,batch=batch,dependency_depth=2*(P.bit_length()-1),
                sends=up+down,wire=(up+down)*n,peak=max(sends)*batch,
                host=(1+width(P-1,d))*P*n,frames=2*(P-1)*(n//batch))


def exchange(exe,tags,d,batch):
    n=len(tags)
    report=ledger(n,d,batch)
    check(tags.shape==(n,P) and tags.dtype==np.uint8 and tags.max()<d)
    child=a.a.bit.tree.child_cpu()
    start=x.source.timestamp()
    rows=tags.reshape(-1,batch,P).transpose(0,2,1).tobytes()
    record=subprocess.run([exe,str(n//batch),str(batch),str(d)],input=rows,stdout=subprocess.PIPE,check=True)
    check(len(rows)+len(record.stdout)==report["host"])
    dtype=np.uint8 if width(P-1,d)==1 else "<u2"
    output=np.frombuffer(record.stdout,dtype=dtype).reshape(-1,P,batch).transpose(0,2,1).reshape(n,P).copy()
    elapsed=a.p.interval(start)
    elapsed.update(children=a.a.bit.tree.child_cpu()-child)
    check(np.array_equal(output,a.indices(tags,d)))
    return output,report,elapsed
