"""New signed C0 wrapper around unchanged bounded exp/log interval primitives."""
from fractions import Fraction
from .dyadic import I,S
from .words import bounded
from . import profile as P
def point(math,value):
    if type(value) is Fraction:return math.q(value.numerator,value.denominator)
    return math.word(value)
def signed_inverse(math,rhs,a,kappa,trace):
    """a*y+k*y^3=rhs, exact point coefficients, fixed bracket [-2,2]."""
    math.bump('cubic_intervals')
    trace.begin('endpoint-signed-cubic',[rhs.saved(),a.saved(),kappa.saved()])
    if not(-2*S<=rhs.lo<=rhs.hi<=2*S and a.lo==a.hi>=S and kappa.lo==kappa.hi>=0):
        raise ValueError('Signed monotone point cubic domain')
    def poly(y,target):
        n=a.lo*y*S*S+kappa.lo*y*y*y-target*S*S*S
        bounded(n);return n
    results=[]
    for target in (rhs.lo,rhs.hi):
        lo,hi=-2*S,2*S
        if not poly(lo,target)<=0<=poly(hi,target):raise ValueError('Exact initial root bracket')
        decisions=[]
        for j in range(P.ROOT_STEPS):
            math.bump('cubic_endpoint_steps')
            mid=(lo+hi)//2;lower=poly(mid,target)<=0
            decisions.append('1' if lower else '0')
            if lower:lo=mid
            else:hi=mid
            trace.progress([len(results),j+1,format(lo,'x'),format(hi,'x'),''.join(decisions)])
        fl,fh=poly(lo,target),poly(hi,target)
        results.append([format(target,'x'),format(lo,'x'),format(hi,'x'),format(fl,'x'),format(fh,'x'),''.join(decisions)])
        trace.progress(['completed_signed_endpoint',results])
        if not fl<=0<=fh or hi-lo>1:raise ArithmeticError('Exact signed endpoint bracket')
    out=I(int(results[0][1],16),int(results[1][2],16))
    trace.emit('endpoint-signed-cubic',[rhs.saved(),a.saved(),kappa.saved(),results,out.saved()],4096)
    return out
def tanh_squared(math,z,trace):
    """tanh^2 increases with |z|; handle an interval crossing zero."""
    low=0 if z.lo<=0<=z.hi else min(abs(z.lo),abs(z.hi))
    absolute=I(low,max(abs(z.lo),abs(z.hi)))
    e=math.exp(math.scale(absolute,2),trace)
    t=math.div(math.sub(e,I(S,S)),math.add(e,I(S,S)))
    t=I(max(0,t.lo),t.hi)
    result=math.mul(t,t)
    trace.emit('endpoint-tanh-squared',[z.saved(),absolute.saved(),e.saved(),t.saved(),result.saved()],1024)
    return result
def c0(math,children,event,coefficients,trace):
    math.bump('endpoint_C0')
    w=[point(math,x) for x in event['raw_weights']]
    mass=math.total(w);pi=[math.div(x,mass) for x in w]
    xm,xp=[point(math,x) for x in event['increments']]
    span=math.sub(xp,xm)
    mean=math.total(math.mul(p,u) for p,u in zip(pi,children))
    z=math.div(math.sub(children[1],children[0]),span)
    rho,kappa,amplitude=[point(math,x) for x in coefficients]
    a=math.add(I(S,S),rho)
    risk=tanh_squared(math,z,trace)
    rhs=math.sub(mean,math.mul(amplitude,risk))
    value=signed_inverse(math,rhs,a,kappa,trace)
    return value,{'raw_weights':[x.saved() for x in w],'weight_mass':mass.saved(),
        'normalized_weights':[x.saved() for x in pi],'increments':[xm.saved(),xp.saved()],
        'children':[x.saved() for x in children],'mean':mean.saved(),'z':z.saved(),
        'rho':rho.saved(),'a_exact_1_plus_rho':a.saved(),'kappa':kappa.saved(),
        'amplitude':amplitude.saved(),'risk':risk.saved(),'rhs':rhs.saved(),'value':value.saved(),
        'two_atom_regression_identity':'Cov(x,u)/Var(x)=(u_plus-u_minus)/(x_plus-x_minus)'}
def ce(math,values,weights,eta,trace):
    if not values or len(values)!=len(weights):raise ValueError('Fixed nonempty CE support')
    exponentials=[math.exp(math.neg(math.mul(eta,v)),trace) for v in values]
    numerator=math.total(math.mul(w,e) for w,e in zip(weights,exponentials))
    denominator=math.total(weights)
    ln=math.log(numerator,trace);ld=math.log(denominator,trace)
    value=math.neg(math.div(math.sub(ln,ld),eta))
    return value,{'values':[x.saved() for x in values],'positive_weights':[x.saved() for x in weights],
        'exponentials':[x.saved() for x in exponentials],'numerator':numerator.saved(),
        'denominator':denominator.saved(),'log_numerator':ln.saved(),'log_denominator':ld.saved(),'value':value.saved()}
