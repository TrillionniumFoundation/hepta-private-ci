"""Two direct model-update gains. Pure Python 3.12, no optimizer or external service."""
from math import fsum, isfinite, sqrt, sumprod

CORNERS = ((0.,0.),(1.,0.),(0.,1.),(1.,1.))
PRIOR = (.25,.25)
GRID = CORNERS+((.5,.5),)
DECAY = .875
RIDGE = 1/128
H = (1,6,24)
CUTS = (63,607)
VARIANTS = ("I0","I1","frozen","reset","cold","fixed","fixed1","search0","search1")


def check(ok, what):
    if not ok:
        raise ValueError(what)


def clip(v):
    return min(15/16, max(1/16, v))


def squash(v, m, s):
    x = (v-m)/s
    return .5+.5*x/(1+abs(x))


def mean(v):
    return fsum(v)/len(v)


def solve(a, b):
    """Positive definite normal equations. Two triangular substitutions."""
    n = len(b)
    l = []
    y = []
    for i in range(n):
        r = []
        for j in range(i):
            r.append((a[i][j]-sumprod(r,l[j][:j]))/l[j][j])
        d = sqrt(a[i][i]-sumprod(r,r))
        check(d>0,"SPD")
        y.append((b[i]-sumprod(r,y))/d)
        r.append(d)
        l.append(r)
    x = [0.]*n
    for i in reversed(range(n)):
        x[i] = (y[i]-fsum(l[j][i]*x[j] for j in range(i+1,n)))/l[i][i]
    return x


def ridge_stats():
    # Symmetric 2x2 matrix (a,b,c), RHS (u,v) and five cumulative discrete losses.
    return [RIDGE,0.,RIDGE,RIDGE/4,RIDGE/4]+[0.]*5


def best(stats):
    """Exact box-constrained ridge minimizer, checking interior and four faces."""
    a,b,c,u,v = stats[:5]
    det = a*c-b*b
    check(a>0 and c>0 and det>0, "controller SPD")
    clamp = lambda z: min(1.,max(0.,z))
    trials = [(clamp((c*u-b*v)/det),clamp((a*v-b*u)/det))]
    for side in (0.,1.):
        trials += [(side,clamp((v-b*side)/c)),(clamp((u-b*side)/a),side)]
    # Objective terms that depend on the two gains. Every attempted face is counted.
    def cost(pair):
        x,y = pair
        return (a*x+2*b*y-2*u)*x+(c*y-2*v)*y
    result = min(trials,key=cost)
    x,y = result
    for g,t in ((a*x+b*y-u,x),(b*x+c*y-v,y)):
        check(min(-t*g,(1-t)*g)>=-1e-10,"controller KKT")
    return result


def update(stats, probes, target):
    # The raw corner scores are affine in gains. Only settled responses update the rule.
    z = probes[0]
    x,y = probes[1]-z,probes[2]-z
    check(abs(z+x+y-probes[3]) < 1e-12, "affine probes")
    err = target-z
    for k, v in enumerate((x*x,x*y,y*y,x*err,y*err)):
        stats[k] += v
    for i, raw in enumerate((*probes,z+.5*(x+y))):
        stats[5+i] += (clip(raw)-target)**2


def direction(x,m):
    a = mean(x)
    return [u-a for u in x]+list(m[:8])


def dot(base, w, z):
    return base+sumprod(w,z)


def zeros():
    return [0.]*20


class Agent:
    """All candidate rows for an origin exist before its label is available."""
    def __init__(self,name,initial):
        self.name = name
        self.initial = list(initial)
        self.stats = list(initial)
        self.w = zeros()
        self.pending = None
        self.prev = None
        self.gain = PRIOR
        self.costs = {k:0 for k in (
            "deployed_reads","supervised_scores","matured","anchor_scores","writes","resets",
            "probe_rows","probe_reads","probe_scores","discarded_at_anchor","discarded_on_reset",
            "unused_terminal","discarded_probes","ridge_fits","quadratic_evaluations",
            "search_fits","grid_evaluations","probe_clips","grid_scores","live_clips","stats_updates",
            "gain_changes","off_grid_updates","raw_revisits")}
        if name == "fixed1":
            self.gain = best(self.stats)
            self.costs["ridge_fits"] += 1
            self.costs["quadratic_evaluations"] += 5

    def issue(self,j,base,z):
        check(self.pending is None and len(z)==20, "unsettled")
        if j and j%32 == 0 and self.name == "reset":
            self.costs["resets"] += 1
            self.stats = list(self.initial)
            self.w = zeros()
            self.gain = PRIOR
            if self.prev is not None:
                self.costs["discarded_on_reset"] += 4
            self.prev = None
        p = dot(base,self.w,z)
        self.costs["deployed_reads"] += 1
        self.costs["live_clips"] += int(clip(p)!=p)
        tests = []
        if self.prev is not None:
            tests = [dot(base,v,z) for v in self.prev]
            self.costs["probe_reads"] += 4
            self.costs["probe_clips"] += sum(t!=clip(t) for t in tests)
            gx,gy = self.gain
            check(abs(p-tests[0]-gx*(tests[1]-tests[0])-gy*(tests[2]-tests[0])) < 1e-12,
                  "applied gains")
        self.pending = (j,z,clip(p),tests)
        return [p,*tests]

    def settle(self,j,y,anchor):
        check(self.pending is not None and self.pending[0]==j, "outcome order")
        _,z,p,probes = self.pending
        self.pending = self.prev = None
        self.costs["anchor_scores" if anchor else "supervised_scores"] += 1
        if anchor:
            self.costs["discarded_at_anchor"] += len(probes)
            return
        if self.name == "frozen":
            return
        if probes:
            update(self.stats, probes, y)
            self.costs["probe_scores"] += 4
            self.costs["grid_scores"] += 5
            self.costs["stats_updates"] += 1
        self.costs["matured"] += 1
        old = self.gain
        if self.name.startswith("search"):
            self.gain = GRID[min(range(5),key=lambda k:self.stats[5+k])]
            self.costs["search_fits"] += 1
            self.costs["grid_evaluations"] += 5
        elif self.name not in ("fixed","fixed1"):
            self.gain = best(self.stats)
            self.costs["ridge_fits"] += 1
            self.costs["quadratic_evaluations"] += 5
        x,y2 = self.gain
        self.costs["gain_changes"] += int(self.gain != old)
        self.costs["off_grid_updates"] += int(self.gain not in GRID)
        a,b = z[:12],z[12:]
        e = y-p
        step = [e*v/(1+sumprod(a,a)) for v in a]+[e*v/(1+sumprod(b,b)) for v in b]
        def proposal(g,h):
            return [DECAY*w+(g if i<12 else h)*step[i] for i,w in enumerate(self.w)]
        self.prev = [proposal(*r) for r in CORNERS]
        self.w = proposal(x,y2)
        check(all(isfinite(v) and abs(v)<=4 for v in self.w),"norm support")
        self.costs["probe_rows"] += 4
        self.costs["discarded_probes"] += 4-int(self.gain in CORNERS)
        self.costs["writes"] += 1

    def finish(self):
        check(self.pending is None,"unsettled")
        c = dict(self.costs)
        c["unused_terminal"] = 4 if self.prev is not None else 0
        check(c["probe_rows"] == c["probe_reads"]+c["unused_terminal"]+c["discarded_on_reset"]
              and c["probe_reads"] == c["probe_scores"]+c["discarded_at_anchor"], "probe accounting")
        return c
