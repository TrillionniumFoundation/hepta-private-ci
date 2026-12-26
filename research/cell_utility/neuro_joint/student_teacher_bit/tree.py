"""Measure real one-byte-per-direction tree reductions between local processes."""
from contextlib import contextmanager
from pathlib import Path
from shutil import which
import resource
import subprocess
from tempfile import TemporaryDirectory

from . import law as a

x,check,np,P = a.x,a.check,a.np,a.m.P


@contextmanager
def compiled():
    compiler = Path(which("g++"))
    version = subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip()
    source = a.HERE/"tree.cc"
    flags = ["-std=c++17","-O3","-Wall","-Wextra","-Werror"]
    with TemporaryDirectory() as folder:
        path = Path(folder)/"counts"
        subprocess.run([compiler,*flags,source.name,"-o",path],check=True,cwd=a.HERE)
        info = dict(version=version,compiler=x.digest(compiler.read_bytes()),flags=flags,
                    size=path.stat().st_size,binary=x.digest(path.read_bytes()),source=x.digest(source.read_bytes()))
        yield path,info


def traffic(n):
    sizes = [1]*P
    for i in range(P-1,0,-1):
        sizes[(i-1)//2] += sizes[i]
    check(sizes[0]==P)
    up = sum(v.bit_length() for v in sizes[1:])
    down = sum((P-v).bit_length() for v in sizes[1:])
    return dict(workers=P,panels=n,depth=P.bit_length()-1,wire_bytes=n*2*(P-1),
                host_bytes=n*2*P,up_bits=n*up,down_bits=n*down,
                star_bytes=n*2*(P-1),direct_bytes=n*P*(P-1))


def child_cpu():
    record = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round((record.ru_stime+record.ru_utime)*1e9)


def exchange(exe,bits):
    check(bits.shape==(len(bits),P) and 0<len(bits)<=10000 and bits.dtype==np.uint8)
    check(bits.max()<=1)
    child = child_cpu()
    start = x.source.timestamp()
    data = subprocess.run([exe,str(len(bits))],input=bits.tobytes(),stdout=subprocess.PIPE,check=True)
    elapsed = x.source.interval(start,x.source.timestamp())
    elapsed["children"] = child_cpu()-child
    result = np.frombuffer(data.stdout,dtype=np.uint8).reshape(bits.shape)
    check((result+bits==bits.sum(axis=1,keepdims=True)).all())
    return result,elapsed
