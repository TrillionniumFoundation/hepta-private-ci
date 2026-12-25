"""Independent closed Fourier references; no call into profile or primal kernels."""
import math
from config import T,BETA
from contracts import admit
def reference(theta,context,kind,grid,ledger,store,label,terminal_power=None):
    req=admit(theta,context,16 if grid is None else grid,kind)
    degree=(1 if kind=="ndu" else 2) if terminal_power is None else terminal_power
    if terminal_power is not None and not (degree==3 and grid is None and kind=="external"):
        raise ValueError("only the declared third-moment witness is additional")
    ledger.add("reference_calls")
    store.event("reference_entered",label=label,grid=grid,kind=kind,counts=ledger.snapshot())
    e,b,s,r,h,p=req.theta
    te,tb,ts,tr,th,tp=[ledger.math("tanh",z) for z in (e,b,s,r,h,p)]
    de,db,ds,dr,dh,dp=[1-z*z for z in (te,tb,ts,tr,th,tp)]
    x=context+0.4*te;drift=0.15*tb+0.12*tp
    sigma=0.55+0.08*ts+0.06*tp;reward=0.05*tr-0.02*tp*tp
    alpha=BETA*degree
    dx0=(0.4*de,0.,0.,0.,0.,0.);db0=(0.,0.15*db,0.,0.,0.,0.12*dp)
    ds0=(0.,0.,0.08*ds,0.,0.,0.06*dp);dr0=(0.,0.,0.,0.05*dr,0.,-0.04*tp*dp)
    aa,bb=0.15+0.04*th,0.07-0.02*th
    c={0:1+0j,1:aa/2+0j,-1:aa/2+0j,2:-0.5j*bb,-2:0.5j*bb,3:0.015+0j,-3:0.015+0j}
    dc={k:[0j]*6 for k in c}
    dc[1][4]=dc[-1][4]=0.02*dh;dc[2][4]=0.01j*dh;dc[-2][4]=-0.01j*dh
    base_c=dict(c);base_dc={k:v[:] for k,v in dc.items()}
    for exponent in range(2,degree+1):
        square={k:0j for k in range(-3*exponent,3*exponent+1)}
        dsquare={k:[0j]*6 for k in square}
        for i in c:
            for j in base_c:
                square[i+j]+=c[i]*base_c[j]
                for q in range(6):
                    dsquare[i+j][q]+=dc[i][q]*base_c[j]+c[i]*base_dc[j][q]
        c,dc=square,dsquare
    terms=[];derivative_terms=[[] for _ in range(6)]
    if grid is not None:n=grid*grid//16;dt=T/n;space=2*math.pi/grid
    for k in sorted(c):
        if grid is None:
            damping=ledger.math("exp",-0.5*k*k*sigma*sigma*T)
            angle=k*(x+drift*T)
            factor=damping*complex(ledger.math("cos",angle),ledger.math("sin",angle))
            df=[factor*(1j*k*(dx0[q]+T*db0[q])-T*k*k*sigma*ds0[q]) for q in range(6)]
            eigen=None
        else:
            cosine=ledger.math("cos",k*space);sine=ledger.math("sin",k*space)
            eigen=complex(1+dt*sigma*sigma*(cosine-1)/(space*space),dt*drift*sine/space)
            power=ledger.power(eigen,n);previous=ledger.power(eigen,n-1)
            phase=complex(ledger.math("cos",k*x),ledger.math("sin",k*x))
            factor=power*phase;df=[]
            for q in range(6):
                dl=complex(2*dt*sigma*ds0[q]*(cosine-1)/(space*space),dt*db0[q]*sine/space)
                df.append(phase*(n*previous*dl+power*1j*k*dx0[q]))
        term=c[k]*factor
        terms.append({"mode":k,"coefficient":c[k],"multiplier":factor,
                      "eigenvalue":eigen,"term":term})
        for q in range(6):derivative_terms[q].append(dc[k][q]*factor+c[k]*df[q])
    total=complex(ledger.sum(row["term"].real for row in terms),
                  ledger.sum(row["term"].imag for row in terms))
    exponential=ledger.math("exp",-alpha*reward*T);moment=exponential*total.real
    mg=[exponential*ledger.sum(z.real for z in derivative_terms[q])-alpha*T*dr0[q]*moment
        for q in range(6)]
    store.json(label+"/BEFORE_LOG.json",{"terms":terms,"derivative_terms":derivative_terms,
       "total":total,"moment":moment,"moment_gradient":mg,"input":req.theta,
       "context":context,"criterion":kind,"grid":grid,"work":ledger.snapshot()})
    if not math.isfinite(moment) or moment<=0:raise FloatingPointError("reference moment")
    utility=-ledger.math("log",moment)/alpha
    result={"kind":kind,"grid":grid,"moment":moment,"utility":utility,"moment_gradient":mg,
       "utility_gradient":[-z/(alpha*moment) for z in mg],"imaginary_residual":exponential*total.imag,
       "finite_fourier_degree":3*degree,"terminal_power":degree,"reward":reward,"alpha":alpha}
    ledger.done("reference_calls")
    store.json(label+"/RETURN.json",{"result":result,"work":ledger.snapshot()})
    store.event("reference_return_retained",label=label,counts=ledger.snapshot())
    return result
