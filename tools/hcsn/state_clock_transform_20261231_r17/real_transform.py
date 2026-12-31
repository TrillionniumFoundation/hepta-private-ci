"""Real-axis state-clock passage transform with Q192 outward arithmetic.

The caller owns budgets, persistence and resources. Import performs no scientific
work. All scalar model coordinates must be exact int/Fraction (never bool/float).
No special-function library, finite difference, ODE, BP or random path is used.
"""
from fractions import Fraction as F
from math import isqrt

DEN = 1 << 192
N = 64
ZERO = (F(0), F(0))
ONE = (F(1), F(1))
COUNTERS = (
    "interval_add", "interval_sub", "interval_mul", "interval_div",
    "endpoint_roundings", "sqrt_calls", "sqrt_integer_roots",
    "sqrt_bracket_checks", "exp_calls", "exp_point_calls", "exp_terms",
    "exp_squares", "hypergeom_calls", "hypergeom_terms",
    "hypergeom_harmonic_terms", "hypergeom_tail_bounds",
    "family_calls", "transform_calls", "renewal_calls",
)

def require(ok, message):
    if not ok:
        raise ValueError(message)

def exact(value):
    require(type(value) is int or type(value) is F, "Exact real scalar")
    value = F(value)
    require(value.numerator.bit_length() <= 256
            and value.denominator.bit_length() <= 256, "Coordinate bit limit")
    return value

def point(value):
    value = exact(value)
    return (value, value)

def floor(value):
    return F(value.numerator * DEN // value.denominator, DEN)

def ceil(value):
    return F(-((-value.numerator * DEN) // value.denominator), DEN)

class Arithmetic:
    def __init__(self, budget):
        self.budget = budget

    def round(self, lo, hi):
        self.budget.tick("endpoint_roundings", 2)
        require(lo <= hi, "Ordered interval")
        return floor(lo), ceil(hi)

    def add(self, a, b):
        self.budget.tick("interval_add")
        return a[0] + b[0], a[1] + b[1]

    def sub(self, a, b):
        self.budget.tick("interval_sub")
        return a[0] - b[1], a[1] - b[0]

    def mul(self, a, b):
        self.budget.tick("interval_mul")
        products = (a[0]*b[0], a[0]*b[1], a[1]*b[0], a[1]*b[1])
        return self.round(min(products), max(products))

    def div(self, a, b):
        self.budget.tick("interval_div")
        require(b[0] > 0 or b[1] < 0, "Certified nonzero denominator")
        ratios = (a[0]/b[0], a[0]/b[1], a[1]/b[0], a[1]/b[1])
        return self.round(min(ratios), max(ratios))

    def scale(self, a, scalar):
        return self.mul(a, (F(scalar), F(scalar)))

    def widen(self, a, radius):
        require(radius >= 0, "Nonnegative remainder")
        return self.round(a[0]-radius, a[1]+radius)

    def sqrt(self, a, record):
        self.budget.tick("sqrt_calls")
        require(0 <= a[0] <= a[1], "Real nonnegative square root")
        record.update(status="started", input=a, endpoints=[])
        out = []
        for value in a:
            self.budget.tick("sqrt_integer_roots")
            numerator = value.numerator * DEN * DEN
            root = isqrt(numerator // value.denominator)
            exact_root = root*root*value.denominator == numerator
            upper = root if exact_root else root+1
            self.budget.tick("sqrt_bracket_checks", 2)
            require(root*root*value.denominator <= numerator
                    <= upper*upper*value.denominator, "Integer square-root bracket")
            row = {"value":value, "lo":F(root,DEN), "hi":F(upper,DEN),
                   "exact":exact_root}
            record["endpoints"].append(row)
            out.append((row["lo"],row["hi"]))
        result = out[0][0],out[1][1]
        record.update(status="completed", interval=result)
        return result

    def exp_negative_point(self, value, record):
        self.budget.tick("exp_point_calls")
        require(0 <= value <= 16, "Exponential point range [0,16]")
        record.update(status="started", value=value, terms=[], squares=[])
        if value == 0:
            record.update(status="completed", interval=ONE, exact_zero=True)
            return ONE
        z = value/32
        term, partial, upper = ONE, ZERO, None
        for n in range(50):
            self.budget.tick("exp_terms")
            partial = self.add(partial, term)
            record["terms"].append({"n":n, "term":term, "partial":partial})
            if n == 48:
                upper = partial[1]
            if n < 49:
                term = self.scale(term, -z/(n+1))
        result = max(F(0),partial[0]),min(F(1),upper)
        require(result[0] <= result[1], "Alternating exponential enclosure")
        for n in range(5):
            self.budget.tick("exp_squares")
            result = self.mul(result, result)
            require(0 <= result[0] <= result[1] <= 1, "Squared exponential enclosure")
            record["squares"].append({"n":n+1,"interval":result})
        record.update(status="completed", interval=result, exact_zero=False)
        return result

    def exp_negative(self, a, record):
        self.budget.tick("exp_calls")
        require(0 <= a[0] <= a[1] <= 16, "Exponential interval range [0,16]")
        record.update(status="started", input=a, endpoints=[])
        results = []
        for value in a:
            row = {}
            record["endpoints"].append(row)
            results.append(self.exp_negative_point(value,row))
        result = results[1][0],results[0][1]
        record.update(status="completed", interval=result)
        return result

    def hypergeom(self, b, z, record, parameter_derivative=False):
        self.budget.tick("hypergeom_calls")
        require(F(1,2) <= b[0] <= b[1] <= 64, "0F1 real b range [1/2,64]")
        require(z[0] <= z[1], "Ordered 0F1 argument")
        magnitude = max(abs(z[0]),abs(z[1]))
        require(magnitude <= 16, "0F1 argument magnitude at most16")
        require(type(parameter_derivative) is bool, "Explicit derivative mode")
        record.update(status="started", b=b, z=z, order=N,
                      parameter_derivative=parameter_derivative, terms=[])
        term, total, harmonic, derivative = ONE, ZERO, ZERO, ZERO
        majorant = F(1)
        for n in range(N+1):
            self.budget.tick("hypergeom_terms")
            total = self.add(total, term)
            if parameter_derivative and n:
                self.budget.tick("hypergeom_harmonic_terms")
                harmonic = self.add(harmonic,self.div(ONE,self.add(b,point(n-1))))
                derivative = self.sub(derivative,self.mul(term,harmonic))
            record["terms"].append({"n":n,"term":term,"partial":total,
                "majorant_upper":majorant,
                "harmonic":harmonic if parameter_derivative else None,
                "parameter_partial":derivative if parameter_derivative else None})
            if n < N:
                denominator = self.scale(self.add(b,point(n)),n+1)
                term = self.div(self.mul(term,z),denominator)
                exact_majorant = majorant*magnitude/((n+1)*(b[0]+n))
                majorant = self.round(exact_majorant,exact_majorant)[1]
        self.budget.tick("hypergeom_tail_bounds")
        next_exact = majorant*magnitude/((N+1)*(b[0]+N))
        next_upper = self.round(next_exact,next_exact)[1]
        ratio = magnitude/((N+2)*(b[0]+N+1))
        require(0 <= ratio < 1, "Decreasing 0F1 tail ratio")
        radius_exact = next_upper/(1-ratio)
        radius = self.round(radius_exact,radius_exact)[1]
        value = self.widen(total,radius)
        derivative_radius = None
        if parameter_derivative:
            derivative_exact = (next_upper/b[0]) * (
                F(N+1)/(1-ratio)+ratio/(1-ratio)**2)
            derivative_radius = self.round(derivative_exact,derivative_exact)[1]
            derivative = self.widen(derivative,derivative_radius)
        record.update(status="completed", interval=value,
            tail={"next_upper":next_upper,"ratio_upper":ratio,"radius":radius,
                  "parameter_radius":derivative_radius},
            parameter_interval=derivative if parameter_derivative else None)
        return value,derivative if parameter_derivative else None

    def family(self, b, z, record):
        self.budget.tick("family_calls")
        record.update(status="started", b=b, z=z, shifted=[])
        values=[]
        for shift in range(3):
            row={"shift":shift}
            record["shifted"].append(row)
            values.append(self.hypergeom(self.add(b,point(shift)),z,row,shift==0))
        H,Hb=values[0]
        Hz=self.div(values[1][0],b)
        Hzz=self.div(values[2][0],self.mul(b,self.add(b,ONE)))
        record.update(status="completed", H=H, Hb=Hb, Hz=Hz, Hzz=Hzz)
        return {"H":H,"Hb":Hb,"Hz":Hz,"Hzz":Hzz}


def transform(*, beta, diffusion, alpha, scale, shape, q, x, budget, record):
    """Enclose L, spatial derivatives, shape/scale derivatives and tail rate.

    This is a real q>0 primitive. Complex inversion and changing-input dynamics
    are outside this routine. record receives every completed local prefix.
    """
    budget.tick("transform_calls")
    beta,D,alpha,s,theta,q,x = map(exact,
        (beta,diffusion,alpha,scale,shape,q,x))
    require(beta>0 and D>0 and alpha>0 and s>0 and q>0 and x>=0
            and abs(theta)<1, "Positive diffusion/drift/clock and real Laplace domain")
    record.update(status="started", parameters={"beta":beta,"D":D,"alpha":alpha,
        "s":s,"theta":theta,"q":q,"x":x}, primitives={})
    A=Arithmetic(budget)
    primitives=record["primitives"]
    def slot(name):
        row={}
        primitives[name]=row
        return row
    gamma=A.sqrt(point(beta*beta+4*D*s*q),slot("gamma"))
    k=A.scale(A.sub(point(beta),gamma),F(1)/(2*D))
    b=A.add(ONE,A.scale(gamma,F(1)/(D*alpha)))
    argument=point(s*q*theta/(D*alpha*alpha))
    attenuation=A.exp_negative(point(alpha*x),slot("state_attenuation"))
    zx=A.mul(argument,attenuation)
    numerator=A.family(b,zx,slot("numerator_family"))
    denominator=A.family(b,argument,slot("denominator_family"))
    require(numerator["H"][0]>0 and denominator["H"][0]>0,
            "Actual positive 0F1 denominator and numerator enclosures")
    prefactor=A.exp_negative(A.scale(k,-x),slot("spatial_prefactor"))
    L=A.mul(prefactor,A.div(numerator["H"],denominator["H"]))
    jx=A.div(numerator["Hz"],numerator["H"])
    j0=A.div(denominator["Hz"],denominator["H"])
    bx=A.div(numerator["Hb"],numerator["H"])
    b0=A.div(denominator["Hb"],denominator["H"])
    spatial_log=A.sub(k,A.scale(A.mul(zx,jx),alpha))
    dx=A.mul(L,spatial_log)
    second_log_form=A.add(
        A.sub(A.mul(k,k),
              A.scale(A.mul(zx,A.mul(A.sub(A.scale(k,2),point(alpha)),jx)),alpha)),
        A.scale(A.mul(A.mul(zx,zx),A.div(numerator["Hzz"],numerator["H"])),alpha*alpha))
    dxx=A.mul(L,second_log_form)
    shape_log=A.scale(A.sub(A.mul(attenuation,jx),j0),s*q/(D*alpha*alpha))
    dshape=A.mul(L,shape_log)
    scale_log=A.add(
        A.add(A.div(point(-q*x),gamma),
              A.scale(A.div(A.sub(bx,b0),gamma),2*q/alpha)),
        A.scale(A.sub(A.mul(attenuation,jx),j0),q*theta/(D*alpha*alpha)))
    dscale=A.mul(L,scale_log)
    robin=A.scale(spatial_log,-1)
    potential=A.scale(A.add(ONE,A.scale(attenuation,theta)),s*q)
    residual=A.sub(A.sub(A.scale(dxx,D),A.scale(dx,beta)),A.mul(potential,L))
    record.update(status="computed", gamma=gamma, k=k, b=b, argument=argument,
        state_argument=zx, L=L, dx=dx, dxx=dxx, dshape=dshape,
        dscale=dscale, robin=robin, ode_residual=residual,
        exact_shape_zero=theta==0, exact_boundary=x==0)
    require(residual[0] <= 0 <= residual[1], "ODE identity must be enclosed")
    raw_L=L
    if x==0:
        require(L[0] <= 1 <= L[1] and dshape[0] <= 0 <= dshape[1]
                and dscale[0] <= 0 <= dscale[1], "Exact boundary identities enclosed")
        L=ONE
    else:
        L=max(F(0),L[0]),min(F(1),L[1])
        require(L[0] <= L[1], "Probability range intersects numeric enclosure")
    record.update(status="completed", raw_L=raw_L, L=L,
        probability_intersection="exact boundary 1" if x==0 else "[0,1]",
        numerical_qualification_still_required=True)
    return record

def renewal(first, reset, *, h, budget, record):
    """Exact renewal Laplace composition of two completed transform records."""
    budget.tick("renewal_calls")
    h=exact(h)
    require(h>0 and first["status"]==reset["status"]=="completed",
            "Completed transforms and positive physical refractory time")
    f,r=first["parameters"],reset["parameters"]
    keys=("beta","D","alpha","s","theta","q")
    require(all(f[key]==r[key] for key in keys) and r["x"]>0,
            "One fixed dynamics and strictly positive reset")
    q=f["q"]
    record.update(status="started", q=q, h=h, first_x=f["x"], reset_x=r["x"],
                  refractory_exponential={})
    A=Arithmetic(budget)
    delay=A.exp_negative(point(q*h),record["refractory_exponential"])
    ratio=A.mul(delay,reset["L"])
    denominator=A.sub(ONE,ratio)
    require(denominator[0]>0, "Actual renewal denominator lower bound")
    event=A.div(first["L"],denominator)
    mean=A.scale(event,F(1)/q)
    den2=A.mul(denominator,denominator)
    second=A.scale(A.div(A.mul(first["L"],A.add(ONE,ratio)),den2),F(1)/q)
    derivatives={}
    for key in ("dshape","dscale"):
        numerator=A.add(A.mul(first[key],denominator),
                        A.mul(first["L"],A.mul(delay,reset[key])))
        derivatives[key]=A.div(numerator,den2)
    dh=A.scale(A.div(A.mul(first["L"],ratio),den2),-q)
    record.update(status="completed", ratio=ratio, denominator=denominator,
        event_measure_laplace=event, mean_count_laplace=mean,
        second_count_moment_laplace=second,
        event_derivatives=derivatives, event_refractory_derivative=dh,
        variance_laplace_not_obtained_by_subtracting_squared_mean_laplace=True)
    return record
