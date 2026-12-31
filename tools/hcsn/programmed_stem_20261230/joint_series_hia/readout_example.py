"""Interface-only two-step counterexample. These values do not come from the 16 heads."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from online import np,save,build,check,batch,START,S,P,C,H,TOL,local,ROUND,replay,mean_and_evidence


def examples(fn):
    w = np.array([START],"<u4")
    lm = np.array([[0.,np.log(.49/(P-.49))]+[-100.]*14])
    x = np.exp(lm)
    q = np.rint(S*x).astype("<u4")
    t = replay(w,x)
    u = batch(fn,w,q)[:,:16].astype("<u4")
    check(t[0].tolist()==[C+P]+[C]*15)
    check(u[0].tolist()==[C+P-1,C+1]+[C]*14)
    upper = float(((ROUND+local(w,x,u))/(2*H)+TOL)[0])
    result = {}
    for threshold in (0.,.125):
        m = np.full((1,16),threshold-(C+.5)/(2*S))
        m[0,1] += .5
        y = np.ones_like(m)
        a = float(mean_and_evidence(t,y,m)[0][0])
        b = float(mean_and_evidence(u,y,m)[0][0])
        check(a==threshold-1/(4*S) and b==threshold+1/(4*S))
        check(abs(a-b)<=upper)
        def final(v):
            return -1 if abs(v)<.125 else 1 if v>0 else -1
        check((final(a)!=final(b))==(threshold==.125))
        check((abs(abs(b)-.125)<=upper)==(threshold==.125))
        result[str(threshold)] = dict(real=a,quant=b,real_final=final(a),quant_final=final(b),
                                       upper=upper,protected=final(a) if abs(abs(b)-.125)<=upper else final(b))
    return result


if __name__=="__main__":
    with build() as (fn,receipt):
        data = dict(interface_only=True,build=receipt,cases=examples(fn))
        save("EXAMPLE.json",data)
        print(data)
