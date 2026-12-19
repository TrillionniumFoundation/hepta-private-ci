"""Independent-precision formula reference; no production-module imports.

Inputs are lifted from their actual binary64 values. Positive roots use
Lambert W; cyclic b and its derivative use the direct closed form. The
boundary value is the high-precision linear intercept, not the native
quotient implementation. No reference function is called before freezing.
"""
from mpmath import mp

PARAMETERS=("drift","diffusion","discount","refractory","reset_level",
            "reward_center","reward_slope","event_cost")

def evaluate(parameters,state):
    original=[float(parameters[name]) for name in PARAMETERS]
    p=[mp.mpf(value) for value in original]
    mu,sigma,rho,r,H,c,a,K=p
    x=[mp.mpf(float(value)) for value in state]
    basis=[mp.matrix([int(i==j) for j in range(8)]) for i in range(8)]
    dmu,dsigma,drho,dr,dH,dc,da,dK=basis
    disc=mp.sqrt(mu*mu+2*sigma*sigma*rho)
    lam=(mu+disc)/(sigma*sigma)
    dlam=(lam*dmu+drho-sigma*lam*lam*dsigma)/disc
    q=mp.exp(-rho*r);epsilon=-mp.expm1(-rho*r)
    dq=-q*(r*drho+rho*dr)
    h=H-c+mu/rho
    dh=dH-dc+dmu/rho-mu*drho/(rho*rho)
    zeta=epsilon*h+rho*K/a;chi=1+lam*zeta
    delta=epsilon*(1+lam*h)+lam*rho*K/a
    dzeta=-dq*h+epsilon*dh+(K/a)*drho+(rho/a)*dK-(rho*K/(a*a))*da
    dchi=dlam*zeta+lam*dzeta
    if delta>0:
        w=mp.lambertw(-q*mp.exp(-chi),0)
        if mp.im(w)!=0: raise ArithmeticError("MP principal root is not real")
        w=mp.re(w);y=chi+w;denominator=1-q*mp.exp(-y)
        dy=(dchi-mp.exp(-y)*dq)/denominator
        b=H-y/lam;db=dH-dy/lam+y*dlam/(lam*lam)
        ddenominator=-mp.exp(-y)*dq+q*mp.exp(-y)*dy
    else:
        w=None;y=delta/epsilon;denominator=epsilon
        b=c-mu/rho-1/lam-rho*K/(a*epsilon)
        db=(dc-dmu/rho+mu*drho/(rho*rho)+dlam/(lam*lam)
            -(K/(a*epsilon))*drho-(rho/(a*epsilon))*dK
            +(rho*K/(a*a*epsilon))*da-(rho*K/(a*epsilon*epsilon))*dq)
        dy=(H-b)*dlam+lam*(dH-db)
        ddenominator=-dq if delta<0 else None
    g=a/rho;dg=da/rho-a*drho/(rho*rho)
    intercept=b-c+mu/rho+1/lam
    A=g*intercept
    dA=intercept*dg+g*(db-dc+dmu/rho-mu*drho/(rho*rho)-dlam/(lam*lam))
    prefactor=g/lam;dprefactor=dg/lam-g*dlam/(lam*lam)
    values={name:[] for name in ("value","surplus","smooth_risk","discounted_first_event","discounted_count")}
    jacobians={name:[] for name in values};state_derivatives={name:[] for name in values}
    derivative_defined=[]
    for point in x:
        margin=point-b;active=margin>0;sp=max(margin,mp.mpf(0));z=lam*sp
        exponential=mp.exp(-z);difference=-mp.expm1(-z);F=mp.expm1(-z)+z
        dz=sp*dlam-lam*db if active else mp.matrix([0]*8)
        C=prefactor*F;P=(1+z)*exponential;U=A+C;N=exponential/denominator
        dC=F*dprefactor+prefactor*difference*dz;dP=-z*exponential*dz;dU=dA+dC
        Cx=g*difference;Px=-lam*z*exponential
        for name,value,derivative,state_derivative in (
            ("value",U,dU,Cx),("surplus",C,dC,Cx),("smooth_risk",P,dP,Px)):
            values[name].append(value);jacobians[name].append(list(derivative));state_derivatives[name].append(state_derivative)
        defined=ddenominator is not None and margin!=0;derivative_defined.append(defined)
        values["discounted_first_event"].append(exponential);values["discounted_count"].append(N)
        if defined:
            dR=-exponential*dz;dN=N*(-dz-ddenominator/denominator)
            Rx=-lam*exponential if active else mp.mpf(0)
            jacobians["discounted_first_event"].append(list(dR));jacobians["discounted_count"].append(list(dN))
            state_derivatives["discounted_first_event"].append(Rx);state_derivatives["discounted_count"].append(Rx/denominator)
        else:
            for name in ("discounted_first_event","discounted_count"):
                jacobians[name].append(None);state_derivatives[name].append(None)
    yp=max(y,mp.mpf(0));root_residual=epsilon*y+q*(mp.expm1(-yp)+yp)-delta
    return {"parameter_binary64_hex":{name:value.hex() for name,value in zip(PARAMETERS,original)},
        "state_binary64_hex":[float(value).hex() for value in state],"physical_parameters":p,
        "lambda":lam,"q":q,"epsilon":epsilon,"delta":delta,"chi":chi,"y":y,"boundary":b,
        "renewal_denominator":denominator,"value_at_boundary":A,
        "boundary_jacobian":list(db),"value_at_boundary_jacobian":list(dA),
        "branch":"positive_gap" if delta>0 else "immediate_cycle",
        "delta_sign":int(mp.sign(delta)),"lambert_w0":w,"successful_lambert_calls":int(delta>0),
        "lambda_residual":sigma*sigma*lam*lam/2-mu*lam-rho,"root_residual":root_residual,
        "values":values,"jacobians":jacobians,"state_derivatives":state_derivatives,
        "physical_event_derivative_defined":derivative_defined}

def strings(value,digits):
    if isinstance(value,dict): return {key:strings(item,digits) for key,item in value.items()}
    if isinstance(value,(tuple,list)): return [strings(item,digits) for item in value]
    if value is None or isinstance(value,(bool,int,str)): return value
    return mp.nstr(value,digits,min_fixed=0,max_fixed=0,strip_zeros=False)
