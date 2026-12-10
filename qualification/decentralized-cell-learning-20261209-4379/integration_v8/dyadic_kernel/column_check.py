"""Independent integer Taylor enclosure for every recorded first-hit input, no model call."""
from fractions import Fraction as Q
from functools import lru_cache
from pathlib import Path
import json,math,struct
from audit import load,root,sha

@lru_cache(maxsize=None)
def enclose(raw):
    a=struct.unpack('<36d',raw)
    matrix=[a[j*6:j*6+6] for j in range(6)]
    d=max(x.as_integer_ratio()[1] for x in a)
    def numerator(x):
        p,q=x.as_integer_ratio()
        return p*(d//q)
    B=[[numerator(v) for v in row] for row in matrix]
    bound=Q(max(sum(abs(u) for u in row) for row in B),d)
    assert bound<1
    unit=[0,0,0,0,1,0]
    exact=unit.copy()
    den=1
    for k in range(30,0,-1):
        den*=d*k
        exact=[unit[i]*den+sum(p*v for p,v in zip(row,exact,strict=True)) for i,row in enumerate(B)]
    tail=bound**31/math.factorial(31)/(1-bound/32)
    # Deliberately non-fused ascending left-fold, preserving the numerical order in scale.py.
    y=list(map(float,unit))
    for k in range(18,0,-1):
        z=[]
        for i,row in enumerate(matrix):
            v=row[0]*y[0]
            for j in range(1,6):v=v+row[j]*y[j]
            z.append(float(unit[i])+v/k)
        y=z
    return [Q(x,den) for x in exact[:4]],tail,struct.pack('<4d',*y[:4]),bound

@lru_cache(maxsize=None)
def check(raw,output):
    x,tail,candidate,bound=enclose(raw)
    h=struct.unpack('<4d',output)
    margin=max(abs(u-Q(v)) for u,v in zip(x,h,strict=True))
    return max(Q(0),margin-tail),margin+tail,candidate==output,tail,bound

def up(x):return math.nextafter(float(x),math.inf)
def down(x):return max(0.,math.nextafter(float(x),-math.inf))
def main():
    summary,meta,tracks,values,_=load()
    modes={}
    by={}
    for key,v in values.items():
        tag=key.split('-')[0]
        tests=[check(A.tobytes(),h.tobytes()) for A,h in zip(v['spatial'],v['hit'],strict=True)]
        modes.setdefault(tag,[]).extend(tests)
        by[key]=dict(matches_sequential=sum(z[2] for z in tests),upper_max=up(max(z[1] for z in tests)))
    aggregate={}
    for mode,tests in modes.items():
        aggregate[mode]=dict(n=len(tests),matches_sequential=sum(z[2] for z in tests),
                    lower_max=down(max(z[0] for z in tests)),upper_max=up(max(z[1] for z in tests)),
                    tail_max=up(max(z[3] for z in tests)),norm_max=up(max(z[4] for z in tests)))
    report=dict(stage='independent lower-column numerical diagnostic',source=sha(Path(__file__).read_bytes()),
        trace_sha256=summary['trace_sha256'],unique_spatial=enclose.cache_info().currsize,
        unique_input_output_pairs=check.cache_info().currsize,by_mode=aggregate,by_track=by)
    print(report['unique_spatial'],report['unique_input_output_pairs'],aggregate)
    dst=root/'COLUMN_CHECK.json'
    if dst.exists():assert json.loads(dst.read_bytes())==report
    else:
        with dst.open('x') as f:json.dump(report,f,indent=2)
if __name__=='__main__':main()
