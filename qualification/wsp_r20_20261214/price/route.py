"""One protected logit contrast and a two-factor sparse PRICE edit. No parameter bytes are saved."""
import os
for variable in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[variable] = "1"

from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"wsp_joint_20261214"/"price"))
from calibrated import load, norm, np, require, softmax, expit, log_softmax, Pairs, minimize_line
from price import parse, sha
from scipy.optimize import minimize

FLAT = np.log(2.)
SCALE = .05
RADIUS = .04860


class Circuit:
    def __init__(self, path):
        self.a, priors, panels = load(path)
        a = self.a
        self.hist = priors["early177"]
        self.A = a.cur["3.A"].ravel()
        self.B = a.B3
        self.p = a.p
        self.v0 = a.l - self.p
        self.nundo = 0
        self.fit = a.day < a.days[2]
        self.tst = a.day > a.days[2]
        self.dev = a.day == a.days[2]
        self.panel = panels["test"]
        self.act = norm(a.cur["model.act_head.2.B"]@a.cur["model.act_head.2.A"])
        self.rmax = np.sqrt(a.r1**2 - norm(a.L-a.P)**2 - self.act**2)
        require(RADIUS < self.rmax, "aggregate radius")
        # Protect the smallest parent margin over the source winners on fit states alone.
        x = a.Hcur[self.fit]
        q = x[np.arange(len(x)),a.z0[self.fit].argmax(1)][:,None,:] - x
        q = q.reshape(-1,768)
        q = q[norm(q, axis=1)>0]
        self.D = q[(q@a.w).argmin()]
        self.delta = self.D@a.w
        require(self.delta>0, "parent ranking")
        # Forward-only direction from fitting inputs, no labels required.
        h = x - x.mean(axis=1,keepdims=True)
        g = h.reshape(-1,768).T@(h@a.w).ravel()
        self.g = g/norm(g)

    def physical(self, scale, mask, proposed, radius=RADIUS, enforce=True):
        a = self.a
        b = np.float32(scale)
        x = self.A.copy()
        x[mask] = (proposed[mask]+self.p[mask])/float(b)
        image = bytearray(a.raw)
        sa, sb = a.spans["3.A"], a.spans["3.B"]
        try:
            image[sa] = np.asarray(x, "<f4").tobytes()
            image[sb] = np.asarray([b], "<f4").tobytes()
            obj, spans = parse(image)
            u, v = obj["3.A"].ravel(), obj["3.B"].item()
            require(spans == a.spans and image[:sa.start] == a.raw[:sa.start], "write scope")
            row = u*v - self.p
            words = int(np.sum(u!=self.A)+(v!=self.B))
            old_words = np.frombuffer(a.raw, "<u4", offset=sa.start)
            new_words = np.frombuffer(image, "<u4", offset=sa.start)
            require(np.count_nonzero(old_words != new_words) == words, "word diff")
            del new_words
            l2 = np.hypot(norm(u-self.A), v-self.B)
            require(np.isfinite(row).all() and norm(row)<=radius+1e-12, "row radius")
            require(not enforce or (l2<=1 and norm(row)<=self.rmax), "joint limits")
            z = a.Hcur@(a.w+row)+a.bias
            return z, dict(words=words, raw_l2=l2, radius=norm(row),
                           shift=norm(row-self.v0), hash=sha(image),
                           aggregate=np.sqrt(norm(row)**2+norm(a.L-a.P)**2+self.act**2))
        finally:
            image[sb], image[sa] = a.raw[sb], a.raw[sa]
            require(bytes(image) == a.raw, "rollback")
            self.nundo += 1

    def region(self, S, radius=RADIUS, b=SCALE, preserve=True):
        off = b*self.A-self.p
        off[S] = 0
        r = np.sqrt((radius-2.e-7)**2 - off@off)
        h = self.D[S]
        c = self.delta+self.D@off-1.e-5 if preserve else np.inf
        return off, r, h, c

    @staticmethod
    def project(u,r,h,c,linear):
        """Ball intersect one halfspace h.u+c>=0. Linear optimizer or Euclidean projection."""
        v = u*r/norm(u) if linear else u*min(1.,r/max(norm(u),1.e-30))
        if h@v+c >= 0:
            return v
        require(c >= -r*norm(h), "infeasible guard")
        d = h/norm(h)
        axis = -c/norm(h)
        perp = u - d*(u@d)
        ring = np.sqrt(max(0.,r*r-axis*axis))
        scale = ring/max(1.e-30,norm(perp))
        return d*axis + perp*(scale if linear else min(1.,scale))

    def proposal(self, count, preserve, radius=RADIUS, b=SCALE):
        best = None
        seen = set()
        for t in (np.linspace(0.,1.,65) if preserve else [0.]):
            rank = self.g - t*self.D/norm(self.D) + 12.*(b*self.A-self.p)
            S = np.sort(np.argsort(-abs(rank), kind="stable")[:count])
            key = tuple(S)
            if key in seen:
                continue
            seen.add(key)
            v,r,h,c = self.region(S,radius,b,preserve)
            if c < -r*norm(h):
                continue
            v[S] = self.project(-self.g[S], r, h, c, True)
            score = -self.g@v
            if best is None or score > best[0]:
                best = (score, S, v)
        return best[1:]

    def adam(self, S, preserve, kind, radius=RADIUS, steps=256):
        off,r,h,c = self.region(S,radius,SCALE,preserve)
        a = self.a
        obs = self.fit & (a.y>=0)
        x = a.Hcur[obs]
        z0 = x@(a.w+off) + a.bias
        D = x[:,:,S]
        P = Pairs(a.day[obs],a.y[obs])
        T = P.margin(D)
        v = self.project(self.v0[S],r,h,c,False)
        m,q = np.zeros_like(v),np.zeros_like(v)
        for t in range(1,steps+1):
            z = z0+D@v
            if kind=="pair":
                g = (-P.weights*expit(-P.margin(z)))@T
            elif kind=="energy":
                g = np.einsum("ij,ijk->k",z-z.mean(1,keepdims=True),D)/len(z)
            else:
                g = np.einsum("ij,ijk->k",softmax(z,axis=1)-np.eye(7)[a.y[obs]],D)/len(z)
            m = .9*m + .1*g
            q = .999*q + .001*g*g
            lr = .05*r*(.01+.99*(1+np.cos(np.pi*t/steps))/2)
            v = self.project(v-lr*(m/(1-.9**t))/(np.sqrt(q/(1-.999**t))+1.e-8),r,h,c,False)
        off[S] = v
        return off


class Reach:
    """Hindsight support and radius bounds. Never used by the direct edit."""
    def __init__(self, circuit):
        self.c = circuit
        t = circuit.panel
        self.T = t.pairs.margin(t.x)
        self.m = t.pairs.margin(t.z)
        self.weight = t.pairs.weights

    def objective(self, v):
        m = self.m + self.T@v
        return (self.weight @ np.logaddexp(0.,-m) - FLAT, (-self.weight*expit(-m))@self.T)

    def dense(self):
        # Search a feasible point and a supporting halfspace. The gap check, not convergence,
        # establishes the numerical bracket. Continuous real row throughout this step.
        v = np.zeros(768)
        lo, hi = 0., 1.
        for _ in range(35):
            mult = (lo+hi)/2
            def f(d):
                q,g = self.objective(d)
                return q*mult + .5*(d@d), g*mult+d
            v = minimize(f, v, jac=True, method="L-BFGS-B",
                         options={"gtol":1.e-12,"ftol":1.e-15}).x
            q,g = self.objective(v)
            if q > -1.e-8:
                lo = mult
            else:
                hi = mult
        q,g = self.objective(v)
        self.u = g/norm(g)
        self.need = (q-g@v)/norm(g)
        require(q<0 and norm(v)-self.need < 5.e-7, "tangent bracket")
        return v

    def sparse_bound(self, changed_a, lam, mu, cells=16384):
        c = self.c
        h = self.u-mu*c.D
        # Project the unconstrained quadratic optimizer onto all coordinate supports.
        # Cover the entire possible B interval using a 1-Lipschitz distance function.
        best = np.inf
        for idx in np.array_split(np.arange(cells),64):
            bs = c.B-1.+(2.*idx+1.)/cells
            d2 = (bs[:,None]*c.A - c.p + h/lam)**2
            rem = np.partition(d2, 767-changed_a, axis=1)[:,:768-changed_a]
            best = min(best, np.sqrt(rem.sum(1).min()))
        low = max(0.,best-norm(c.A)/cells-1.e-12)
        cap = mu*c.delta + lam*c.rmax**2/2 + h@h/(2*lam)-lam*low**2/2
        return dict(max_A=changed_a, mu=mu, lam=lam, cells=cells,
                    residual_floor=low, support_upper=cap, required=self.need,
                    gap_to_required=self.need-cap,
                    necessary_radius=np.sqrt(max(0., c.rmax**2 + 2.*(self.need-cap)/lam)))

    def report(self):
        c = self.c
        dense = self.dense()
        z, meta = c.physical(SCALE,np.arange(768),dense)
        require(c.panel.pairs.loss(z[c.tst & (c.a.y>=0)]) < FLAT, "dense threshold")
        unrestricted = self.sparse_bound(5,12.,0.)
        protected = self.sparse_bound(6,11.,1.9)
        require(min(protected["gap_to_required"],unrestricted["gap_to_required"])>0., "sparsity")
        no_b_upper = norm(c.v0)+abs(c.B)
        require(no_b_upper < self.need, "unchanged B")
        return dict(parent_absolute_lb=self.need, dense_f32_witness=meta,
                    parent_row_limit=c.a.r3, aggregate_induced_limit=c.rmax,
                    fixed_B_upper=no_b_upper, no_guard=unrestricted, top1_guard=protected,
                    seven_word_lower=self.sparse_bound(6,13.,0.),
                    eight_word_top1_lower=self.sparse_bound(7,12.,1.9))
