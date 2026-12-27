"""Exact integer enclosure of every recorded 9x9 propagation matrix for all synthetic episodes."""
from pathlib import Path
from audit import load,root,sha
from column_check import Q,up,down
from functools import lru_cache
import sys,math,json,struct,itertools
import numpy as np

@lru_cache(maxsize=None)
def full(raw):
    matrix=np.frombuffer(raw,dtype='<f8').reshape(9,9)
    ratios=[[x.as_integer_ratio() for x in row] for row in matrix]
    d=max(q for row in ratios for _,q in row)
    B=[[n*(d//q) for n,q in row] for row in ratios]
    rho=Q(max(sum(abs(t) for t in row) for row in B),d)
    assert rho<Q(201,100)
    # True full 9x9 matrix exponential through order 36 on the original binary64 input.
    n=9
    rows=[[(j,x) for j,x in enumerate(row) if x] for row in B]
    y=[[int(i==j) for j in range(n)] for i in range(n)]
    den=1
    for k in range(36,0,-1):
        den*=k*d
        y=[[int(i==j)*den+sum(c*y[r][j] for r,c in rows[i]) for j in range(n)] for i in range(n)]
    tail=rho**37/math.factorial(37)/(1-rho/38)
    return [Q(x,den) for row in y for x in row],tail,rho
@lru_cache(maxsize=None)
def error(a,b):
    truth,tail,rho=full(a)
    observed=struct.unpack('<81d',b)
    delta=max(abs(x-Q(y)) for x,y in zip(truth,observed,strict=True))
    return max(Q(0),delta-tail),delta+tail,tail,rho
def main():
    report,meta,tracks,values,raw=load()
    reference=values['native-1-asc']
    details={}
    for group,r in values.items():
        A=r['augmented']
        q=r['action']
        data=[error(a.tobytes(),b.tobytes()) for a,b in zip(A,q,strict=True)]
        details[group]=dict(lower_max=down(max(v[0] for v in data)),upper_max=up(max(v[1] for v in data)),
          upper_tail=up(max(v[2] for v in data)),upper_norm=up(max(v[3] for v in data)),
          input_rows_equal=int((A.view('<u8')==reference['augmented'].view('<u8')).all(1).sum()),
          output_changed_by_tick=(q.view('<u8')!=reference['action'].view('<u8')).any(1).reshape(32,8).sum(0).tolist())
    counts={}
    for mode in meta['mode_order']:
        names=[name for name in tracks if name.startswith(mode+'-') and int(name.split('-')[1])>=2]
        counts[mode]={k:len({tracks[n]['references'][k] for n in names}) for k in tracks[names[0]]['references']}
    out=dict(status='Post-hoc numerical diagnostic',source=sha(Path(__file__).read_bytes()),
          trace_sha256=report['trace_sha256'],distinct_matrices=full.cache_info().currsize,
          distinct_input_output_pairs=error.cache_info().currsize,by_track=details,
          unique_digests_within_widths_two_and_larger=counts)
    print('unique inputs, input-output pairs',out['distinct_matrices'],out['distinct_input_output_pairs'])
    for k in ['native-1-asc','native-32-asc','column-32-asc','hybrid-32-asc']:print(k,details[k])
    print('unique outputs on widths 2..32 by field, maximum',[(k,max(d.values())) for k,d in counts.items()])
    dst=root/'AUGMENTED_CHECK.json'
    if dst.exists():assert json.loads(dst.read_bytes())==out
    else:
        with dst.open('x') as f:json.dump(out,f,indent=2)
if __name__=='__main__':main()
