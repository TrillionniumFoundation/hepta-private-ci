"""Two-state recurrence and independent credit algorithms."""
from fractions import Fraction as F

def forward(theta, controls, coupling=(0.20,-0.15), initial=(0,0)):
    states=[tuple(initial)]
    for u in controls:
        a,b=states[-1]
        states.append((theta[0]*a+coupling[0]*b+u[0],
                       coupling[1]*a+theta[1]*b+u[1]))
    return states

def terminal_loss(state,target):
    return sum((a-b)**2 for a,b in zip(state,target))/2

def full_sensitivity(theta,states,target,coupling):
    e00=e01=e10=e11=theta[0]*0
    for a,b in states[:-1]:
        e00,e01,e10,e11=(theta[0]*e00+coupling[0]*e10+a,
                       theta[0]*e01+coupling[0]*e11,
                       coupling[1]*e00+theta[1]*e10,
                       coupling[1]*e01+theta[1]*e11+b)
    error=tuple(a-b for a,b in zip(states[-1],target))
    return error[0]*e00+error[1]*e10,error[0]*e01+error[1]*e11

def gradient(theta,controls,target,method,coupling=(0.20,-0.15),initial=(0,0)):
    states=forward(theta,controls,coupling,initial)
    error=tuple(a-b for a,b in zip(states[-1],target))
    g=[theta[0]*0,theta[0]*0]
    if method in ("exact_adjoint","shared_broadcast"):
        lam=error
        for a,b in reversed(states[:-1]):
            message=lam if method=="exact_adjoint" else ((lam[0]+lam[1])/2,)*2
            g[0]+=a*message[0]
            g[1]+=b*message[1]
            lam=(theta[0]*lam[0]+coupling[1]*lam[1],
                 coupling[0]*lam[0]+theta[1]*lam[1])
    elif method=="diagonal_eligibility":
        e=[theta[0]*0,theta[0]*0]
        for a,b in states[:-1]:
            e=[theta[0]*e[0]+a,theta[1]*e[1]+b]
        g=[error[i]*e[i] for i in range(2)]
    elif method=="one_step":
        g=[error[i]*states[-2][i] for i in range(2)]
    else:
        raise ValueError("Unknown credit method")
    return terminal_loss(states[-1],target),tuple(g),full_sensitivity(theta,states,target,coupling)

def exact_checks():
    cases=[]
    for length in (1,2,4,7):
        theta,coupling=(F(1,3),F(-1,4)),(F(1,5),F(-1,7))
        initial=(F(length,9),F(1-length,8))
        controls=[(F(t-length,11),F(t+1,13)) for t in range(length)]
        loss,actual,expected=gradient(theta,controls,(F(3,8),F(-2,9)),"exact_adjoint",coupling,initial)
        if actual!=expected:
            raise AssertionError("Exact adjoint/sensitivity mismatch")
        cases.append({"horizon":length,"loss":str(loss),"adjoint":list(map(str,actual)),
                      "forward_sensitivity":list(map(str,expected)),"equal":True})
    theta,controls,target=(F(0),F(0)),[(F(0),F(0))],(F(-2),F(1))
    coupling,initial=(F(0),F(0)),(F(1),F(2))
    _,exact,_=gradient(theta,controls,target,"exact_adjoint",coupling,initial)
    _,shared,_=gradient(theta,controls,target,"shared_broadcast",coupling,initial)
    if exact!=(F(2),F(-2)) or shared!=(F(1,2),F(1)):
        raise AssertionError("Counterexample gradient mismatch")
    counterexample=[]
    for eta in (F(1,100),F(1,10),F(1,2)):
        observed={}
        for name,g in (("exact",exact),("shared",shared)):
            observed[name]=terminal_loss(forward(tuple(-eta*x for x in g),controls,coupling,initial)[-1],target)
        if observed["shared"]!=F(5,2)+eta+F(17,8)*eta**2:
            raise AssertionError("Shared-loss formula mismatch")
        if observed["exact"]!=F(5,2)-8*eta+10*eta**2:
            raise AssertionError("Exact-loss formula mismatch")
        if not observed["exact"]<F(5,2)<observed["shared"]:
            raise AssertionError("Strict descent/ascent mismatch")
        counterexample.append({"eta":str(eta),**{k:str(v) for k,v in observed.items()}})
    return {"rational_trajectory_checks":cases,"shared_ascent_counterexample":counterexample,
            "scope":"The telescoping argument, not finite checks, proves the general identity"}
