"""Run 48 local worker processes, checking every receiver against an explicit neighborhood."""
from contextlib import contextmanager
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory

from . import laws as a
from ..student_teacher_bit import tree

x,check,np,P = a.x,a.check,a.np,tree.P
BATCH = 128


@contextmanager
def compiled():
    compiler = Path(which("g++"))
    version = subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip()
    source = a.HERE/"forest.cc"
    flags = ["-std=c++17","-O3","-Wall","-Wextra","-Werror"]
    with TemporaryDirectory() as folder:
        path = Path(folder)/"forest"
        subprocess.run([compiler,*flags,source.name,"-o",path],check=True,cwd=a.HERE)
        info = dict(version=version,compiler=x.digest(compiler.read_bytes()),flags=flags,
                    size=path.stat().st_size,binary=x.digest(path.read_bytes()),source=x.digest(source.read_bytes()))
        yield path,info


def neighbors(k):
    check(k in a.DEGREES)
    masks = np.zeros((P,P),dtype=np.uint8)
    for j in range(P):
        width = 16 if k==31 else k+1
        start = j-j%width
        ids = [(start+offset)%P for offset in range(k+1)]
        masks[j,ids] = 1
        masks[j,j] = 0
    check((masks.sum(axis=1)==k).all() and (masks.sum(axis=0)==k).all())
    return masks


def ledger(k,n):
    check(k in a.DEGREES and n%BATCH==0)
    width = 16 if k==31 else k+1
    sends = [0]*P
    for i in range(P):
        if i%width:
            parent = i-i%width+(i%width-1)//2
            sends[parent] += 1
            sends[i] += 1
        elif k==31:
            sends[i] += 1
    check(sum(sends)==2*(P-P//width)+3*(k==31))
    return dict(k=k,panels=n,batch=BATCH,rounds=2*(width.bit_length()-1)+int(k==31),
                direct=n*P*k,host=n*2*P if k else 0,tree=sum(sends)*n,frames=sum(sends)*n//BATCH,
                max_per_node=max(sends),peak_payload=max(sends)*BATCH)


def run(exe,bits,k):
    check(k in a.DEGREES and bits.dtype==np.uint8 and bits.shape==(len(bits),P))
    check(len(bits)%BATCH==0 and bits.max()<=1)
    if k==0:
        return np.zeros_like(bits),dict(wall=0,cpu=0,children=0)
    child = tree.child_cpu()
    start = x.source.timestamp()
    payload = bits.reshape(-1,BATCH,P).transpose(0,2,1).tobytes()
    data = subprocess.run([exe,str(len(bits)//BATCH),str(k)],input=payload,stdout=subprocess.PIPE,check=True)
    result = np.frombuffer(data.stdout,dtype=np.uint8).reshape(-1,P,BATCH).transpose(0,2,1).reshape(-1,P).copy()
    elapsed = x.source.interval(start,x.source.timestamp())
    elapsed["children"] = tree.child_cpu()-child
    check(np.array_equal(result,bits@neighbors(k).T))
    return result,elapsed
