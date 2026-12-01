"""High-precision native transition re-evaluation from physical input scalars."""
import json
from pathlib import Path
import mpmath as mp
HERE=Path(__file__).resolve().parent
def work():
    src=json.loads((HERE/'tail-replay.json').read_bytes());params=src['input_coefficients_for_mp']
    mp.mp.dps=105
    val=lambda x:mp.mpf(str(x));a,ae,m,me=[val(params[k]) for k in ('a','ae','mu','me')]
    times=[val(x) for x in params['ages']];y=[val(x) for x in params['e_voltages']]
    phi=lambda t:mp.erfc(-t/mp.sqrt(2))/2
    def kernel(a,m,t,y):return -(mp.log(2*mp.pi*t)+(y-a-m*t)**2/t)/2+mp.log(-mp.expm1(-2*a*y/t))
    def S(a,m,t):return phi((a+m*t)/mp.sqrt(t))-mp.exp(-2*a*m)*phi((-a+m*t)/mp.sqrt(t))
    def tail(a,m,t,y):return (phi((a+m*t-y)/mp.sqrt(t))-mp.exp(-2*a*m)*phi((m*t-a-y)/mp.sqrt(t)))/S(a,m,t)
    def timescale(t):
        F=phi((-a-m*t)/mp.sqrt(t))+mp.exp(-2*a*m)*phi((-a+m*t)/mp.sqrt(t))
        return 1/(2*mp.erfinv(1-F)**2)
    def quant(q,a,m,t):
        left=mp.mpf(0);right=max(a+m*t,0)+10*mp.sqrt(t)
        while tail(a,m,t,right)>q:right*=2
        for _ in range(290):
            mid=(left+right)/2
            if tail(a,m,t,mid)>q:left=mid
            else:right=mid
        return (left+right)/2
    out={}
    for name in ('A','B'):
        orig=a if name=='A' else mp.mpf(1);dr=m if name=='A' else mp.mpf(0)
        ti=times if name=='A' else list(map(timescale,times))
        states=[quant(tail(ae,me,t,v),orig,dr,h) for v,t,h in zip(y,times,ti)]
        obs=kernel(ae,me,times[-1],y[-1])-mp.log(S(ae,me,times[-1]))
        qz=kernel(orig,dr,ti[-1],states[-1])-mp.log(S(orig,dr,ti[-1]))
        duration=ti[1]-ti[0];ll=kernel(states[0],dr,duration,states[1])+obs-qz+val(params['endpoint_log_jacobian'])
        old=val(src['scipy_log_joint_'+name]);std=(states[1]-states[0]-dr*duration)/mp.sqrt(duration)
        out[name]=dict(start_age=float(ti[0]),end_age=float(ti[1]),internal_elapsed=float(duration),states=list(map(float,states)),standardized_transition=float(std),mp_logjoint=mp.nstr(ll,40),difference_from_scipy=float(ll-old))
    gap=val(out['A']['mp_logjoint'])-val(out['B']['mp_logjoint'])
    out['mp_NLL_B_minus_A']=mp.nstr(gap,40);out['absolute_scipy_gap_disagreement']=float(abs(gap-val(src['largest_negative_log_score_difference'])))
    assert abs(out['A']['difference_from_scipy'])<1e-8 and out['absolute_scipy_gap_disagreement']/abs(float(gap))<1e-5,out
    (HERE/'multiprecision.json').write_text(json.dumps(out,indent=2)+'\n');print(out)
if __name__=='__main__':work()
