"""Evaluate a uniform, real-arithmetic error estimate with FP64 coefficients.

The theoretical inequalities in README.md are exact. This numerical evaluator
uses ordinary floating point, without directed rounding of its extrema.
"""
import sys
sys.dont_write_bytecode=True
import json
from construct import np,arc,blocks,table,solve,scalar_functions,LAMBDA,HERE


def constants(radius):
    # Bound the two equity polynomials, their difference and debt loss
    # by Bernstein control ordinates on every intersecting segment.
    G=1024
    begin=max(0,int(np.floor((.32-radius)*G)))
    end=int(np.ceil((.32+radius)*G))
    v=arc.table.c[:,begin:end,:]
    d,c,b,a=v[0]/G**3,v[1]/G**2,v[2]/G,v[3]
    ordinate=np.stack([a,a+b/3,a+2*b/3+c/3,a+b+c+d])
    slope=G*np.stack([b,b+c,b+2*c+3*d])
    second=G**2*np.stack([2*c,2*c+6*d])
    def magnitude(y):
        return np.max(abs(y),axis=0)
    E=magnitude(ordinate[:,:,:2]).max(1)
    Em=magnitude(ordinate[:,:,0]-ordinate[:,:,1])/2
    Ex=magnitude(slope[:,:,:2]).max(1)
    Exm=magnitude(slope[:,:,0]-slope[:,:,1])/2
    Exx=magnitude(second[:,:,:2]).max(1)
    Px=float(magnitude(slope[:,:,2]).max())
    Pxx=float(magnitude(second[:,:,2]).max())
    B,Bm=arc.B0+arc.DB,arc.DB
    D=arc.B0-arc.DB+ordinate[:,:,:2].min((0,2))
    assert np.min(D)>0
    Cx=B*Ex/D**2
    Cm=(B*Em+E*Bm)/D**2
    Cxx=B*Exx/D**2+2*B*Ex**2/D**3
    Cxm=(Bm*Ex+B*Exm)/D**2+2*Cx*(Bm+Em)/D
    Cmm=2*Cm*(Bm+Em)/D
    return dict(Cx=float(Cx.max()),Cm=float(Cm.max()),Px=Px,
                HC=float((Cxx+2*Cxm+Cmm).max()),HP=Pxx)


def memory(T,delta):
    # Scalar-input bank. Parallel banks share these bounds.
    C=constants(.01)
    A,B,W,H,powers=blocks(T)
    e=np.zeros_like(B)
    readings=[]
    for t in range(T):
        z=delta*np.sum(abs(powers[:,:t]),1)+e
        x,_,m=np.split(z,3)
        assert max(x.max(),m.max())<=.01
        c=.5*C["HC"]*np.maximum(x,m)**2
        p=.5*C["HP"]*x*x
        drive=abs(W)@m
        drive[0]+=delta/LAMBDA
        rs=.304*c+.247*p+.171*drive**3/3
        ra=.0988*p
        e=abs(A)@e+np.r_[rs,ra,2.6*rs]
        X=delta*np.sum(abs(powers[:T,:t+1]),1)+e[:T]
        e[2*T:]+=.65*(4*X)**3/3
        readings.append(float(np.max(abs(np.linalg.inv(H))@e[2*T:]/delta)))
    return max(readings)


def envelope(T,slope):
    C=constants(1.90)
    a=.62+.304*C["Cx"]+.247*C["Px"]
    b=.304*C["Cm"]
    L=np.array([[a,.38,b],[.0988*C["Px"],.848,0.],[2.6*a,.988,.35+2.6*b]])
    pulse=np.array([.171,0.,LAMBDA])
    D=slope*pulse
    E=2*slope**2*pulse
    E[2]+=20.8*D[0]**2
    gate=pulse.copy()
    levels=[]
    for j in range(T):
        levels.append([float(D[2]),float(E[2]),float(gate[2])])
        ch=C["HC"]*max(D[0],D[2])**2
        ph=C["HP"]*D[0]**2
        r=.304*ch+.247*ph
        D=L@D
        E=L@E+np.array([r,.0988*ph,2.6*r])
        E[2]+=20.8*D[0]**2
        gate=L@gate+pulse
    return np.array(levels)


def ideal_uniform(spec,off,segments):
    dirs,targets,slopes,offsets,alpha=spec
    T,N,num,k=alpha.shape
    upper=np.zeros((T,num,k))
    grid=np.linspace(-1.,1.,segments+1)
    for z in np.array_split(grid,1+segments//512):
        A=table(T,z,slopes,offsets,off)
        y=np.einsum("tbsn,snrk->tbrk",A,alpha,optimize=True)
        want=scalar_functions(z)[None,:,None,:]*targets.transpose(1,0,2)[:,None]
        upper=np.maximum(upper,np.max(abs(y-want),1))
    L=envelope(T,max(abs(slopes)))
    # Interpolate each one-dimensional residual between its grid values.
    # Bound second derivatives by the chain rule, then sum over directions.
    second=abs(targets.transpose(1,0,2))*np.array([2.,np.pi**2,0.])
    gradient=np.zeros_like(second)
    for t in range(T):
        for j in range(t+1):
            w=abs(alpha[j]).sum(0)
            second[t]+=L[t-j,1]*w
            gradient[t]+=L[t-j,0]*w
    interpolation=second/(2*segments**2)
    return (upper.sum(1),interpolation.sum(1),gradient.sum(1),
            L[-1,2]*2*abs(alpha).sum((0,1,2)))


def evaluate(delta_values=(1.e-4,1.e-6,1.e-8,1.e-10),segments=16384):
    T=3
    spec=solve(T,32,3.)
    grid,interp,grad,gate=ideal_uniform(spec,-1.,segments)
    out=dict(segments=segments,local=constants(.01),global_constants=constants(1.9),
             grid_estimate=grid.tolist(),interpolation=interp.tolist(),runs=[])
    for delta in delta_values:
        eps=memory(T,delta)
        pre=3.*(1+eps)+3.*1.25
        gate_leak=gate*2.*np.exp(-2*(32.-pre))
        estimate=grid+interp+grad*eps+gate_leak
        out["runs"].append(dict(delta=delta,history=eps,gate_max=float(gate_leak.max()),
                                memory_effect_max=float(grad.max()*eps),total=float(estimate.max())))
    return out


if __name__=="__main__":
    out=evaluate()
    print(out)
    (HERE/"bounds.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
