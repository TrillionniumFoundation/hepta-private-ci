"""Check projection and sparse bounds, then optionally replay the pinned archive."""
from route import Reach, Circuit, SCALE, Path, sys, np, norm, require, FLAT
from types import SimpleNamespace
import csv
import json
import tempfile
import itertools


def simulation():
    rng = np.random.default_rng(125910)
    for _ in range(100):
        g = rng.normal(size=6)
        h = rng.normal(size=6)
        r = rng.uniform(.1,1.)
        c = rng.uniform(-.98,1.5)*norm(h)*r
        proposals = rng.normal(size=(500,6))
        proposals *= r/np.maximum(1.,norm(proposals,axis=1,keepdims=True))
        ok = proposals@h+c>=0.
        for linear in (False,True):
            v = Circuit.project(g,r,h,c,linear)
            require(norm(v)<=r+1e-11 and v@h+c>=-1e-11,"cap")
            excess = ((proposals[ok]-v) @ (g if linear else g-v))
            require((excess<=1e-10).all(),"projection optimality")
    # Synthetic dimensions stay at 768, with only a handful of nonzero parent coordinates.
    c = SimpleNamespace(A=np.r_[rng.normal(size=6),np.zeros(762)]*.1,
                        p=np.r_[rng.normal(size=6),np.zeros(762)]*.002,
                        B=.025, D=np.r_[rng.normal(size=6),np.zeros(762)],
                        delta=.001, rmax=.06)
    s = Reach.__new__(Reach)
    s.c, s.need = c, 0.
    s.u = np.r_[rng.normal(size=6),np.zeros(762)]
    s.u /= norm(s.u)
    bound = s.sparse_bound(2,11.,.3,cells=1024)
    for mask in itertools.combinations(range(6), 2):
        for b in np.linspace(c.B-1,c.B+1,117):
            x = b*c.A-c.p
            ix = list(mask)
            x[ix] = 0.
            if norm(x)>=c.rmax:
                continue
            h = c.D[ix]
            r = np.sqrt(c.rmax**2-x@x)
            d = c.delta+c.D@x
            if d< -norm(h)*r:
                continue
            x[ix] = Circuit.project(-s.u[ix],r,h,d,True)
            require(-s.u@x <= bound["support_upper"]+1e-10,"sparse support")
    print("200 projections and 15 synthetic supports checked")


def real(path):
    from compare import main
    from robust import evidence
    c = Circuit(path)
    a = c.a
    reach = Reach(c)
    reach.dense()
    # Check a second mesh and a second implementation of the retained distances.
    for k,lam,mu in [(5,12.,0.),(6,11.,1.9)]:
        d = reach.sparse_bound(k,lam,mu,cells=8192)
        require(d["gap_to_required"]>0., "second grid")
        for b in np.linspace(c.B-1.,c.B+1.,73):
            residual = b*c.A - c.p + (reach.u-mu*c.D)/lam
            require(norm(np.sort(abs(residual))[:768-k])>=d["residual_floor"],"sorted bound")
    for count, guard in [(6,False),(7,True)]:
        ix, v = c.proposal(count,guard)
        z, info = c.physical(SCALE,ix,v)
        use = c.tst & (a.y>=0)
        # Independent direct accumulation over actual F32 words and unordered pairs.
        A = c.A.copy()
        A[ix] = np.float32((v[ix]+c.p[ix])/float(np.float32(SCALE)))
        x = a.Hcur[use]
        logits = np.einsum("ijk,k->ij", x, a.w-c.p) + float(np.float32(SCALE))*(x@A)+a.bias
        require(np.max(abs(logits-z[use])) < 2e-12, "physical score")
        day, y = a.day[use], a.y[use]
        daily = []
        for d in np.unique(day):
            costs = []
            for i,j in itertools.combinations(np.flatnonzero(day==d),2):
                if y[i]!=y[j]:
                    margin = logits[i,y[i]]+logits[j,y[j]]-logits[i,y[j]]-logits[j,y[i]]
                    costs.append(np.logaddexp(0.,-margin))
            daily.append(np.mean(costs))
        require(np.mean(daily)<FLAT and info["words"]==count+1,"witness")
    try:
        c.physical(SCALE,ix,v,radius=.0001)
        raise ValueError("accepted overflow")
    except ValueError as e:
        require(str(e)=="row radius" and c.nundo==3, "rollback failed")
    base = Path(__file__).resolve().parent/"results"
    with tempfile.TemporaryDirectory() as td:
        target = Path(td)
        main(path,target)
        result = evidence(c)
        (target/"robust.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
        for f in ("daily.csv","comparison.csv","summary.json","robust.json"):
            require((base/f).read_bytes()==(target/f).read_bytes(),f)
        print("Real F32 checks, independent pair sums, second grid, rollback and four output files verified")


if __name__ == "__main__":
    simulation()
    if len(sys.argv)>1:
        real(Path(sys.argv[1]))
