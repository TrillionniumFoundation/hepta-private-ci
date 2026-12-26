"""Outward interval curvature bounds plus an analytic third-derivative bound."""
import hashlib
import json
from pathlib import Path
from time import perf_counter
import mpmath as mp

mp.mp.dps=90
mp.iv.dps=60
iv=mp.iv


def lower(x):
    return mp.make_mpf(x._mpi_[0])


def upper(x):
    return mp.make_mpf(x._mpi_[1])


def point(x):
    return iv.mpf([x,x])


def magnitude(x):
    return max(abs(lower(x)),abs(upper(x)))


def normal_at(t):
    """Normal CDF at an exact endpoint; interval rounding and series remainder retained."""
    if abs(t)>5:
        raise ValueError("normal series qualification is restricted to |t|<=5")
    x=point(t)
    term,total=x,x
    for n in range(99):
        term=-term*x*x*(2*n+1)/(2*(n+1)*(2*n+3))
        total+=term
    next_term=-term*x*x*199/(2*100*201)
    remainder=magnitude(next_term)
    return point(mp.mpf('.5'))+(total+iv.mpf([-remainder,remainder]))/iv.sqrt(2*iv.pi)


def normal(x):
    lo,hi=normal_at(lower(x)),normal_at(upper(x))
    return iv.mpf([lower(lo),upper(hi)])


class IntervalShape:
    def __init__(self):
        contract=json.loads(Path(__file__).resolve().parents[1].joinpath("CURVES.json").read_text())["physical_contract"]
        self.r,self.delta,self.sigma,self.alpha,self.tax,self.c,self.q,self.b=[iv.mpf(str(contract[name]))
            for name in ["r","delta","financial_sigma","alpha","tax","coupon","q","boundary"]]
        self.D=self.sigma**2/2
        self.m=self.r-self.delta-self.D
        self.a=self.m/(2*self.D)
        self.z=iv.sqrt(self.a**2+self.r/self.D)
        self.eta,self.gamma=self.z-self.a,self.z+self.a
        self.root=iv.sqrt(self.a**2+self.q/self.D)
        self.kappa,self.rho=iv.mpf('.4'),iv.mpf('.7')
        self.constants={}
        for value in [self.root,-self.root,self.z,-self.z]:
            self.constants[str(value)]=normal(-value*self.sigma)

    def integral(self,p,x):
        c=p+self.a
        common=iv.exp(self.r-self.q)*(normal(-c*self.sigma)-normal(-x/self.sigma-c*self.sigma))
        total=iv.mpf(0)
        for w in [self.root,-self.root]:
            k=c-w
            total+=(self.constants[str(w)]-iv.exp(-k*x)*normal(-x/self.sigma-w*self.sigma)-common)/k
        return total

    def values(self,x):
        cost=(1-self.tax)*self.c
        def source(p):
            h=lambda a:(1-iv.exp(-a*x))/a
            return self.delta*self.b*h(p-1)-cost*h(p)-(1-self.alpha*self.b)*self.integral(p,x)
        minus,plus=iv.exp(-self.gamma*x)*source(-self.gamma),iv.exp(self.eta*x)*source(self.eta)
        den=self.D*(self.eta+self.gamma)*self.b
        a=(minus-plus)/den
        ap=(-self.gamma*minus-self.eta*plus)/den
        hit=sum(iv.exp((w-self.a)*x)*normal(-x/self.sigma-w*self.sigma) for w in [self.root,-self.root])
        cash=self.delta*iv.exp(x)-cost/self.b-(1/self.b-self.alpha)*hit
        app=(self.r*a-self.m*ap-cash)/self.D
        pi=iv.exp(-self.gamma*x)
        return (self.kappa*a+self.rho*pi,self.kappa*ap-self.rho*self.gamma*pi,
                self.kappa*app+self.rho*self.gamma**2*pi)

    def third_derivative_bound(self):
        top=iv.mpf('.8')
        hit_bound=iv.mpf(0);slope_bound=iv.mpf(0)
        for w in [self.root,-self.root]:
            c=w-self.a
            e=iv.exp(point(max(mp.mpf(0),upper(c)))*top)
            hit_bound+=e
            slope_bound+=e*(point(magnitude(c))+1/(self.sigma*iv.sqrt(2*iv.pi)))
        cash=self.delta*iv.exp(top)+(1-self.tax)*self.c/self.b+(1/self.b-self.alpha)*hit_bound
        cash_prime=self.delta*iv.exp(top)+(1/self.b-self.alpha)*slope_bound
        equity=cash*((1-iv.exp(-self.gamma*top))/self.gamma+(iv.exp(self.eta*top)-1)/self.eta)/(self.D*(self.eta+self.gamma))
        equity_prime=cash*(iv.exp(self.eta*top)-iv.exp(-self.gamma*top))/(self.D*(self.eta+self.gamma))
        equity_second=(self.r*equity+point(magnitude(self.m))*equity_prime+cash)/self.D
        equity_third=(self.r*equity_prime+point(magnitude(self.m))*equity_second+cash_prime)/self.D
        return self.kappa*equity_third+self.rho*self.gamma**3


def run():
    here=Path(__file__).resolve().parent
    out=here/"CONVEXITY.json"
    if out.exists():
        raise FileExistsError("fresh interval evidence required")
    started=perf_counter()
    shape=IntervalShape()
    bound=upper(shape.third_derivative_bound())
    points=[]
    for j in range(401):
        x=iv.mpf(j)/500
        value=shape.values(x)[2]
        points.append(dict(x=str(mp.mpf(j)/500),lower=str(lower(value)),upper=str(upper(value))))
        if j%100==0:
            print(json.dumps({"completed_grid_point":j,"curvature_lower":str(lower(value))}),flush=True)
    point_min=min(mp.mpf(row["lower"]) for row in points)
    global_lower=point_min-bound/1000
    assert global_lower>0
    left,right=shape.values(iv.mpf(0))[1],shape.values(iv.mpf('.8'))[1]
    assert upper(left)<0 and lower(right)>0
    lo,hi=mp.mpf(0),mp.mpf('.8')
    for _ in range(50):
        mid=(lo+hi)/2
        sign=shape.values(point(mid))[1]
        if upper(sign)<0:
            lo=mid
        elif lower(sign)>0:
            hi=mid
        else:
            raise ArithmeticError("minimizer sign enclosure unresolved")
    root_interval=iv.mpf([lo,hi])
    threshold,_,curvature=shape.values(root_interval)
    report=dict(schema="hepta.hcsn.force-shape.interval-convexity.v1",status="passed",seconds=perf_counter()-started,
        interval_dps=60,normal_series_terms=100,grid_intervals=400,
        global_third_derivative_upper=str(bound),grid_curvature_min_lower=str(point_min),
        global_curvature_lower=str(global_lower),grid=points,
        derivative_at_zero=[str(lower(left)),str(upper(left))],derivative_at_top=[str(lower(right)),str(upper(right))],
        minimum_location=[str(lo),str(hi)],minimum_value=[str(lower(threshold)),str(upper(threshold))],
        minimum_curvature=[str(lower(curvature)),str(upper(curvature))],
        source_sha256={name:hashlib.sha256((here/name).read_bytes()).hexdigest() for name in ["convexity.py","PROTOCOL.json"]},
        fixed_financial_contract_sha256=hashlib.sha256(here.parent.joinpath("CURVES.json").read_bytes()).hexdigest())
    out.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k not in ["grid","source_sha256"]},indent=2))


if __name__=="__main__":
    run()
