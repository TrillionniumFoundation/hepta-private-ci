"""Routed timing from one locked scalar waveform. No coupled-network simulation."""
from fractions import Fraction as Q
from itertools import product
from math import ceil
from pathlib import Path
import argparse
import json
import numpy as np
from scipy.integrate import solve_ivp

from moving.response import Cell
from theory.return_map import ReturnMap

ROOT = Path(__file__).resolve().parent
FILE = ROOT/"lag.json"
N, U, M, PERIODS = 1024, 8, 144, 64
SEED = 17803
TMIN, TMAX = Q("59.4597"), Q("75.8786")
BETA, RHO, MESH = Q(".01"), Q(".00031"), Q(".001")
XERR, ZERR = Q(".0002"), Q(".0001")
GAMMA = 2*BETA
TAU = GAMMA/PERIODS
S = N*U
EPS = Q("1e-5")


def budget():
    """Check the time, wrap and rounding bounds with rational arithmetic."""
    lock = ROOT.parent/"moving"/"lock.jsonl"
    data = [json.loads(line) for line in lock.read_text().splitlines()]
    lo,hi = next(row["total_time"] for row in data if row.get("zone")=="active")
    assert TMIN < Q(lo,10**15) < Q(hi,10**15) < TMAX
    band = next(row for row in data if "width" in row and row["width"][0] < 5*10**12 < row["width"][1])
    up,down = Q(".036"),Q(".0042")
    assert up < Q(band["up"][0],10**15) < Q(band["up"][1],10**15) < Q(".09")
    assert down < -Q(band["down"][1],10**15) < -Q(band["down"][0],10**15) < Q(".009")
    # Lower bound exp(y) >= 1+y for y in the crossing band.
    assert XERR+ZERR/(1-Q(".055")-XERR-ZERR) < RHO
    assert RHO/up+MESH < BETA and RHO/down+MESH < Q(".075")
    assert RHO < Q(".001")/2 and MESH*Q(".09") < Q(".005")-Q(".001")-RHO
    count = ceil((S+GAMMA)/TMIN)
    fine = GAMMA+count*TAU
    assert U+4*GAMMA+2*TAU < TMIN-TAU
    # The calibrated knob in run 2 scales ALL delays, not the Euler time step.
    coarse = (M+1)*(2*GAMMA+TAU)
    inexact = coarse+(M+1)*S*EPS
    assert S*Q(1,M+1)+S*EPS+2*GAMMA < TMIN
    assert S+2*inexact < (M+1)*(TMIN-TAU)
    assert 2*(inexact+fine) < TMIN-TAU
    return dict(source_jitter=float(BETA),difference=float(GAMMA),period_error=float(TAU),
                wraps=count,terminal_error=float(fine),tap_error=float(GAMMA+TAU),
                bypass_error=float(2*GAMMA+TAU),coarse=float(coarse),
                perturbed_coarse=float(inexact),synthetic_min=float((M+1)*(TMIN-TAU)))


def clock(nodes,step):
    """Only the calibrated autonomous leader is integrated."""
    model = ReturnMap(Cell(.001,True),n=nodes)
    def cross(t,y):
        return y[0]
    sol = solve_ivp(model.rhs,(0.,1750.),[.105,model.h0,0.],events=cross,
                    dense_output=True,method="DOP853",rtol=5e-11,atol=5e-13,max_step=step)
    assert sol.success
    t = sol.t_events[0]
    velocity = np.array([model.rhs(ti,y)[0] for ti,y in zip(t,sol.y_events[0],strict=True)])
    down = t[(t>1400)&(velocity<0)]
    up = t[(t>1400)&(velocity>0)]
    assert len(down)>=4 and len(up)>=4
    turns = np.diff(down)
    T = float(np.mean(turns))
    assert float(TMIN)<T<float(TMAX) and np.ptp(turns)<2e-6
    out = dict(grid=nodes,max_step=step,period=T,down_crossings=down.tolist(),
               period_span=float(np.ptp(turns)),down_speed=float(velocity[-2]),
               up_speed=float(velocity[-1]))
    assert out["down_speed"] < -.0042 and out["up_speed"]>.036
    return out,sol,up[-1],down[-1]


def crossing_tests(sol,up,down):
    # Use the same terminal quote as the locked cell. These are local windows
    # already armed by a prior excursion past the guard, not arbitrary triggers.
    rng = np.random.default_rng(SEED)
    result = []
    for root,direction,limit in [(up,1,.01),(down,-1,.075)]:
        worst = 0.
        for shift in np.arange(64)/64:
            time = root+(np.arange(-300,301)+shift)*float(MESH)
            x = sol.sol(time)[0]
            for sign in [-1,1,None]:
                a = sign if sign else rng.choice([-1,1],len(time))
                b = sign if sign else rng.choice([-1,1],len(time))
                z = np.expm1(x+float(XERR)*a-.05)+float(ZERR)*b
                measured = np.log1p(z)+.05
                hit = np.flatnonzero(direction*measured>=0)[0]
                assert np.min(direction*measured[:hit])<-.001
                worst = max(worst,abs(time[hit]-root))
        assert worst<limit
        result.append(dict(direction=direction,cases=192,max_error=float(worst)))
    return result


def null_geometry(T):
    """Enumerate independently switched routes through a small rooted DAG."""
    edges = [(0,1),(0,2),(1,3),(2,3),(3,4),(1,4),(2,4)]
    inc = np.eye(5)[[v for u,v in edges]]-np.eye(5)[[u for u,v in edges]]
    def paths(v):
        if v==0:
            return [np.zeros(len(edges))]
        return [p+np.eye(len(edges))[j] for j,(u,w) in enumerate(edges)
                if w==v for p in paths(u)]
    results = []
    for taps in ([4],[3,4],[1,3,4],[1,2,3,4]):
        A = np.vstack([p for v in taps for p in paths(v)])
        rank = int(np.linalg.matrix_rank(A))
        basis = inc[:,[v for v in range(1,5) if v not in taps]]
        assert not (A@basis).any()
        assert rank == len(edges)-basis.shape[1]
        results.append(dict(taps=taps,paths=len(A),rank=rank,nullity=len(edges)-rank))
    # Triangle of selected pair sums: full real rank but index-two integer image.
    pairs = np.array([[1,1,0],[1,0,1],[0,1,1]])
    d = T*np.array([.05,.12,.21])
    alt = d+T/2
    assert abs(round(np.linalg.det(pairs))) == 2
    residual = float(np.max(abs(pairs@alt-pairs@d-T)))
    assert residual < 1e-10 and np.all(alt<T)
    return dict(edges=[list(e) for e in edges],ranks=results,pair_det=2,alias_residual=residual,
                extra_observation_distance=T/2)


def project(A,current,weight,high,target,period=None):
    """Small-dimensional complete face and winding search, continuous controls."""
    count = len(current)
    levels = [range(1+int(np.floor((cap-y)/period+1e-12))) for cap,y in
              zip(A@high,target,strict=True)] if period else [[0] for _ in target]
    if period:
        assert np.all((target>=0)&(target<period))
    assert np.all(A>=0) and np.all(weight>0)
    lifts = []
    for k in product(*levels):
        rhs = target+(period or 0.)*np.array(k)
        best = None
        for face in product((-1,0,1),repeat=count):
            # -1 lower, 0 free, 1 upper.
            status = np.array(face)
            free = status==0
            d = np.where(free,current,np.where(status==1,high,0.))
            if np.any(free):
                root = np.sqrt(weight[free])
                mat = A[:,free]/root
                z = np.linalg.lstsq(mat,rhs-A@d,rcond=None)[0]
                d[free] += z/root
            if np.any(d< -1e-10) or np.any(d>high+1e-10):
                continue
            d = np.clip(d,0,high)
            error = float(np.max(abs(A@d-rhs)))
            if error>1e-9:
                continue
            loss = float(weight@(d-current)**2)
            if best is None or loss<best["cost"]:
                best = dict(winding=list(k),delays=d.tolist(),cost=loss,error=error)
        if best:
            lifts.append(best)
    return sorted(lifts,key=lambda x:x["cost"])


def chain_project(current,weight,total,U):
    """Find the affine piece of the capacity-limited water filling in one sort."""
    if not 0<=total<=len(current)*U:
        raise ValueError("Impossible delay sum")
    if total in (0,len(current)*U):
        return np.full_like(current,total/len(current))
    keys = np.r_[-weight*current,weight*(U-current)]
    slope = np.r_[1/weight,-1/weight]
    order = keys.argsort()
    knots = keys[order]
    rates = np.cumsum(slope[order])
    sums = np.r_[0.,np.cumsum(rates[:-1]*np.diff(knots))]
    i = np.flatnonzero((sums[:-1]<=total)&(sums[1:]>total))[0]
    shift = knots[i]+(total-sums[i])/rates[i]
    return np.clip(current+shift/weight,0,U)


def writing(T):
    A = np.array([[1,1,0],[0,1,1]],dtype=float)
    current = T*np.array([.78,.18,.66])
    weight = np.array([1.,3.,2.])
    high = T*np.array([.84,.8,.74])
    target = T*np.array([.12,.21])
    fixed = project(A,current,weight,high,target)
    wrapped = project(A,current,weight,high,target,T)
    assert fixed and len(wrapped)>=2 and wrapped[0]["cost"]<fixed[0]["cost"]
    # Add a third inconsistent target: its path is the sum of two others.
    assert not project(np.array([[1,0],[0,1],[1,1]]),np.zeros(2),np.ones(2),
                       np.full(2,T),np.array([1.,2.,4.]),T)
    rng = np.random.default_rng(SEED)
    d = rng.uniform(0,U,N)
    weights = rng.uniform(.5,2,N)
    total = d.sum()+10
    y = chain_project(d,weights,total,U)
    assert abs(y.sum()-total) < 2e-9
    # Fold the same request. Compare neighboring lifts on either side of current.
    phase = total%T
    k0 = int(np.floor((d.sum()-phase)/T))
    choices = []
    for k in (k0,k0+1):
        if 0<=phase+k*T<=S:
            z = chain_project(d,weights,phase+k*T,U)
            choices.append((float(weights@(z-d)**2),k))
    best = min(choices)
    assert abs(best[0]-weights@(y-d)**2)<1e-9
    return dict(fixed=fixed[0],folded_lifts=wrapped,
                depth=N,shift=float(y.sum()-d.sum()),lift=best[1],
                saturated=int(np.count_nonzero((y==0)|(y==U))),cost=best[0])


def observe(D,T,rng,source):
    """First measured target event at or after a measured source event."""
    remainder = np.remainder(D,T)
    e = float(BETA)
    y = np.full_like(remainder,np.inf)
    for j in (-1,0,1):
        delay = remainder+j*T+rng.uniform(-e,e,D.shape)-source
        y = np.where((delay>=0)&(delay<y),delay,y)
    assert np.all((y>=0)&(y<=T+2*e))
    return y


def lift(observed,period,limit,err):
    """Exactly one lift of three nearby candidates lies in the enlarged box."""
    d = np.zeros_like(observed)
    n = np.zeros_like(observed,dtype=int)
    for k in (-1,0,1):
        guess = observed+k*period
        ok = (guess>=-err)&(guess<=limit+err)
        n += ok
        d = np.where(ok,guess,d)
    if not np.all(n==1):
        raise ValueError("No unique phase lift")
    return d


def two_read(first,second,T_hat,loose=False):
    # The code uses a second run with a programmed multiplier on the delays.
    b = budget()
    coarse = lift((M+1)*(first-second),(M+1)*T_hat,S,
                  b["perturbed_coarse" if loose else "coarse"])
    k = np.rint((coarse-first)/T_hat)
    return first+k*T_hat


def experiment(T):
    rng = np.random.default_rng(SEED+1)
    size = 256
    d = rng.uniform(0,U,(size,N))
    d[0] = 0
    d[1] = U
    d[2] = np.where(np.arange(N)%2==0,0,U)
    delays = d.cumsum(1)
    total = delays[:,-1]
    beta = float(BETA)
    b = budget()
    T_hat = T+rng.uniform(-float(TAU),float(TAU),size)
    # All simultaneous taps are paired to one source event. The reference
    # itself has zero measured difference, hence is not an additional sample.
    source = rng.uniform(-beta,beta,(size,1))
    tap = observe(delays,T,rng,source)
    raw = np.diff(tap,axis=1,prepend=0.)
    recovered = lift(raw,T_hat[:,None],U,b["tap_error"])
    individual = float(np.max(abs(recovered-d)))
    aggregate = float(np.max(abs(recovered.sum(1)-total)))
    assert individual <= b["tap_error"] and aggregate <= b["terminal_error"]
    # At one endpoint replace the tapped chain by one switched bypass per edge.
    first = tap[:,-1]
    bypass = observe(total[:,None]-d,T,rng,rng.uniform(-beta,beta,d.shape))
    left = lift(first[:,None]-bypass,T_hat[:,None],U,b["bypass_error"])
    alternate = float(np.max(abs(left-d)))
    assert alternate <= b["bypass_error"]
    # Only two readings for the sum, using a known proportional delay change.
    second = observe(total*(M/(M+1)),T,rng,rng.uniform(-beta,beta,size))
    estimated = two_read(first,second,T_hat)
    recovered_error = float(np.max(abs(estimated-total)))
    assert recovered_error <= b["terminal_error"]
    altered = M/(M+1)+rng.uniform(-float(EPS),float(EPS),size)
    perturbed = observe(total*altered,T,rng,rng.uniform(-beta,beta,size))
    estimated = two_read(first,perturbed,T_hat,True)
    ratio_error = float(np.max(abs(estimated-total)))
    assert ratio_error <= b["terminal_error"]
    # Optional signed-free terminal trim. It requires a separate delay line
    # with a full S units of capacity. No hidden individual edge is consulted.
    trim = S-np.clip(estimated,0,S)
    assert np.all((trim>=0)&(trim<=S))
    timing_error = float(np.max(abs(total+trim-S)))
    assert timing_error <= b["terminal_error"]
    # The same first reading is shared by all formal delays first + kT.
    alternatives = np.floor((S-first)/T).astype(int)+1
    # Exceed the ratio budget. A full cycle can be lost without any sensor noise.
    scalar = np.array([8188.])
    wrong = two_read(scalar%T,(scalar*(M/(M+1)+.00005))%T,T)
    assert abs(scalar[0]-wrong[0]-T)<1e-9
    # A second experiment with an arbitrary, known additive offset does not help.
    assert abs(((300.+.8+T)%T)-((300.+.8)%T)) < 1e-10
    return dict(chains=size,depth=N,max_tap_edge_error=individual,
                max_tap_total_error=aggregate,max_bypass_edge_error=alternate,
                max_dual_total_error=recovered_error,max_ratio_error=ratio_error,
                extra_trim_error=timing_error,
                first_only_min_candidates=int(alternatives.min()),
                first_only_max_candidates=int(alternatives.max()),
                without_lift_failures=int(np.sum(abs(first-total)>float(GAMMA))),
                ratio_outside_error=float(wrong[0]-scalar[0]))


def run():
    info = budget()
    first,sol,up,down = clock(16384,.25)
    ref,*_ = clock(32768,.18)
    diff = abs(first["period"]-ref["period"])
    assert diff<2e-6
    T = first["period"]
    return dict(budget=info,clock=first,refined=ref,grid_disagreement=diff,
                detector=crossing_tests(sol,up,down),geometry=null_geometry(T),
                writing=writing(T),measurements=experiment(T))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    args = parser.parse_args()
    data = run()
    if args.write:
        FILE.write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")
    from orbit_fit.fit import compare
    compare(data,json.loads(FILE.read_text()))
    print(json.dumps(data,indent=2))
