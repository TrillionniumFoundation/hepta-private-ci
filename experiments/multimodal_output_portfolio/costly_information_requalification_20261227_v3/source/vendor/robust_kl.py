"""Finite fixed-payoff robust KL control; no model, target, or solver imports.

Decimal selects a candidate only. Fraction/log intervals independently admit
its simplex, robust gain, KL budget and supporting-hyperplane objective gap.
"""
from decimal import Decimal, localcontext
from fractions import Fraction as Q
from functools import lru_cache

PRECISION=70
ROOT_STEPS=112
LAMBDA_STEPS=88
MAX_BRACKET=32
PROPOSAL_DENOMINATOR=1<<44
LOG_TERMS=64
LOG_BITS=192
MAX_LOG_POWER=256
INPUT_BITS=512


def validate(mu,p0,lower,upper):
    if not (type(mu) is tuple and 1<=len(mu)<=8 and len(p0)==len(lower)==len(upper)==len(mu)):
        raise ValueError('One to eight fixed finite rows')
    if any(type(v) is not Q or v<=0 for v in mu) or sum(mu)!=1:
        raise ValueError('Positive fixed normalized context law')
    if any(max(abs(v.numerator).bit_length(),v.denominator.bit_length())>INPUT_BITS for v in mu):
        raise ValueError('Bounded exact input words')
    for p,l,u in zip(p0,lower,upper):
        if not (type(p) is tuple and type(l) is tuple and type(u) is tuple
                and 2<=len(p)<=8 and len(p)==len(l)==len(u)):
            raise ValueError('Finite action table')
        if any(type(x) is not Q for x in (*p,*l,*u)) or sum(p)!=1 or min(p)<=0:
            raise ValueError('Exact positive reference support')
        if any(max(abs(x.numerator).bit_length(),x.denominator.bit_length())>INPUT_BITS for x in (*p,*l,*u)):
            raise ValueError('Bounded exact input words')
        if any(not 0<a<=b for a,b in zip(l,u)):
            raise ValueError('Positive finite action loss intervals')


def simplex(p,p0):
    if len(p)!=len(p0) or any(len(a)!=len(b) for a,b in zip(p,p0)):
        raise ValueError('Candidate has same finite domain')
    if any(any(type(x) is not Q or x<0 for x in row) or sum(row)!=1 for row in p):
        raise ValueError('Exact candidate simplices')


def objective(mu,p,p0,lower,upper):
    simplex(p,p0)
    return sum(w*sum((x-y)*(u if x>=y else l) for x,y,l,u in zip(row,base,lo,hi))
               for w,row,base,lo,hi in zip(mu,p,p0,lower,upper))


def witness(p,p0,lower,upper):
    return tuple(tuple(u if x>=y else l for x,y,l,u in zip(row,base,lo,hi))
                 for row,base,lo,hi in zip(p,p0,lower,upper))


@lru_cache(maxsize=65536)
def log_interval(x):
    """Exact range reduction and64 positive atanh terms, with rational tail."""
    if type(x) is not Q or x<=0:raise ValueError('Positive rational log argument')
    k=0;y=x
    while y<1:
        y*=2;k-=1
        if abs(k)>MAX_LOG_POWER:raise ValueError('Fixed log range')
    while y>=2:
        y/=2;k+=1
        if abs(k)>MAX_LOG_POWER:raise ValueError('Fixed log range')
    def series(v):
        z=(v-1)/(v+1);z2=z*z;power=z;total=Q(0)
        for j in range(LOG_TERMS):
            total+=power/(2*j+1);power*=z2
        lo=2*total
        tail=2*power/((2*LOG_TERMS+1)*(1-z2))
        return lo,lo+tail
    a,b=series(y);c,d=series(Q(2))
    lower,upper=(a+k*c,b+k*d) if k>=0 else (a+k*d,b+k*c)
    scale=1<<LOG_BITS
    return (Q((lower*scale).numerator//(lower*scale).denominator,scale),
            Q(-((-upper*scale).numerator//(-upper*scale).denominator),scale))


def kl_interval(mu,p,p0):
    simplex(p,p0);lo=hi=Q(0)
    for w,row,base in zip(mu,p,p0):
        for x,y in zip(row,base):
            if x:
                a,b=log_interval(x/y);lo+=w*x*a;hi+=w*x*b
    return lo,hi


def row_face(base,lower,upper):
    """Exact water-filling face of the piecewise-linear minimum, not a solver."""
    for slope in sorted(set(lower+upper)):
        lo=tuple((p if l<slope else Q(0))+(1-p if u<slope else Q(0))
                 for p,l,u in zip(base,lower,upper))
        hi=tuple((p if l<=slope else Q(0))+(1-p if u<=slope else Q(0))
                 for p,l,u in zip(base,lower,upper))
        if sum(lo)<=1<=sum(hi):return lo,hi,slope
    raise AssertionError('Finite convex action segments cover the simplex')


def minimum_kl_face(base,lo,hi):
    def clipped(k):return tuple(min(b,max(a,k*p)) for p,a,b in zip(base,lo,hi))
    points=sorted({Q(0),*(a/p for p,a in zip(base,lo)),*(b/p for p,b in zip(base,hi))})
    for k in points:
        value=clipped(k)
        if sum(value)==1:return value,k
    for a,b in zip(points,points[1:]):
        mid=(a+b)/2;free=[i for i,p in enumerate(base) if lo[i]<mid*p<hi[i]]
        if not free:continue
        values=clipped(mid);constant=sum(x for i,x in enumerate(values) if i not in free)
        k=(1-constant)/sum(base[i] for i in free)
        if a<k<b:
            value=clipped(k)
            if sum(value)!=1:raise AssertionError('Exact face normalization')
            return value,k
    raise AssertionError('A nonempty closed bounded optimal face has a KL projection')


def lp_solution(mu,p0,lower,upper):
    validate(mu,p0,lower,upper);out=[];faces=[]
    for base,lo,hi in zip(p0,lower,upper):
        a,b,slope=row_face(base,lo,hi);value,k=minimum_kl_face(base,a,b)
        out.append(value);faces.append({'lower':a,'upper':b,'slope':slope,'multiplier_k':k})
    p=tuple(out)
    return {'policy':p,'faces':tuple(faces),'objective':objective(mu,p,p0,lower,upper),
            'delta_critical':kl_interval(mu,p,p0)}


def dec(x):return Decimal(x.numerator)/Decimal(x.denominator)


def penalty_candidate(mu,p0,lower,upper,lam):
    if not lam.is_finite() or lam<=0:raise ValueError('Positive finite Decimal multiplier')
    rows=[];thetas=[];kinks=[];residuals=[]
    for base,lo,hi in zip(p0,lower,upper):
        p=tuple(map(dec,base));l=tuple(map(dec,lo));u=tuple(map(dec,hi))
        left=min(l);right=max(u)
        def values(t):
            return tuple(a*((t-b)/lam).exp() if t<b else
                         a*((t-c)/lam).exp() if t>c else a for a,b,c in zip(p,l,u))
        for _ in range(ROOT_STEPS):
            middle=(left+right)/2
            if sum(values(middle))<1:left=middle
            else:right=middle
        theta=(left+right)/2;raw=values(theta);total=sum(raw)
        if total<=0:raise ArithmeticError('Positive exponential normalization')
        row=tuple(x/total for x in raw)
        rows.append(row);thetas.append(theta);kinks.append(tuple(a<=theta<=b for a,b in zip(l,u)))
        residuals.append(total-1)
    kl=sum(dec(w)*sum(x*(x/dec(y)).ln() for x,y in zip(row,base) if x)
           for w,row,base in zip(mu,rows,p0))
    return tuple(rows),tuple(thetas),tuple(kinks),kl,tuple(residuals)


def rationalize(rows,p0,kinks):
    result=[];den=PROPOSAL_DENOMINATOR
    for row,base,kink in zip(rows,p0,kinks):
        free=[i for i,v in enumerate(kink) if not v]
        if not free:
            result.append(base);continue
        pivot=max(free,key=lambda i:(row[i],-i))
        values=[base[i] if kink[i] else Q(int(row[i]*den),den) for i in range(len(row))]
        values[pivot]=1-sum(v for i,v in enumerate(values) if i!=pivot)
        if min(values)<=0:raise ArithmeticError('Fixed candidate resolution lost support; no automatic widening')
        result.append(tuple(values))
    return tuple(result)


def supporting_lower(mu,p,p0,lower,upper,lam,thetas,delta):
    """A certified convex supporting-hyperplane bound, without exp replay."""
    if lam<0:raise ValueError('Nonnegative Lagrange multiplier')
    result=objective(mu,p,p0,lower,upper)-lam*delta
    for w,row,base,lo,hi,theta in zip(mu,p,p0,lower,upper,thetas):
        if min(row)<=0:raise ValueError('Finite supporting gradient requires positive candidate')
        slopes=tuple(l if x<y else u if x>y else min(u,max(l,theta))
                     for x,y,l,u in zip(row,base,lo,hi))
        entries=[c+lam*log_interval(x/y)[0] for c,x,y in zip(slopes,row,base)]
        result+=w*(min(entries)-sum(x*c for x,c in zip(row,slopes)))
    return result


def solve(mu,p0,lower,upper,delta,eta=Q(4)):
    validate(mu,p0,lower,upper)
    if type(delta) is not Q or delta<0 or type(eta) is not Q or eta<=0:
        raise ValueError('Exact nonnegative KL radius and positive risk parameter')
    if any(max(abs(x.numerator).bit_length(),x.denominator.bit_length())>INPUT_BITS for x in (delta,eta)):
        raise ValueError('Bounded exact radius and risk words')
    lp=lp_solution(mu,p0,lower,upper);lam=None;thetas=None;diagnostic={}
    if delta==0 or lp['objective']==0:
        candidate=p0;kind='reference';lower_bound=Q(0)
    elif delta>=lp['delta_critical'][1]:
        candidate=lp['policy'];kind='minimum_KL_on_LP_face';lower_bound=lp['objective']
    elif delta>=lp['delta_critical'][0]:
        raise ArithmeticError('Radius overlaps fixed log enclosure of delta_critical; no tuning')
    else:
        with localcontext() as context:
            context.prec=PRECISION
            inner=max(delta/2,delta-Q(1,1<<24));target=dec(inner);left=Decimal(0);right=Decimal(1)
            for _ in range(MAX_BRACKET):
                probe=penalty_candidate(mu,p0,lower,upper,right)
                if probe[3]<=target:break
                right*=2
            else:raise ArithmeticError('Fixed lambda bracket exhausted')
            for _ in range(LAMBDA_STEPS):
                mid=(left+right)/2;probe=penalty_candidate(mu,p0,lower,upper,mid)
                if probe[3]>target:left=mid
                else:right=mid
            rows,theta,kink,kl,resid=penalty_candidate(mu,p0,lower,upper,right)
            candidate=rationalize(rows,p0,kink);lam=Q(str(right));thetas=tuple(Q(str(x)) for x in theta)
            diagnostic={'lambda_decimal':str(right),'theta_decimals':tuple(map(str,theta)),
                'normalization_residuals':tuple(map(str,resid)),'KL_decimal_not_certificate':str(kl),
                'inner_radius':inner,'kink_mask':kink}
        kind='positive_lambda';lower_bound=supporting_lower(mu,candidate,p0,lower,upper,lam,thetas,delta)
    f=objective(mu,candidate,p0,lower,upper);kl=kl_interval(mu,candidate,p0)
    if f>0 or kl[1]>delta:raise ArithmeticError('Independent exact adoption gate rejected candidate')
    gain=-f;u0=sum(w*sum(p*u for p,u in zip(row,hi)) for w,row,hi in zip(mu,p0,upper))
    if not 0<=gain<u0:raise ArithmeticError('Positive losses give a finite uniform gain bound')
    gain_lower=-log_interval(1-gain/u0)[1]/eta if gain else Q(0)
    return {'kind':kind,'policy':candidate,'objective':f,'KL_interval':kl,'radius':delta,
        'objective_lower_bound':lower_bound,'certified_optimality_gap_upper':f-lower_bound,
        'uniform_loss_improvement':gain,'reference_loss_upper':u0,
        'entropic_gain_lower':gain_lower,'LP':lp,'numerical_diagnostic':diagnostic,
        'only_fixed_payoff_context_law':True,'production_actor_realizability_claimed':False}
