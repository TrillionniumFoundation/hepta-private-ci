"""One explicit convex objective, three optimizers, and an exact lower bound.

f(d) = ridge/2*||d||^2 + 1/2*sum(max(b-A d,0)^2), ||d||<=radius.
The direct method solves active quadratic subproblems, then minimizes along
the resulting feasible segment. It uses analytic first/second order values
inside a convex solver; it is not claimed to use no derivatives whatsoever.
No network backward, autodiff, world, Actor, or checkpoint code is imported.
"""
from fractions import Fraction as F
import math
import time
import numpy as np

RIDGE=F(1,65536)
RADIUS=F(708199901541993,1125899906842624)
ANCHOR_MARGIN=F(1,4096)
DIRECT_STEPS=64
FIRST_ORDER_STEPS=4096
ADAM_RATE=1/64
ADAM_BETA1=0.9
ADAM_BETA2=0.999
ADAM_EPS=1e-8
INNER_BISECTIONS=96
CONTRACTION=1-2.0**-40


class Objective:
    def __init__(self,A,b,ridge=RIDGE,radius=RADIUS):
        self.A=np.asarray(A,dtype=np.float64)
        self.b=np.asarray(b,dtype=np.float64)
        self.ridge=float(ridge);self.radius=float(radius)
        assert self.A.ndim==2 and self.b.shape==(len(self.A),)
        assert np.all(np.isfinite(self.A)) and np.all(np.isfinite(self.b))
        assert self.ridge>0 and self.radius>0
        self.limit=self.radius*CONTRACTION
        self.counts={'forward_matvecs':0,'transpose_matvecs':0,'eigendecompositions':0,
                     'linear_system_solves':0,'gradient_updates':0,'quadratic_steps':0,
                     'line_minimizations':0,'backtracking_checks':0}

    def residual(self,d):
        self.counts['forward_matvecs']+=1
        return self.b-self.A@d

    def value(self,d):
        r=np.maximum(self.residual(d),0)
        return float((self.ridge*np.dot(d,d)+np.dot(r,r))/2)

    def value_gradient(self,d):
        r=np.maximum(self.residual(d),0)
        self.counts['transpose_matvecs']+=1
        return float((self.ridge*np.dot(d,d)+np.dot(r,r))/2),self.ridge*d-self.A.T@r

    def project(self,d):
        norm=float(np.linalg.norm(d))
        return d.copy() if norm<=self.limit else d*(self.limit/norm)


def quadratic_ball(H,c,radius,counts):
    """min .5*x'Hx-c'x on a common Euclidean ball, positive H."""
    values,Q=np.linalg.eigh(H)
    counts['eigendecompositions']+=1
    assert np.min(values)>0
    projected=Q.T@c
    def coordinates(mu):
        return projected/(values+mu)
    mu=0.0
    if np.linalg.norm(coordinates(0.0))>radius:
        lo=0.0;hi=max(1.0,float(np.linalg.norm(c))/radius)
        assert np.linalg.norm(coordinates(hi))<=radius
        for _ in range(INNER_BISECTIONS):
            mid=(lo+hi)/2
            if np.linalg.norm(coordinates(mid))>radius:
                lo=mid
            else:
                hi=mid
        mu=hi
    x=Q@coordinates(mu)
    norm=float(np.linalg.norm(x))
    if norm>radius:
        x*=radius/norm
    counts['linear_system_solves']+=1
    return x,mu


def segment_minimum(objective,x,d):
    """Exact piecewise-quadratic line structure, evaluated in F64.

    All active-set breakpoints on [0,1] are accounted for. Endpoint and
    neighboring-rounding checks minimize floating evaluation ambiguity.
    """
    objective.counts['line_minimizations']+=1
    r=objective.residual(x)
    v=objective.A@d;objective.counts['forward_matvecs']+=1
    active=(r>0)|((r==0)&(v<0))
    derivative=objective.ridge*float(x@d)-float(r[active]@v[active])
    curvature=objective.ridge*float(d@d)+float(v[active]@v[active])
    events={}
    for u,z in zip(r,v):
        if z==0:
            continue
        t=float(u/z)
        if 0<t<1:
            events[t]=events.get(t,0.0)+(z*z if z<0 else -z*z)
    left=0.0;chosen=0.0 if derivative>=0 else None
    if chosen is None:
        for right in sorted(events)+[1.0]:
            next_derivative=derivative+curvature*(right-left)
            if next_derivative>=0 and curvature>0:
                chosen=max(left,min(right,left-derivative/curvature));break
            derivative=next_derivative
            if right==1:
                chosen=1.0;break
            curvature+=events[right]
            # Cancellation can leave a tiny negative estimate. The ridge
            # contribution is a mathematically valid positive floor.
            curvature=max(curvature,objective.ridge*float(d@d))
            left=right
    probes={0.0,1.0,float(chosen),max(0.0,float(np.nextafter(chosen,-np.inf))),
            min(1.0,float(np.nextafter(chosen,np.inf)))}
    ranked=[(objective.value(x+t*d),t) for t in sorted(probes)]
    value,t=min(ranked,key=lambda row:(row[0],row[1]))
    return x+t*d,value,t


def direct(A,b,steps=DIRECT_STEPS,ridge=RIDGE,radius=RADIUS):
    start=time.process_time();objective=Objective(A,b,ridge,radius)
    x=np.zeros(objective.A.shape[1]);value=objective.value(x);history=[value]
    reason='iteration_cap';mu=0.0
    for iteration in range(steps):
        residual=objective.residual(x);active=residual>0
        block=objective.A[active]
        H=objective.ridge*np.eye(len(x))+block.T@block
        c=block.T@objective.b[active]
        proposed,mu=quadratic_ball(H,c,objective.limit,objective.counts)
        direction=proposed-x
        if not np.any(direction):
            reason='unchanged_quadratic_solution';break
        new,value_new,t=segment_minimum(objective,x,direction)
        assert value_new<=value
        objective.counts['quadratic_steps']+=1
        if t==0 or np.array_equal(new,x):
            reason='no_representable_descent';break
        x,value=new,value_new;history.append(value)
        _,gradient=objective.value_gradient(x)
        normal=(max(0.0,-float(gradient@x)/max(float(x@x),np.finfo(float).tiny))
                if np.linalg.norm(x)>=objective.limit*(1-2.0**-30) else 0.0)
        residual_norm=float(np.linalg.norm(gradient+normal*x))
        if residual_norm<=2.0**-40*(1+np.linalg.norm(gradient)):
            reason='small_stationarity_residual';break
    return x,{'method':'active_quadratic','value':value,'history':history,'termination':reason,
        'last_subproblem_mu':mu,'counts':objective.counts,'CPU_seconds':time.process_time()-start}


def adam(A,b,steps=FIRST_ORDER_STEPS,ridge=RIDGE,radius=RADIUS):
    start=time.process_time();objective=Objective(A,b,ridge,radius)
    x=np.zeros(objective.A.shape[1]);first=np.zeros_like(x);second=np.zeros_like(x)
    best=x.copy();best_value=objective.value(x);best_step=0
    for step in range(1,steps+1):
        _,gradient=objective.value_gradient(x)
        first=ADAM_BETA1*first+(1-ADAM_BETA1)*gradient
        second=ADAM_BETA2*second+(1-ADAM_BETA2)*gradient*gradient
        update=(first/(1-ADAM_BETA1**step))/(np.sqrt(second/(1-ADAM_BETA2**step))+ADAM_EPS)
        x=objective.project(x-ADAM_RATE*update)
        objective.counts['gradient_updates']+=1
        value=objective.value(x)
        if value<best_value:
            best,best_value,best_step=x.copy(),value,step
    return best,{'method':'head_adam','value':best_value,'best_step':best_step,
        'steps':steps,'counts':objective.counts,'CPU_seconds':time.process_time()-start}


def accelerated(A,b,steps=FIRST_ORDER_STEPS,ridge=RIDGE,radius=RADIUS):
    start=time.process_time();objective=Objective(A,b,ridge,radius)
    gram=objective.A.T@objective.A
    L=(objective.ridge+float(np.linalg.eigvalsh(gram)[-1]))*(1+2.0**-30)
    objective.counts['eigendecompositions']+=1
    x=np.zeros(objective.A.shape[1]);y=x.copy();t=1.0
    best=x.copy();best_value=objective.value(x);best_step=0;restarts=0
    for step in range(1,steps+1):
        fy,gradient=objective.value_gradient(y)
        for _ in range(32):
            z=objective.project(y-gradient/L);difference=z-y
            fz=objective.value(z)
            majorant=fy+float(gradient@difference)+L*float(difference@difference)/2
            objective.counts['backtracking_checks']+=1
            if fz<=majorant+64*np.finfo(float).eps*max(1,abs(fy),abs(fz)):
                break
            L*=2
        else:
            raise ArithmeticError('APG majorization did not qualify')
        objective.counts['gradient_updates']+=1
        if fz<best_value:
            best,best_value,best_step=z.copy(),fz,step
        next_t=(1+math.sqrt(1+4*t*t))/2
        next_y=z+(t-1)/next_t*(z-x)
        if float((y-z)@(z-x))>0:
            next_t=1.0;next_y=z.copy();restarts+=1
        x,y,t=z,next_y,next_t
    return best,{'method':'accelerated_projected_gradient','value':best_value,'best_step':best_step,
        'steps':steps,'final_L':L,'restarts':restarts,'counts':objective.counts,
        'CPU_seconds':time.process_time()-start}


def exact_certificate(A,b,delta,ridge=RIDGE,radius=RADIUS):
    """Preserve Fraction realized differences; do not first round them to F64.

    Strong convexity gives, for any mu>=0:
    optimum >= f(d)+mu/2*(||d||²-R²)-||grad f(d)+mu*d||²/[2(ridge+mu)].
    This applies to the compiled hinge objective, not model J or Actor scores.
    """
    x=[v if isinstance(v,F) else F(float(v)) for v in delta]
    A=np.asarray(A,dtype=np.float64);b=np.asarray(b,dtype=np.float64)
    assert A.ndim==2 and A.shape==(len(b),len(x))
    assert np.all(np.isfinite(A)) and np.all(np.isfinite(b))
    ridge=F(ridge);radius=F(radius)
    norm=sum((v*v for v in x),F(0));value=ridge*norm/2
    gradient=[ridge*v for v in x];active=0
    for row,offset in zip(np.asarray(A),np.asarray(b)):
        terms=[(i,F(float(v))) for i,v in enumerate(row) if v!=0]
        residual=F(float(offset))-sum((v*x[i] for i,v in terms),F(0))
        if residual>0:
            active+=1;value+=residual*residual/2
            for i,v in terms:
                gradient[i]-=residual*v
    choices={F(0)}
    dual_vector=[ridge*v-g for g,v in zip(gradient,x)]
    dual_norm=sum((v*v for v in dual_vector),F(0))
    dual_tau=max(0.0,math.sqrt(float(dual_norm))/float(radius)-float(ridge))
    choices.add(F(dual_tau))
    if norm:
        choices.add(max(F(0),-sum((g*v for g,v in zip(gradient,x)),F(0))/norm))
    bounds=[]
    for mu in choices:
        residual=sum(((g+mu*v)**2 for g,v in zip(gradient,x)),F(0))
        lower=value+mu*(norm-radius*radius)/2-residual/(2*(ridge+mu))
        bounds.append((lower,mu,residual))
    lower,mu,residual=max(bounds,key=lambda row:(row[0],-row[1]))
    # Algebraic identity with the common Fenchel dual at y=hinge is checked
    # independently of the stationarity-residual expression above.
    dual_constant=sum((v*g for v,g in zip(x,dual_vector)),F(0))+value-ridge*norm/2
    dual_lower=dual_constant-dual_norm/(2*(ridge+mu))-mu*radius*radius/2
    assert lower==dual_lower
    feasible=norm<=radius*radius
    if feasible:
        assert value>=lower
    return {'objective':value,'lower_bound':lower,'gap_upper_bound':value-lower if feasible else None,
        'norm_squared':norm,'radius_squared':radius*radius,'feasible':feasible,
        'mu':mu,'stationarity_residual_squared':residual,'active_hinges':active,
        'Fenchel_dual_exact_match':True,'dual_tau_proposal':F(dual_tau),
        'scope':'compiled finite F64 coefficient convex hinge program only'}
