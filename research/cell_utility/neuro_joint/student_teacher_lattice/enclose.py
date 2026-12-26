"""Inspect the entire calibrated region for each scale with a time-adjusted threshold."""
from contextlib import contextmanager
import ctypes
from fractions import Fraction as Q
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory

from . import scale as s

x,l,check,np,p = s.x,s.l,s.check,s.np,s.p
HERE = s.HERE


@contextmanager
def library():
    compiler = Path(which("g++"))
    version = subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip()
    source = HERE/"solve.cc"
    flags = ["-std=c++17","-O3","-fPIC","-shared","-Wall","-Wextra","-Werror"]
    with TemporaryDirectory() as folder:
        path = Path(folder)/"enclose.so"
        subprocess.run([compiler,*flags,source.name,"-o",path],check=True,cwd=HERE)
        fn = ctypes.CDLL(str(path)).risk
        ip = np.ctypeslib.ndpointer(np.int32,flags="C_CONTIGUOUS")
        up = np.ctypeslib.ndpointer(np.uint64,flags="C_CONTIGUOUS")
        fn.argtypes = [ctypes.c_int]*2+[ip,ip,up,up]
        fn.restype = ctypes.c_int
        info = dict(version=version,compiler=x.digest(compiler.read_bytes()),flags=flags,
                    size=path.stat().st_size,library=x.digest(path.read_bytes()),source=x.digest(source.read_bytes()))
        yield fn,info


def solve(fn,steps,cuts):
    check(len(steps)==5 and cuts.ndim==1 and 1<=len(cuts)-1<=s.N)
    raw = np.asarray(steps,dtype=np.int32)
    last = count = 0
    for v in cuts[1:]:
        last = max(last,int(v))+int(raw[0])
        count += last+1
    check(0<=last<1200000)
    result = np.zeros(last+2,dtype=np.uint64)
    operations = np.zeros(1,dtype=np.uint64)
    check(fn(len(cuts)-1,len(result),raw,cuts,result,operations)==0)
    check(int(operations[0])==count and result[-1]==0 and result[0]<=l.RISK and
          (result[:-1]>=result[1:]).all())
    return result,count


def calibrate(fn,entry,reference,old):
    cuts,shift = entry.line(reference)
    table,count = solve(fn,entry.steps,cuts)
    index = len(table)-int(np.searchsorted(table[::-1],np.uint64(l.RISK//x.a.BUDGET),side="right"))
    check(0<index<len(table))
    lower = int(table[index-1])-s.N
    upper = int(table[index])
    check(upper*x.a.BUDGET<=l.RISK<lower*x.a.BUDGET)
    if old:
        check(old["price"]==index and old["risk_upper"]==upper and old["minimal"])
        check(cuts.tolist()==reference and shift==0)
    center = Q(index-shift,entry.grid)
    radius = entry.gap()
    left,right = center-Q(1,entry.grid)-radius,center+radius
    costs = dict(states=count,working_bytes=(len(table)+entry.steps[0]-entry.steps[4])*16,
                 output_bytes=table.nbytes)
    check(all(i*entry.steps[0]+int(cuts[s.N+1-i])<index for i in range(1,p.m.B+1)))
    record = dict(rate_grid=entry.grid,steps=entry.steps,offset_numerator=entry.center,
                  twice_radius_numerator=entry.spread,shift=shift,price=index,log_price=str(center),
                  lower_previous=lower,upper=upper,left=str(left),right=str(right),error=str(radius),
                  risk=p.summarize(table),cutoff=p.summarize(cuts),cost=costs)
    return record,(np.asarray(entry.steps,dtype=np.int32),cuts,index)


def intersection(block):
    lo = max(Q(row["left"]) for row in block.values())
    hi = min(Q(row["right"]) for row in block.values())
    check(lo<hi)
    return dict(unsafe=str(lo),safe=str(hi),width=str(hi-lo))
