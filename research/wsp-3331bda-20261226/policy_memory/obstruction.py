"""Farkas-style root-only obstruction for a single shared E6 readout.

The verifier uses exact rational arithmetic on the saved hidden features.
"""
from memory import (roots,inputs,CTX,BASE,MODEL,codec,F,np,json,sys,HERE,
                    sha256,math,Counter)
from scipy.optimize import minimize
TOL=F(1,10**10)
SCALE=1<<52


def dataset():
    rows=[]
    counts=Counter()
    for r in roots(False):
        target=r["target"]
        if target<0:
            counts["random"]+=1
            continue
        counts["deterministic"]+=1
        p,s,y=r["p"],r["s"],r["pred"]
        h=inputs(p,s,y)
        score=[*y["q"][1:4],y["logit"]]
        assert max(abs(h))<=1.
        def add(kind,coeff):
            a=np.outer(coeff,h).ravel()
            b=-sum(F(float(v))*F(float(d)) for v,d in zip(score,coeff))-TOL
            key=(r["kind"],r["idx"],target,kind)
            rows.append((a,b,key,coeff,h))
        legal=[j for j in range(3) if CTX.legal(p,s)[1+j]]
        if target>=4:
            sign=1 if target==5 else -1
            add("label",[0.,0.,0.,sign])
            for j in legal:
                c=[0.,0.,0.,sign]
                c[j]=-2
                add("beat"+str(j),c)
        else:
            a=target-1
            for j in legal:
                if j!=a:
                    c=[0.]*4
                    c[a]=1.;c[j]=-1.
                    add("rank"+str(j),c)
            # tanh(t/2)/t >= 6/(12+t^2), verified analytically in the note.
            bound=F(math.ceil((abs(score[3])+.625*np.linalg.norm(h))*128),128)
            extra=bound-abs(F(score[3]))
            assert extra>=0 and extra**2>=F(25,64)*sum(F(float(v))**2 for v in h)
            d=math.floor(256*6/(12+bound**2))/256
            assert 0<F(d)<=6/(12+bound**2)
            for sign in [1,-1]:
                c=[0.,0.,0.,d*sign]
                c[a]=1.
                add("positive"+str(sign),c)
    return rows,counts


def verify(rows,terms):
    z=[F(0)]*196
    rhs=F(0)
    seen=set()
    for i,k,tag in terms:
        assert type(k) is int and k>0
        assert 0<=i<len(rows) and i not in seen
        seen.add(i)
        row,b,key,coeff,h=rows[i]
        assert tuple(tag)==key
        v=F(k,SCALE)
        rhs+=b*v
        for j,x in enumerate(coeff):
            if x!=0:
                term=v*F(x)
                for k,y in enumerate(h):
                    z[49*j+k]+=F(float(y))*term
    energy=sorted((t*t for t in z),reverse=True)
    total=F(0)
    n=0
    for i,x in enumerate(energy,1):
        total+=x
        if rhs>0 and rhs**2>F(25,64)*total:
            n=i
    return dict(max_excluded_support=n,rhs=float(rhs),all_upper=.625*math.sqrt(float(total)),
                top3_upper=.625*math.sqrt(float(sum(energy[:3]))),
                all_margin_squared=str(rhs**2-F(25,64)*total))


def solve(rows):
    a=np.asarray([r[0] for r in rows])
    b=np.array([float(r[1]) for r in rows])
    def objective(x):
        d=a.T@x
        return .5*(d@d)-b@x,a@d-b
    # This optimizer only proposes multipliers. No claim of convergence.
    opt=minimize(objective,np.zeros(len(rows)),jac=True,bounds=[(0.,None)]*len(rows),
                 method="L-BFGS-B",options={"maxiter":1500,"gtol":1.e-9,"ftol":1.e-14})
    x=opt.x/opt.x.sum()
    terms=[[i,round(float(v)*SCALE),rows[i][2]] for i,v in enumerate(x)
           if round(float(v)*SCALE)>0]
    best=dict(terms=terms,summary=verify(rows,terms),iterations=int(opt.nit),
              optimizer_status=str(opt.message))
    return best


def run(check=False):
    rows,counts=dataset()
    pins={name:sha256((HERE/name).read_bytes()).hexdigest()
          for name in ("obstruction.py","PROTOCOL.md","memory.py")}
    if check:
        saved=json.loads((HERE/"proof.json").read_text())
        assert saved["pins"]==pins and saved["counts"]==counts and saved["constraints"]==len(rows)
        assert verify(rows,saved["terms"])==saved["summary"]
        print(saved["summary"])
    else:
        d=solve(rows)
        print(json.dumps(dict(d,pins=pins,counts=counts,constraints=len(rows)),
                         separators=(",",":"),allow_nan=False))


if __name__=="__main__":
    run("--check" in sys.argv)
