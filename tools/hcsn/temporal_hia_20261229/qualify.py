"""Native full-state readback with independently pinned high-precision vectors."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import gzip
import json
from pathlib import Path
import random
import tempfile
import time
import sys

from .workload import make,cases
from .native import F,H,U,T,Controller,need,reference,pack,unpack,sha,trunc

D=Path(__file__).resolve().parents[3]/"research/hcsn_temporal_hia_20261229"
TAUS=[1,2,65537,1<<36,T-1,T]
SEED=0x82BFB0D6061D


def service_set(h):
    need(json.loads((D/"WORKLOAD.json").read_bytes())==make(),"workload")
    counts=Counter()
    for data,size,status,value in cases():
        need(h.bytes(data,size)==(status,value),"case")
        counts[status]+=1
    for n in range(41):
        for m in range(41):
            if n!=40 or m!=24:
                need(h.bytes(bytes(n),m)==(1,b"\xa5"*m),"length priority")
    return dict(status_counts=counts,other_length_pairs=1680)


def frozen(h,base):
    a=(base/"reference_vectors.json.gz").read_bytes()
    b=(base/"reference_result.json").read_bytes()
    need(sha(a)=="54cccfca109128fae456d297c4a4385900f7612b64743bbf51727c618410c9c2","inputs")
    need(sha(b)=="1e29e064698196176c85ffacada9959c12c44bb452d31958bf9d488c8865d73a","results")
    prior=json.loads(b)
    rows=json.loads(gzip.decompress(a))["rows"]
    need(len(rows)==3822,"boundary")
    stream=sha256()
    wire=sha256()
    def check(row):
        x,d,t,e,next_x,projected=row
        need(h.checked(x,d,t,e)==(next_x,projected),"reference")
        stream.update(json.dumps(row,separators=(",",":")).encode()+b"\n")
        wire.update(pack(x,d,t,e)+next_x.to_bytes(16,"big",signed=True)+projected.to_bytes(8,"big",signed=True))
    for row in rows:
        check(list(map(int,row)))
    rng=random.Random(SEED)
    for _ in range(50000):
        v=[rng.randrange(-H*F,H*F+1),rng.randrange(-H,H+1),rng.randrange(1,T+1),rng.randrange(1,U)]
        check(v+list(reference(*v)))
    need(stream.hexdigest()==prior["integer_case_stream_sha256"],"frozen stream")
    exact=Fraction(0)
    for _ in range(64):
        tau=rng.choice(TAUS)
        drive=rng.randrange(-H,H+1)
        state,real=F*drive,Fraction(drive)
        for _ in range(48):
            elapsed=rng.choice([1,2,17,tau,tau+1,1<<32])
            drive=rng.randrange(-H,H+1)
            state,p=h.checked(state,drive,tau,elapsed)
            real=(tau*real+elapsed*drive)/(tau+elapsed)
            exact=max(exact,abs(Fraction(state,F)-real))
            need(abs(Fraction(p)-real)<1+Fraction(T+1,F),"quantization")
    need(exact<=Fraction(T+1,F),"uniform bound")
    return dict(boundary=len(rows),random=50000,stream=stream.hexdigest(),abi=wire.hexdigest(),
                exact_sequences=64,steps=48,peak_internal_q24_units=float(exact))


def corners(h):
    wire=sha256()
    n=0
    widths=Counter()
    for x in [-H*F,-H*F+1,-F,-F+1,-1,0,1,F-1,F,H*F-1,H*F]:
        for drive in [-H,-H+1,-1,0,1,H-1,H]:
            for tau in [1,2,3,65537,(1<<32)-1,1<<32,(1<<32)+1,T-1,T]:
                for dt in sorted({U,U-tau,U-tau+1,min(U,U-tau+2),max(1,tau-1),tau,tau+1}):
                    state,proj=h.checked(x,drive,tau,dt)
                    widths[(tau*(x+(1<<64))+dt*(drive*F+(1<<64))).bit_length()]+=1
                    wire.update(pack(x,drive,tau,dt)+state.to_bytes(16,"big",signed=True)+proj.to_bytes(8,"big",signed=True))
                    n+=1
    need(max(widths)==130,"numerator high carry")
    return dict(cases=n,abi=wire.hexdigest(),dt_max_cases=11*7*9,max_biased_bits=max(widths),
                at_max_bits=widths[max(widths)])


def long_clock(h,base):
    samples={r["steps"]:r for r in json.loads((base/"reference_result.json").read_bytes())["long_tau_observations"]}
    up,down=0,F*(1<<24)
    visible={}
    for n in range(1,1000001):
        up,a=h.checked(up,1<<24,T,1)
        down,b=h.checked(down,0,T,1)
        if n in samples:
            rec=samples[n]
            need(str(up)==rec["rising_v2_internal"] and str(down)==rec["falling_v2_internal"],"state")
            need(a==rec["rising_v2_q24"] and b==rec["falling_v2_q24"],"projection")
            visible[n]=[str(up),str(down),a,b]
    need(len(visible)==4,"all checkpoints")
    return dict(calls=2000000,visible=visible)


def run(root):
    base=root/"research/cell_system_review_20261229/temporal_v2"
    result={}
    with tempfile.TemporaryDirectory() as d:
        h=Controller(d)
        result["built"]=h.data
        for f,args in [(service_set,()),(frozen,(base,)),(corners,()),(long_clock,(base,))]:
            start=time.monotonic()
            rec=f(h,*args)
            rec["seconds_with_checks"]=time.monotonic()-start
            result[f.__name__]=rec
            print(f.__name__,round(rec["seconds_with_checks"],3),file=sys.stderr,flush=True)
    return result


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2))
