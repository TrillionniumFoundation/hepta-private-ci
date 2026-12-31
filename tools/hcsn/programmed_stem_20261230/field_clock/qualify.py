"""Independent signed Taylor enclosure, SciPy checks and the actual pinned one-channel update."""
from pathlib import Path
import ast,hashlib,json,sys
from math import factorial,lcm
from scipy.linalg import expm,expm_frechet
import numpy as np
from kernel import (F,S,N,Mode,I,ORDER,TIMES,NU,record,uniform,
                    norm,root,condense,weights,generator,need,guard)
D=Path(__file__).resolve().parent

def pinned(file):
    # Execute only the publicly pinned numerical function, with no other source, imports or file access.
    expected=next(v for v in json.loads((D/'SOURCES.json').read_bytes()) if v['file']=='stem.py')
    source=file.read_bytes()
    need(hashlib.sha256(source).hexdigest()==expected['sha256'])
    found=[f for f in ast.parse(source).body if isinstance(f,ast.FunctionDef) and f.name=='advance']
    need(len(found)==1)
    ns={'np':np,'__builtins__':{'abs':abs,'ValueError':ValueError}}
    exec(compile(ast.Module(body=found,type_ignores=[]),'pinned-stem','exec'),ns)
    return ns['advance']

def control(advance):
    out=[]
    for t in TIMES:
        b,a=advance(np.array([.825]),np.array([.375]),np.array([1.]),float(t))
        info={}
        for k in (-1,0,1):
            packet=uniform(Mode(k=k,f=0),t)
            p=root(packet.rows)
            A=condense(p,lambda m,a,b:a)
            B=condense(p,lambda m,a,b:b)
            AB=condense(p,lambda m,a,b:a*b)
            error=max(abs(float(a[0])-float(A)),abs(float(b[0])-float(B)))
            need(error<2e-14)
            info[str(k)]=dict(a=float(A),b=float(B),ab=float(AB),cov=float(AB-A*B),f64_difference=error)
        out.append(dict(t=str(t),joint=info))
    return out

def block_series(q,d,degree=64):
    # Unshifted signed power series of the block matrix, independent of the Poisson quadrature.
    need(degree==64)
    zero=np.full((N,N),F(0),dtype=object)
    H=np.block([[q,d],[zero,q]])
    s=lcm(*(v.denominator for v in H.flat))
    need(s<=1<<24)
    m=np.array([[int(val*s) for val in row] for row in H],dtype=object)
    a=np.eye(2*N,dtype=object)
    den=(4*s)**degree*factorial(degree)
    values={t:a*den for t in TIMES}
    sizes=guard(den)
    for k in range(1,degree+1):
        a=a@m
        sizes=max(sizes,guard(*a.flat))
        for t in TIMES:
            c=den*(t**k)/(s**k*factorial(k))
            need(c.denominator==1)
            if c:values[t]+=a*int(c)
    result={}
    for t in TIMES:
        x=t*norm(H)
        need(x<degree+2)
        remainder=x**(degree+1)/factorial(degree+1)/(1-x/(degree+2))
        values_t=values[t]
        sizes=max(sizes,guard(*values_t.flat,remainder))
        z=np.array([[F(int(v),den) for v in row] for row in values_t[:N]],dtype=object)
        result[t]=(z[:,:N],z[:,N:],remainder,sizes)
    return result

def tests(path):
    cases=[Mode(),Mode(F(1,8),1,F(1,32)),Mode(F(1,8),-1,F(3,8),0),Mode(f=0)]
    groups=[]
    for mode in cases:
        for direction in ['w','f']:
            q,d=generator(mode,direction)
            expected=block_series(q,d)
            timeline=[]
            for t in TIMES:
                prob,tangent,rest,size=expected[t]
                mat=float(t)*q.astype(float)
                ref=expm(mat)
                frechet=expm_frechet(mat,float(t)*d.astype(float),compute_expm=False)
                pf=prob.astype(float);df=tangent.astype(float)
                e=max(np.abs(ref-pf).sum(axis=1))/2
                de=max(np.abs(frechet-df).sum(axis=1))
                need(e<1e-13 and de<1e-13)
                steps=[]
                for J in ORDER:
                    packet=uniform(mode,t,J,direction)
                    a=norm(np.array(packet.rows,dtype=object)-prob)/2
                    b=norm(np.array(packet.tangent,dtype=object)-tangent)
                    # Verify the discrepancy including the independent remainder when t>0.
                    need(a+rest/2<=packet.eps and b+rest<=packet.deps)
                    steps.append(dict(J=J,prob_tv=float(a),prob_cap=float(packet.eps),
                                      tangent_norm=float(b),tangent_cap=float(packet.deps),peak_bits=packet.work_bits))
                timeline.append(dict(t=str(t),independent_remainder=float(rest),peak_bits=size,
                    scipy_tv=float(e),frechet_discrepancy=float(de),orders=steps))
            groups.append(dict(mode=mode.tag(),direction=direction,timeline=timeline))
    birth=uniform(Mode(f=0),direction='f')
    zero=condense(root(birth.rows),lambda m,a,b:m>0)
    rate=condense(root(birth.tangent),lambda m,a,b:m>0)
    need(zero==0 and rate>birth.deps)
    return dict(config=record(),enclosures=groups,
        comparisons=len(groups)*len(TIMES)*len(ORDER),signed_degree=64,
        checks=control(pinned(path)),support_birth=dict(before=0,df=float(rate),abs_cap=float(birth.deps)))

if __name__=='__main__':
    src=Path(sys.argv[1]) if len(sys.argv)==2 else D.parent/'stem.py'
    print(json.dumps(tests(src),separators=(',',':'),sort_keys=True))
