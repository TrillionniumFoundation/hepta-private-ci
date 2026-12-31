from pathlib import Path
import sys,hashlib,json
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(D),str(E/"joint_export"),str(E/"joint_portable"),str(E.parent/"work"/"np")]

from codec import Phases,Shift,F,np,check,arithmetic
from bounded import Bounded
from time import perf_counter_ns
from statistics import median

def program(key,p,h,c=1):
    if key.startswith("shift"):return Shift(p*h,key=="shift32")
    if key=="bounded":
        obj=Phases(p,h,"sty",c)
        obj.profile=Bounded()
        return obj
    return Phases(p,h,key,c)

def simulate(data,key,p,h,leak=False,c=1):
    obj=program(key,p,h,c)
    idx=0
    wrong=0;bit_errors=0;queries=0;num=0;first=None
    for byte in data:
        if leak:
            labels=np.arange(p)!=obj.pos
            a=obj.a[labels];b=obj.b[labels]
            b,a=arithmetic.step(np.zeros_like(a),np.full_like(a,.05),b,a)
            obj.a[labels]=a;obj.b[labels]=b
        obj.push(byte)
        idx+=1
        n=min(idx,p*h)
        observed=obj.read(n)
        expected=data[idx-n:idx][::-1]
        check(len(observed)==len(expected))
        if observed!=expected and first is None:first=idx
        queries+=int(observed!=expected)
        wrong+=sum(int(x!=y) for x,y in zip(observed,expected))
        bit_errors+=sum((x^y).bit_count() for x,y in zip(observed,expected))
        num+=n
    return dict(bytes_read=num,byte_errors=wrong,bit_errors=bit_errors,
       incorrect_queries=queries,first_bad_step=first,state_bytes=obj.bytes())

def timing(data,key,p,h):
    timings=[]
    for _ in range(6):
        obj=program(key,p,h)
        start=perf_counter_ns()
        for byte in data:obj.push(byte)
        split=perf_counter_ns()
        for _ in range(64):observed=obj.read(p*h)
        end=perf_counter_ns()
        check(observed==data[-p*h:][::-1])
        timings.append([split-start,end-split])
    timings=timings[1:]
    return dict(writes=len(data),queries=64,ns=timings,
          write_median_ns=median(x for x,y in timings),
          read_median_ns=median(y for x,y in timings))

def triplication(data):
    obj=program("bounded",4,16,3)
    for byte in data:obj.push(byte)
    expected=data[-64:][::-1]
    check(obj.read(64)==expected)
    initial=obj.a.copy()
    tests=[];bad=[]
    # Independent single-coordinate replacement is stronger than flipping
    # a single mantissa bit. The chosen replacement is always finite.
    for i in range(4):
        for j in range(3):
            for k in range(8):
                for replacement in (F(0),F(1)):
                    obj.a[:]=initial
                    obj.a[i,j,k]=replacement
                    tests.append(obj.read(64)!=expected)
    for j in range(3):
        obj.a[:]=initial
        obj.a[:,j]=F(0)
        bad.append(obj.read(64)!=expected)
    obj.a[:]=initial
    obj.a[:,0:2]=F(0)
    pair=sum(x!=y for x,y in zip(expected,obj.read(64)))
    check(sum(tests)==sum(bad)==0 and pair>0)
    return dict(singles=len(tests),single_failures=sum(tests),whole_copies=len(bad),
       whole_failures=sum(bad),coherent_pair_bad_bytes=pair,state_bytes=obj.bytes())

def run():
    seed=271828
    rng=np.random.default_rng(seed)
    data=bytes(range(256))+rng.integers(0,256,size=1792,dtype='u1').tobytes()
    out=dict(seed=seed,steps=len(data),sha256=hashlib.sha256(data).hexdigest(),methods={})
    for key,p,h,leak in [('sty',1,8,False),('three',1,8,False),('clip',1,8,False),
               ('bounded',1,8,False),('shift8',1,8,False),('shift32',1,8,False),
               ('sty',4,8,False),('sty',4,16,False),('robust',4,16,False),
               ('bounded',4,16,False),('bounded',4,16,True),
               ('shift8',4,16,False),('shift32',4,16,False)]:
        r=simulate(data,key,p,h,leak)
        if not r["incorrect_queries"]:r["timing"]=timing(data,key,p,h)
        out["methods"][f"{key}_{p}x{h}"+("_aging" if leak else "")]=r
    out["triplication"]=triplication(data)
    for f in (program("bounded",4,16),program("shift8",4,16)):
        for q in (-1,1):
            try:f.read(q)
            except ValueError:continue
            raise ValueError("unknown age")
    return out

if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":"),allow_nan=False))
