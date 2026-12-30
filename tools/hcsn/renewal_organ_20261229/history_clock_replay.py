"""Residual-preserving Q24 replay of an observed bounded-clock trace."""
from decimal import Decimal as D,localcontext,ROUND_HALF_EVEN
from pathlib import Path
from hashlib import sha256
import sys,struct,json
def need(v):
    if not v:raise ValueError('arithmetic')
def rounded(x):return int(x.to_integral_value(rounding=ROUND_HALF_EVEN))
def run(seq):
    Q=2**24
    W=2**54
    div=50*(W//Q)
    rem=div//2
    lo=-D(1);hi=D.from_float(.3)
    exact=D(0)
    raw=carry=0
    endpoint=outside=clock_zero=step_zero=carry_zero=run_zero=run_carry=long_zero=long_carry=0
    high=low=0
    peak=peak_raw=D(0)
    for t,x in enumerate(seq,1):
        s=1/(1+(-D.from_float(float(x))).exp())
        rel=lo+(hi-lo)*s
        q=(hi-lo)**2*s*(1-s)/(-lo*hi)
        need(0<q<D('1.41'))
        high+=int(rounded(s*Q)==Q)
        low+=int(rounded(s*Q)==0)
        endpoint+=int(rounded(s*Q) in (0,Q))
        outside+=int(D(rounded(rel*Q))/Q>hi)
        clock_zero+=int(rounded(q*Q)==0)
        exact+=q/50
        step=rounded(q*Q/50)
        step_zero+=int(step==0)
        run_zero=run_zero+1 if step==0 else 0
        long_zero=max(long_zero,run_zero)
        raw+=step
        wide=rounded(q*W)
        need(0<=wide+rem<2**63)
        u,rem=divmod(wide+rem,div)
        carry+=u
        carry_zero+=int(u==0)
        run_carry=run_carry+1 if u==0 else 0
        long_carry=max(long_carry,run_carry)
        gap=abs(D(carry)/Q-exact)
        need(gap<=D(1)/(2*Q)+D(t)/(100*W))
        peak=max(peak,gap)
        peak_raw=max(peak_raw,abs(D(raw)/Q-exact))
    return dict(steps=len(seq),rounded_gate_endpoint=endpoint,upper=high,lower=low,
        margin_rounded_beyond_f64_upper=outside,rounded_clock_zero=clock_zero,
        zero_increments=step_zero,longest_zero=long_zero,carry_zero_increments=carry_zero,
        longest_carry_zero=long_carry,exact_sample_sum=float(exact),naive_Q24=raw,carry_Q24=carry,
        naive_max_prefix_error=float(peak_raw),carry_max_prefix_error=float(peak),
        residual_bound=float(D(1)/(2*Q)+D(len(seq))/(100*W)))
def main(source,target):
    src=json.loads(source)
    need(src['git']=='8b50b4d29fad08339e19d456283e6d92058791c8' and src['bytes']==3937265)
    rows=src.pop('coordinates')
    key=sha256(b''.join(struct.pack('<dd',*v)for r in rows for v in r)).hexdigest()
    need([len(r)for r in rows]==[13,1001,5001])
    src['coordinate_sha256']=key
    with localcontext() as c:
        c.prec=70
        for summary,r in zip(src['summary'],rows):
            summary['clock_from_left_endpoints']=[run([t[k]for t in r[:-1]]) for k in (0,1)]
    with target.open('x') as f:json.dump(src,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
    print(key,json.dumps(src['summary'][-1]['clock_from_left_endpoints']))
if __name__=='__main__':
    main(sys.stdin.buffer.read() if sys.argv[1]=='-' else Path(sys.argv[1]).read_bytes(),Path(sys.argv[2]))
