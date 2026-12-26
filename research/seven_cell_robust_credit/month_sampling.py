"""Conditional expectations, variance, Cantelli bound and matched allocations."""
import base64
from collections import defaultdict
from fractions import Fraction as Q
import json
from pathlib import Path
import struct
import sys
import zlib

from month_score import DETAIL
from month_compare import MODEL,HERE,check,digest,pin,reference
from month_random import resample


def run(fit,folder,score,comparison,task):
    lock=reference()
    true=json.loads(score.read_bytes())
    match=json.loads(comparison.read_bytes())
    check(match["report"]==digest(score),"comparison")
    def data(file,key):
        b=file.read_bytes()
        check(pin(b)==key,"training and score")
        return b
    models=data(fit/"heads.bin",lock["models"])
    def get(arm):
        return DETAIL.iter_unpack(data(folder/(arm+".bin"),true["arms"][arm]["details"]))
    strata=defaultdict(list)
    for state,take,stay in zip(MODEL.iter_unpack(models),get("paid"),get("free"),strict=True):
        if not state[3]&1:
            strata[state[0],state[7]].append(take[0]-stay[0])
    raw=bytearray(struct.pack("<i",match["net"]))
    mean=variance=Q(0)
    maximum=minimum=0
    for b,r,n,k in lock["cohorts"]:
        values=sorted(strata[b,r])
        check(len(values)==n,"stratum")
        total=sum(values)
        mean+=Q(k*total,n)
        maximum+=sum(values[n-k:])
        minimum+=sum(values[:k])
        if n>1:
            variance+=Q(k*(n-k),n*(n-1))*(sum(t*t for t in values)-Q(total*total,n))
        raw+=struct.pack("<HH"+str(n)+"i",n,k,*values)
    check(mean==Q(match["controls"]["uniform"]["increment"]),"finite population mean")
    gap=match["net"]-mean
    bound=variance/(variance+gap**2) if gap>0 else None
    src=HERE/"month_random.py"
    message=b"import base64,zlib\nDATA=zlib.decompress(base64.b85decode("+repr(base64.b85encode(zlib.compress(raw,9))).encode()+b"))\n"
    with task.open("xb") as f:
        f.write(message+src.read_bytes())
    value=resample(raw,False)
    empirical=Q(value["first_moment"],value["draws"])
    var=Q(value["second_moment"],value["draws"])-empirical**2
    return dict(expectation=str(mean),variance=str(variance),average=float(mean),std=float(variance)**.5,
                best_possible=maximum,worst_possible=minimum,observed_gap=float(gap),
                cantelli=float(bound) if bound is not None else None,simulation=value,mean=float(empirical),
                simulated_std=float(var)**.5,runner=digest(src),source=digest(Path(__file__)),task=digest(task),
                locked=digest(HERE/"MONTH_SAMPLING.md"),comparison=digest(comparison))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
