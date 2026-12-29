"""One CPU replay of precomputed arms. Timings vary by machine and contention."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
from tempfile import TemporaryDirectory
import time

from native_guard import BUDGET,HIA,HERE,OUT,PINS,check,digest,np,panel,settle,unpack,words


def elapsed(fn,n):
    a=time.perf_counter_ns()
    b=time.process_time_ns()
    result=fn()
    cpu=time.process_time_ns()-b
    wall=time.perf_counter_ns()-a
    return result,dict(calls=n,wall_ns=wall,cpu_ns=cpu,
                       cpu_ns_per_call=cpu/n,wall_ns_per_call=wall/n)


def timing(api,base,p,y,mask,expected):
    n=int(y.size)
    def trace():
        out=np.empty_like(y)
        for j in range(y.shape[1]):
            balance=BUDGET
            for t in range(len(y)):
                a,v=base[t,j],p[t,j]
                q=api.project(*words(a,v,balance))
                x=unpack(q,a,v)
                out[t,j]=x
                balance=settle(balance,a,x,y[t,j] if mask[t,j] else None)
        return out
    out,full=elapsed(trace,n)
    check(sha256(np.asarray(out,dtype='<f8').tobytes()).hexdigest()==expected,'timed outputs')
    cases=[]
    for j in range(y.shape[1]):
        balance=BUDGET
        for t in range(len(y)):
            a=base[t,j]
            cases.append(words(a,p[t,j],balance))
            balance=settle(balance,a,out[t,j],y[t,j] if mask[t,j] else None)
    def boundary():
        total=0
        for trial in cases:total^=api.project(*trial)
        return total
    checksum,abi=elapsed(boundary,n)
    check(boundary()==checksum,'repetition')
    return dict(python_ledger_including_hia=full,python_abi_calls=abi)


def measure(repo,root):
    report=json.loads((OUT/'NATIVE.json').read_bytes())
    check(report['code']==digest(HERE/'native_guard.py'),'program')
    times={}
    with TemporaryDirectory() as tmp:
        api=HIA(repo,Path(tmp))
        check(report['artifact']==api.artifact,'artifact')
        for key in PINS:
            arms,y,mask=panel(root,key)
            physical=arms.pop('physical')
            times[key]={name:timing(api,a,physical,y,mask,report['panels'][key][name]['prediction'])
                        for name,a in arms.items()}
    totals={}
    for mode in ['python_ledger_including_hia','python_abi_calls']:
        totals[mode]={field:sum(a[mode][field] for t in times.values() for a in t.values())
                      for field in ('calls','wall_ns','cpu_ns')}
    return dict(backend=report['artifact']['target'],python=platform.python_version(),post_hoc=True,
                excludes=['compilation','input recovery','parent inference','audit','interpreter'],
                cpu_time_per_process=True,single_threaded=True,measurements=times,
                totals=totals,code=digest(Path(__file__)),native=digest(OUT/'NATIVE.json'))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ('repo','root'):parser.add_argument(k,type=Path)
    args=parser.parse_args()
    print(json.dumps(measure(args.repo,args.root),indent=2,sort_keys=True,allow_nan=False))
