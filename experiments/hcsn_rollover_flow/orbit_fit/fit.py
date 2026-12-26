"""Identify a five-parameter autonomous active oscillator from one scalar quote."""
from dataclasses import replace
from pathlib import Path
import argparse
import json
import numpy as np
from scipy.integrate import solve_ivp
from scipy.interpolate import CubicHermiteSpline, CubicSpline
from scipy.optimize import brentq
from scipy.special import roots_legendre

from theory.contact import match, debt
from moving.kernel import Moving

HERE = Path(__file__).resolve().parent
DEFAULT = np.array([1.,1.,.03,1.,.25])
TAU = 2*np.pi
N = 4096
SPLINE = 16384
REPS = 48


class Price:
    """Equity and aggregate debt normalized by matched recovery at contact."""
    def __init__(self, kind, nodes=SPLINE):
        self.kind = kind
        if kind == "active":
            p = self.p = match()
            self.s = p.alpha*p.B
            self.B = p.B
            self.coeff = p.g*p.C/(p.r*(1+p.g))
            assert p.C > p.q*self.s and p.P > self.s
        elif kind == "moving":
            p = self.p = Moving(kappa=.001)
            self.s = p.u
            self.B = p.B
            assert (1+p.kappa*p.b)*p.t.C > p.t.q*p.u
            assert (1+p.kappa*p.b)*p.t.P > p.u
        else:
            raise ValueError(kind)
        grid = np.linspace(0, 1.2, nodes+1)
        c, m, dc, dm = self.direct(grid)
        self.table = CubicHermiteSpline(grid, np.stack((c,m),axis=1),
                                       np.stack((dc,dm),axis=1),extrapolate=False)
        assert np.max(np.abs(self.table(0.)-[0.,1.])) < 1e-12

    def direct(self, x):
        p = self.p
        if self.kind == "active":
            e, dx = p.raw(x)[:2]
            m, dm = debt(p,x)[:2]
            return np.array([e,m,dx,dm])/self.s
        v = p.b*np.exp(x)
        z, dz = p.values(v,1.,gradients=True)
        return np.array([z[0],z[2],dz[0,0]*v,dz[0,2]*v])/self.s

    def probe(self, R, x, eta):
        c, m = self.table(R).T
        if self.kind == "active":
            factor = np.expm1(R)+np.expm1(-self.p.g*R)/self.p.g
        else:
            factor = c
        return m-np.exp(-R), c-eta*np.tanh(x)*factor

    def angular(self, x):
        m = self.table(np.maximum(x,0.))[...,1]
        return np.tanh(1.-np.where(x>0,m,np.exp(x)))

    def quote(self, x, eta):
        if self.kind == "active":
            return self.B-eta*self.s*np.tanh(x)
        p = self.p
        return self.B*(1+p.kappa*p.b*np.exp(x))

    def decode(self, q, eta):
        if self.kind == "active":
            if eta == 0:
                raise ValueError("Constant quotation")
            a = (self.B-q)/(eta*self.s)
            if np.max(abs(a)) >= 1:
                raise ValueError("Quote outside inverse tanh range")
            return np.arctanh(a)
        p = self.p
        if np.min(q) <= self.B:
            raise ValueError("Quote below asymptote")
        return np.log((q/self.B-1)/(p.kappa*p.b))

    def unit(self, eta):
        if self.kind == "active":
            return eta*self.s
        return self.B*self.p.kappa*self.p.b

    def check(self):
        r = np.linspace(.00004,.97,477)
        table = self.table(r).T
        error = float(abs(table-self.direct(r)[:2]).max())
        assert error < 2e-12
        quotes, calls = [], []
        for x, radius in zip(np.linspace(-.6,.6,33),np.linspace(.008,.75,33),strict=True):
            eta = .05
            if self.kind == "active":
                p = match(replace(self.p, tax=self.p.tax+eta*self.s*np.tanh(x)/self.coeff))
                quoted = p.B
                actual = p.raw(radius)[0]/self.s
                assert abs(p.alpha*p.B-self.s) < 1e-11
            else:
                p = self.p
                quoted = p.values(p.b*np.exp(x),1.)[4]
                actual = (1-eta*np.tanh(x))*p.values(p.b*np.exp(radius),1.)[0]/self.s
            quotes.append(abs(quoted-self.quote(x,eta)))
            calls.append(abs(actual-self.probe(radius,x,eta)[1]))
        assert max(quotes)<1e-11 and max(calls)<1e-11
        return dict(base=float(self.B),settlement=float(self.s),spline=error,
                    quote=float(max(quotes)),call=float(max(calls)))


def orbit(p, eta, truth=DEFAULT, inner=False):
    """Numerical shooting in Cartesian coordinates. Never used by the inverse."""
    a,b,d,w,v = truth
    def rhs(t, y):
        x,z = y
        P,D = p.probe(np.hypot(x,z),x,eta)
        g = a*P-b*D-d
        omega = w+v*p.angular(x)
        return g*x-omega*z, g*z+omega*x

    def crossing(t, y):
        return y[1]
    crossing.terminal = 2
    crossing.direction = 1
    def integrate(r, dense=False):
        sol = solve_ivp(rhs, (0.,TAU/(w-abs(v))+.5),[r,0.],method="DOP853",
                        dense_output=dense,rtol=5e-14,atol=2e-15,max_step=.065,events=crossing)
        assert sol.success and len(sol.t_events[0])==2 and sol.y[0,-1]>0
        return sol

    lo,hi = (.01,.025) if inner else (.32,.70)
    r = brentq(lambda x:integrate(x).y[0,-1]-x,lo,hi,xtol=4e-15,rtol=1e-14)
    sol = integrate(r, True)
    assert abs(sol.y[0,-1]-r)<3e-12
    return sol


def samples(p, sol, eta, size=N, phase=.13723):
    """No privileged section at the beginning of the sampled cycle."""
    period = sol.t[-1]
    t = ((np.arange(size)/size+phase)%1)*period
    x,z = sol.sol(t)
    return p.quote(x,eta), period


def periodic(t, y):
    return CubicSpline(t,np.r_[y,y[0]],bc_type="periodic")


xi,wi = roots_legendre(96)
xi,wi = (xi+1)/2, wi/2
freq = np.arange(1,7)[:,None]*np.pi
psi = np.sin(freq*xi)*wi
dpsi = freq*np.cos(freq*xi)*wi


def fit(p, quote, period, eta, modes=None):
    """Input consists solely of the scalar observations, clock and known contract."""
    if period <= 0:
        raise ValueError("Need physical period")
    n = len(quote)
    if modes:
        bands = np.fft.rfft(quote)
        bands[modes+1:] = 0
        quote = np.fft.irfft(bands,n=n)
    x = p.decode(quote, eta)
    t = np.linspace(0,period,n+1)
    curve = periodic(t,x)
    cross = curve.roots(extrapolate=False)
    cross = cross[(cross>=0)&(cross<period)]
    if len(cross)!=2 or not (curve(cross,1).prod()<0):
        raise ValueError("Need exactly two transversal crossings")
    # Phase on [t0,t1] runs from a signed pi/2 through an angle of pi.
    # On [t1,t0+T] use periodic continuation of the antiderivative.
    t0,t1 = cross
    phi0 = -np.sign(curve(t0,1))*np.pi/2
    anti = periodic(t,p.angular(x)).antiderivative()
    total = anti(period)
    def integ(tau):
        return anti(tau%period)+np.floor(tau/period)*total
    clock = np.array([[t1-t0,integ(t1)-integ(t0)],
                      [period-(t1-t0),total-integ(t1)+integ(t0)]])
    w,v = np.linalg.solve(clock,[np.pi,np.pi])
    if w <= abs(v):
        raise ValueError("Recovered angular direction not admissible")
    blocks, responses = [],[]
    for a,b in [(t0,t1),(t1,t0+period)]:
        duration = (b-a)*.76
        u = a+.12*(b-a)+duration*xi
        phi = phi0+w*(u-t0)+v*(integ(u)-integ(t0))
        den = np.cos(phi)
        if np.min(abs(den))<.1:
            raise ValueError("Phase too close to singular observation")
        xq = curve(u%period)
        r = xq/den
        if not np.all((r>0)&(r<=1.2)):
            raise ValueError("Radius outside working interval")
        P,D = p.probe(r,xq,eta)
        blocks.append(duration*psi@np.column_stack([P,-D,-np.ones_like(P)]))
        responses.append(-dpsi@(np.log(r)-np.log(r).mean()))
    design = np.vstack(blocks)
    rhs = np.concatenate(responses)
    theta,_,rank,s = np.linalg.lstsq(design,rhs,rcond=None)
    if rank != 3:
        raise ValueError("No unique finite moment solution")
    return np.r_[theta,w,v],float(s[0]/s[-1]),float(np.linalg.cond(clock)),float(s[-1])


def spectral(p, quote, period, eta):
    """Fit a short Fourier series for log radius by a joint differential residual."""
    n = len(quote)
    t = np.linspace(0,period,n+1)
    x = p.decode(quote,eta)
    sm = np.fft.rfft(quote)
    sm[33:] = 0
    smooth = np.fft.irfft(sm,n=n)
    start = fit(p,smooth,period,eta)[0]
    curve = periodic(t,p.decode(smooth,eta))
    t0 = curve.roots(extrapolate=False)[0]
    x0 = -np.sign(curve(t0,1))*np.pi/2
    total = p.angular(x).mean()
    anti = periodic(t,p.angular(x)-total).antiderivative()
    phase = x0+TAU*(t[:-1]-t0)/period
    swing = anti(t[:-1])-anti(t0)
    # Fit all samples. The period gives w = 2*pi/T - v*mean(U).
    modes = 9
    freq = (TAU/period)*np.arange(1,modes+1)
    z = t[:-1,None]*freq
    basis = np.column_stack((np.ones(n),np.cos(z),np.sin(z)))
    deriv = np.column_stack((np.zeros(n),-freq*np.sin(z),freq*np.cos(z)))
    k = basis.shape[1]
    q = np.zeros(k+5)
    cs = np.cos(phase+start[4]*swing)
    q[0] = np.log(x@cs/(cs@cs))
    q[k:k+3] = start[:3]
    q[-1] = start[-1]
    # Local least squares, explicit derivatives; no shooting or true states.
    for j in range(12):
        a,b,d,offset,v = q[k:]
        r = np.exp(basis@q[:k])
        if not np.all((r>0)&(r<1.2)) or max(abs(q))>1e5:
            raise ValueError("Iteration left the working domain")
        P,D = p.probe(r,x,eta)
        dc, dm = p.table(r,1).T
        if p.kind=="active":
            dl = np.exp(r)-np.exp(-p.p.g*r)
        else:
            dl = dc
        dg = a*(dm+np.exp(-r))-b*(dc-eta*np.tanh(x)*dl)
        angle = phase+offset+v*swing
        cf,sf = r*np.cos(angle), -r*np.sin(angle)
        weight = .12
        jac = np.zeros((2*n,k+5))
        jac[:n,:k] = cf[:,None]*basis
        jac[:n,-2:] = np.column_stack((sf,sf*swing))
        jac[n:,:k] = weight*(deriv-(dg*r)[:,None]*basis)
        jac[n:,k:k+3] = weight*np.column_stack((-P,D,np.ones(n)))
        residual = np.r_[x-cf,weight*(a*P-b*D-d-deriv@q[:k])]
        # At the constant-radius initialization P and 1 are exactly dependent.
        step = np.linalg.lstsq(jac,residual,rcond=1e-10)[0]
        q += step
        if j>=2 and np.max(abs(step))<1e-8:
            a,b,d,offset,v = q[k:]
            return np.array([a,b,d,TAU/period-total*v,v])
    raise ValueError("No local convergence")


def errors(theta, truth):
    return dict(absolute=float(max(abs(theta-truth))),
                relative=float(max(abs(theta/truth-1))))


def noise_study(p,sol):
    eta = .05
    q,T = samples(p,sol,eta)
    rng = np.random.default_rng(6171)
    result = []
    for level in [1e-5,1e-3]:
        tests = q+rng.standard_normal((REPS,len(q)))*p.unit(eta)*level
        for name,estimate in [
            ("weak",lambda y:fit(p,y,T,eta)[0]),
            ("filtered",lambda y:fit(p,y,T,eta,32)[0]),
            ("spectral",lambda y:spectral(p,y,T,eta))]:
            err = []
            illegal = 0
            for y in tests:
                try:
                    theta = estimate(y)
                except (ValueError,np.linalg.LinAlgError):
                    continue
                if min(theta[:3]) <= 0 or theta[3]<=abs(theta[4]):
                    illegal += 1
                err.append(errors(theta,DEFAULT)["relative"])
            assert err
            result.append(dict(level=level,estimator=name,returned=len(err),inadmissible=illegal,
                       median=float(np.median(err)),maximum=float(max(err)),
                       within_10pct=sum(e<.1 for e in err)))
    return result


def run(kind):
    p = Price(kind)
    summary = dict(kernel=kind,reference=p.check(),fits=[])
    for eta,inner in [(.05,False),(.005,False),(.0005,False),(.05,True)]:
        sol = orbit(p,eta,inner=inner)
        q,T = samples(p,sol,eta)
        w,cond,angle,smin = fit(p,q,T,eta)
        r = np.hypot(*sol.sol(np.linspace(0,T,N+1)))
        summary["fits"].append(dict(eta=eta,inner=inner,period=float(T),
                        min_r=float(r.min()),max_r=float(r.max()),
                        closure=float(np.linalg.norm(sol.y[:,-1]-sol.y[:,0])),
                        radial=cond,angular=angle,smin=smin,estimate=w.tolist(),**errors(w,DEFAULT)))
        if not inner and eta==.05:
            series = {}
            for size in [256,512,1024,2048,N,8192,16384]:
                th = fit(p,*samples(p,sol,eta,size),eta)[0]
                series[str(size)] = errors(th,DEFAULT)["absolute"]
            summary["density"] = series
            summary["spectral_noiseless"] = errors(spectral(p,q,T,eta),DEFAULT)
            summary["noise"] = noise_study(p,sol)
            # Without a physical time scale, the same samples identify a scaled field.
            doubled = fit(p,q,2*T,eta)[0]
            assert np.max(abs(doubled-.5*w)) < 1e-8
            summary["clock_scaling_residual"] = float(np.max(abs(doubled-.5*w)))
    # Recover parameters away from the reference and vary the initial phase.
    alternative = np.array([.94,1.08,.025,1.11,-.22])
    sol = orbit(p,.05,alternative)
    recovered = fit(p,*samples(p,sol,.05,phase=.733),.05)[0]
    summary["alternative"] = dict(truth=alternative.tolist(),recovered=recovered.tolist(),
                                  **errors(recovered,alternative))
    # At zero modulation the same circular path exactly admits radial rescalings.
    def balance(r):
        P,C = p.probe(r,r,0.)
        return P-C-.03
    r0 = brentq(balance,.32,.70)
    assert abs(balance(r0)) < 5e-12
    zero = dict(radius=float(r0),residual=float(abs(balance(r0))))
    if kind=="moving":
        angle = TAU*np.arange(257)/257
        rx = p.decode(p.quote(r0*np.cos(angle),0.),0.)
        assert np.max(abs(rx-r0*np.cos(angle))) < 1e-12
    else:
        assert np.ptp(p.quote(np.array([-.2,.5]),0.)) == 0
    summary["circle"] = zero
    return summary


def check(x):
    assert x["points"] == N and x["repeats"] == REPS
    assert [row["kernel"] for row in x["tasks"]] == ["active","moving"]
    for row in x["tasks"]:
        base,medium,tiny,inner = row["fits"]
        assert base["absolute"] < 4e-8 and row["alternative"]["absolute"] < 3e-7
        assert row["spectral_noiseless"]["absolute"] < 2e-8
        assert inner["radial"]>1e7 and inner["absolute"]>1e-5
        assert 9.9 < medium["radial"]/base["radial"] < 10.2
        assert 9.9 < tiny["radial"]/medium["radial"] < 10.2
        assert len(row["noise"])==6
        for record in row["noise"]:
            assert 0 <= record["within_10pct"] <= record["returned"] <= REPS
            assert 0 <= record["inadmissible"] <= record["returned"]
            assert record["maximum"] >= record["median"] > 0
    assert abs(x["tasks"][0]["fits"][0]["period"]-6.19616163)<1e-7


def compare(x,y):
    if isinstance(x,list):
        for a,b in zip(x,y,strict=True):
            compare(a,b)
    elif isinstance(x,dict):
        assert x.keys()==y.keys()
        for k in x:
            compare(x[k],y[k])
    elif isinstance(x,float):
        assert np.isclose(x,y,atol=5e-10,rtol=2e-5),(x,y)
    else:
        assert x==y


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--write",action="store_true")
    args.add_argument("--summary",action="store_true")
    opts = args.parse_args()
    filename = HERE/"fit.json"
    if opts.summary and opts.write:
        args.error("Cannot regenerate with --summary")
    if not opts.summary:
        tasks = []
        for kind in ("active","moving"):
            tasks.append(run(kind))
            print(kind,tasks[-1]["fits"][0],tasks[-1]["noise"],flush=True)
        result = dict(points=N,phase=.13723,reference=DEFAULT.tolist(),repeats=REPS,tasks=tasks)
        check(result)
        if opts.write:
            filename.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    saved = json.loads(filename.read_text())
    check(saved)
    if not opts.summary:
        compare(result,saved)
    for row in saved["tasks"]:
        print(row["kernel"],"max abs",row["fits"][0]["absolute"],
              "condition",[r["radial"] for r in row["fits"]])
