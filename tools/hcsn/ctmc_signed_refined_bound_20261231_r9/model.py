"""Fixed-anchor all-time CTMC comparison; pure standard-library implementation.

The object compared here is the ideal rational finite CTMC.  This is not a
uniform-in-time qualification of the old stored F64 Poisson evaluator.
"""
from decimal import Decimal
from fractions import Fraction
import heapq
from arithmetic import Engine, ComplexInterval, Interval

D = Fraction(8, 25)
RESET = Fraction(17, 20)
REFRACTORY = Fraction(1, 5)
UPPER = Fraction(4)
MAX_TIME = Fraction(6, 5)
Q = Fraction(1, 2)
OMEGA = Fraction(4096)
TAIL_Q = Fraction(8)
ANCHORS = (Fraction(1, 4), Fraction(9, 20), RESET, Fraction(5, 4))
MUS = (Fraction(-1, 5), Fraction(0), Fraction(1, 5))
GRIDS = (("coarse", Fraction(1, 8), Fraction(1, 50)),
         ("fine", Fraction(1, 16), Fraction(1, 100)))
BREAKPOINTS = (Fraction(0),) + tuple(Fraction(2)**k for k in range(-2, 13))
CHANNELS = ("fresh", "mixed")
MAX_NODES_PER_CONFIGURATION = 1363


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def scale(a, t):
    return tuple(x * t for x in a)


def multiply(a, b):
    return (a[0]*b[0], a[1]*b[0] + a[0]*b[1],
            a[2]*b[0] + 2*a[1]*b[1] + a[0]*b[2])


class Transform:
    def __init__(self, engine, mu, delta, record):
        if mu not in MUS or delta not in tuple(g[1] for g in GRIDS):
            raise ValueError("Only the frozen parameter panel is admitted")
        self.e, self.mu, self.delta = engine, mu, delta
        self.record = record
        with engine.b.request("context", {"mu": str(mu), "delta": str(delta)}):
            self.rp = D/delta**2 + mu/(2*delta)
            self.rm = D/delta**2 - mu/(2*delta)
            if self.rp <= 0 or self.rm <= 0:
                raise ValueError("Positive rates required")
            self.lam = self.rp + self.rm
            self.spec = {}
            for x in ANCHORS:
                n = x // delta
                theta = x/delta - n
                if n < 1 or (n+1)*delta >= UPPER:
                    raise ValueError("Hat support outside the fixed interior")
                self.spec[x] = (int(n), theta)
            self.rho_q = self.real_rho(Q)
            self.kappa_q = (engine.i(mu) +
                            engine.i(mu*mu + 4*D*Q).sqrt())/(2*D)
            phase = engine.i(-Q*REFRACTORY).exp()
            self.k = {
                "discrete": phase*self.real_hat(self.rho_q, RESET),
                "brownian": phase*(self.kappa_q*(-RESET)).exp(),
            }
            self.den = {name: 1-value for name, value in self.k.items()}
            if any(v.lo <= 0 for v in self.den.values()):
                raise ValueError("Renewal denominator was not enclosed positively")
            record["domain"] = {
                "rp": str(self.rp), "rm": str(self.rm),
                "rho_at_q": self.rho_q.pair(),
                "denominator_lower_enclosures":
                    {k: v.pair() for k, v in self.den.items()},
            }

    def real_rho(self, q):
        e = self.e
        a = e.i(q + self.lam)
        w = (a.square() - 4*e.i(self.rp)*self.rm).sqrt()
        return 2*e.i(self.rm)/(a+w)

    def real_hat(self, rho, x):
        n, theta = self.spec[x]
        return (1-theta)*(rho**n) + theta*(rho**(n+1))

    def discrete_root(self, omega):
        e = self.e
        a, c = e.i(Q+self.lam), e.i(4*self.rp*self.rm)
        w0sq = a.square() - c
        real = w0sq - omega.square()
        imag = 2*a*omega
        norm = (real.square() + imag.square()).sqrt()
        u2 = ((norm + real)/2).intersect(w0sq, a.square())
        # Equivalent stable expression; use it only when its denominator is
        # definitely positive.  Intersecting two valid enclosures is valid.
        denom = norm - real
        if omega.lo > 0 and denom.lo > 0:
            stable = 2*a.square()*omega.square()/denom
            u2 = u2.intersect(stable, stable)
        u = u2.sqrt()
        w = ComplexInterval(u, a*omega/u)
        ar = ComplexInterval(a, omega)
        rho = e.c(2*self.rm)/(ar+w)
        # Positive-kernel |rho(q+iw)| <= rho(q), and Re rho>0, Im rho<=0.
        rho = ComplexInterval(rho.re.intersect(0, self.rho_q),
                              rho.im.intersect(-self.rho_q, 0))
        return ar, w, rho

    def raw_jets(self, omega):
        e = self.e
        ar, wd, rho = self.discrete_root(omega)
        highest = max(n+1 for n, _ in self.spec.values())
        powers = [e.c(1)]
        for _ in range(highest):
            powers.append(powers[-1]*rho)
        # Invert the root while its real part is strictly positive.
        # A Cartesian enclosure of W**3 can contain zero even though W never
        # vanishes. Powers of an already valid inverse require no new division.
        inv_wd = wd.reciprocal()
        inv_wd2, inv_wd3 = inv_wd*inv_wd, inv_wd*inv_wd*inv_wd
        discrete = {}
        for x, (n, theta) in self.spec.items():
            p, r = powers[n], powers[n+1]
            a0 = p*(1-theta) + r*theta
            a1 = p*(n*(1-theta)) + r*((n+1)*theta)
            a2 = p*(n*n*(1-theta)) + r*((n+1)**2*theta)
            discrete[x] = (a0, -a1*inv_wd,
                           a2*inv_wd2 + ar*a1*inv_wd3)

        zr, zi = e.i(self.mu*self.mu+4*D*Q), 4*e.i(D)*omega
        norm = (zr.square()+zi.square()).sqrt()
        u = ((norm+zr)/2).sqrt()
        wb = ComplexInterval(u, zi/(2*u))
        kappa = (wb+self.mu)/(2*D)
        inv_wb = wb.reciprocal()
        inv_wb2, inv_wb3 = inv_wb*inv_wb, inv_wb*inv_wb*inv_wb
        brownian = {}
        for x in ANCHORS:
            value = (kappa*(-x)).exp()
            brownian[x] = (value, value*(-x)*inv_wb,
                           value*(e.c(x*x)*inv_wb2 + e.c(2*D*x)*inv_wb3))
        return discrete, brownian

    def phase(self, s, duration):
        v = (s*(-duration)).exp()
        return (v, v*(-duration), v*(duration*duration))

    def quotient(self, numerator, qjet, mode):
        e = self.e
        den = 1-qjet[0]
        k, lower = self.k[mode], self.den[mode]
        den = ComplexInterval(
            den.re.intersect(lower, 1+k),
            den.im.intersect(-k, k))
        inv = den.reciprocal()
        inv2, inv3 = inv*inv, inv*inv*inv
        n0, n1, n2 = numerator
        _, q1, q2 = qjet
        return (n0*inv,
                n1*inv+n0*q1*inv2,
                n2*inv+2*n1*q1*inv2+n0*q2*inv2
                +2*n0*q1*q1*inv3)

    def evaluate(self, left, right):
        e = self.e
        with e.b.request("jet", {"mu": str(self.mu), "delta": str(self.delta),
                                  "omega": [str(left), str(right)]}):
            omega = e.interval(left, right)
            s = ComplexInterval(e.i(Q), omega)
            sd, sb = self.raw_jets(omega)
            ph = self.phase(s, REFRACTORY)
            ph_initial = self.phase(s, Fraction(1, 10))
            both = {}
            for mode, raw in (("discrete", sd), ("brownian", sb)):
                reset = multiply(ph, raw[RESET])
                mixed = add(add(scale(raw[Fraction(1, 4)], Fraction(1, 2)),
                                scale(raw[Fraction(5, 4)], Fraction(1, 4))),
                            scale(multiply(ph_initial, raw[RESET]), Fraction(1, 4)))
                both[mode] = {
                    "fresh": self.quotient(raw[Fraction(9, 20)], reset, mode),
                    "mixed": self.quotient(mixed, reset, mode),
                }
            invs = s.reciprocal()
            invs2, invs3 = invs*invs, invs*invs*invs
            result = {}
            for name in CHANNELS:
                dd = tuple(a-b for a, b in zip(both["discrete"][name],
                                               both["brownian"][name]))
                result[name] = (
                    dd[0]*invs,
                    dd[1]*invs-dd[0]*invs2,
                    dd[2]*invs-2*dd[1]*invs2+2*dd[0]*invs3,
                )
            return result

    def tails(self):
        e = self.e
        with e.b.request("tail", {"mu": str(self.mu), "delta": str(self.delta),
                                   "omega": str(OMEGA), "tail_q": str(TAIL_Q)}):
            discrete, brownian = {}, {}
            ratio = e.i(2*self.rm/OMEGA)
            for x, (n, theta) in self.spec.items():
                discrete[x] = ((1-theta)*(ratio**n)/n
                               + theta*(ratio**(n+1))/(n+1))
                z = e.i(x)*e.i(OMEGA/(2*D)).sqrt()
                brownian[x] = 2*((-self.mu*x/(2*D)-z).exp())/z
            phase = e.i(-Q/10).exp()
            def mix(raw):
                return (raw[Fraction(1, 4)]/2+raw[Fraction(5, 4)]/4
                        +phase*raw[RESET]/4)
            high = {
                "fresh": discrete[Fraction(9, 20)]/self.den["discrete"]
                         +brownian[Fraction(9, 20)]/self.den["brownian"],
                "mixed": mix(discrete)/self.den["discrete"]
                         +mix(brownian)/self.den["brownian"],
            }
            rho = self.real_rho(TAIL_Q)
            reset = self.real_hat(rho, RESET)
            ratio_reset = e.i(-TAIL_Q*REFRACTORY).exp()*reset
            geometric, power = e.i(0), e.i(1)
            # ceil(T/h)=6, fixed once before execution.
            for _ in range(6):
                geometric = geometric+power
                power = power*ratio_reset
            escape = (e.i(TAIL_Q*MAX_TIME).exp()
                      *(rho**int(UPPER/self.delta))*geometric)
            return high, escape, {
                "high_frequency_integrals": {k: v.pair() for k, v in high.items()},
                "discrete_tail_by_anchor": {str(k): v.pair() for k, v in discrete.items()},
                "brownian_tail_by_anchor": {str(k): v.pair() for k, v in brownian.items()},
                "upper_escape": escape.pair(),
                "upper_escape_rho": rho.pair(),
                "upper_escape_reset_ratio": ratio_reset.pair(),
                "upper_escape_geometric": geometric.pair(),
            }


def panel(transform, left, right, parent, nodes):
    e = transform.e
    node = {"id": len(nodes), "parent": parent, "left": str(left),
            "right": str(right), "status": "started", "children": []}
    nodes.append(node)
    try:
        with e.b.request("panel", {"node": node["id"],
                                   "left": str(left), "right": str(right),
                                   "mu": str(transform.mu),
                                   "delta": str(transform.delta)}):
            midpoint, half = (left+right)/2, (right-left)/2
            center = transform.evaluate(midpoint, midpoint)
            whole = transform.evaluate(left, right)
            local = {}
            evidence = {}
            h = e.i(half)
            for name in CHANNELS:
                z0, z1, _ = center[name]
                n0, n1 = z0.abs_interval(), z1.abs_interval()
                m2 = whole[name][2].abs_interval().hi
                lo = (2*h*e.i(n0.lo)-h.square()*e.i(n1.hi)
                      -e.i(m2)*(h**3)/3).lo
                hi = (2*h*(e.i(n0.hi).square()
                            +h.square()*e.i(n1.hi).square()/3).sqrt()
                      +e.i(m2)*(h**3)/3).hi
                local[name] = [max(Decimal(0), lo), hi]
                evidence[name] = {
                    "Z_at_center": z0.pair(), "Z_s_at_center": z1.pair(),
                    "Z_ss_on_cell": whole[name][2].pair(),
                    "abs_Z0": n0.pair(), "abs_Z1": n1.pair(),
                    "M2_upper": str(m2),
                }
            node["evidence"] = evidence
            node["local"] = {k: [str(v[0]), str(v[1])] for k, v in local.items()}
            node["_bounds"] = local
            node["_left"], node["_right"] = left, right
            node["status"] = "completed"
            return node["id"]
    except BaseException as exc:
        node["status"], node["error"] = "failed", repr(exc)
        raise


def propagate(engine, nodes, idx):
    while idx is not None:
        node = nodes[idx]
        if len(node["children"]) == 2:
            a, b = (nodes[j] for j in node["children"])
            for name in CHANNELS:
                lo, hi = engine.b.operation(lambda: (
                    engine.down.add(a["_bounds"][name][0], b["_bounds"][name][0]),
                    engine.up.add(a["_bounds"][name][1], b["_bounds"][name][1])))
                oldlo, oldhi = node["_bounds"][name]
                newlo, newhi = max(oldlo, lo), min(oldhi, hi)
                if newlo > newhi:
                    raise ValueError("Contradictory integral enclosures")
                node["_bounds"][name] = [newlo, newhi]
        idx = node["parent"]


def total_bounds(engine, nodes, roots):
    ans = {k: [Decimal(0), Decimal(0)] for k in CHANNELS}
    for rid in roots:
        for name in CHANNELS:
            lo, hi = nodes[rid]["_bounds"][name]
            ans[name] = list(engine.b.operation(lambda: (
                engine.down.add(ans[name][0], lo),
                engine.up.add(ans[name][1], hi))))
    return ans


def run_configuration(engine, mu, grid, record, progress):
    name, delta, gate = grid
    record["status"] = "started"
    record["nodes"], record["roots"], record["iterations"] = [], [], []
    nodes, roots = record["nodes"], record["roots"]
    try:
        transform = Transform(engine, mu, delta, record)
        high, escape, tail_record = transform.tails()
        record["tail"] = tail_record
        factor = engine.i(Q*MAX_TIME).exp()/engine.pi
        record["inverse_factor"] = factor.pair()
        record["gate"] = str(gate)
        for left, right in zip(BREAKPOINTS[:-1], BREAKPOINTS[1:]):
            roots.append(panel(transform, left, right, None, nodes))
        statuses = {k: "pending" for k in CHANNELS}
        heap, heap_pending = [], None

        def priority(nd, keys):
            gap = max(engine.b.operation(lambda k=k: engine.up.subtract(
                nd["_bounds"][k][1], nd["_bounds"][k][0])) for k in keys)
            return (gap.copy_negate(), nd["_left"], nd["id"])

        while True:
            engine.b.check_time()
            integrals = total_bounds(engine, nodes, roots)
            stage = {"integrals": {}, "bounds": {}, "states": {}}
            for key in CHANNELS:
                lo, hi = integrals[key]
                upper = (factor*(engine.i(hi)+high[key])+escape).hi
                lower = (factor*engine.i(lo)).lo
                stage["integrals"][key] = [str(lo), str(hi)]
                stage["bounds"][key] = {
                    "space_error_upper": str(upper),
                    "absolute_transform_majorant_lower": str(lower),
                    "high_frequency_upper": str((factor*high[key]).hi),
                    "upper_escape_upper": str(escape.hi),
                }
                if upper <= engine.i(gate).lo:
                    statuses[key] = "qualified"
                elif lower > engine.i(gate).hi:
                    statuses[key] = "fixed_majorant_obstruction"
                stage["states"][key] = statuses[key]
            record["iterations"].append(stage)
            record["latest"] = stage
            pending = tuple(k for k in CHANNELS if statuses[k] == "pending")
            if len(record["iterations"]) == 1 or len(record["iterations"]) % 16 == 0 or not pending:
                progress()
            if not pending:
                break
            if len(nodes) >= MAX_NODES_PER_CONFIGURATION:
                for key in pending:
                    statuses[key] = "fixed_refinement_unresolved"
                    stage["states"][key] = statuses[key]
                record["refinement_limit"] = MAX_NODES_PER_CONFIGURATION
                progress()
                break
            if pending != heap_pending:
                heap = [priority(nd, pending) for nd in nodes
                        if nd["status"] == "completed" and not nd["children"]]
                heapq.heapify(heap)
                heap_pending = pending
            if not heap:
                raise RuntimeError("No refinable leaf")
            _, _, idx = heapq.heappop(heap)
            old = nodes[idx]
            with engine.b.request("split", {"mu": str(mu), "grid": name, "node": idx}):
                left, right = old["_left"], old["_right"]
                midpoint = (left+right)/2
                first = panel(transform, left, midpoint, idx, nodes)
                old["pending_children"] = [first]
                second = panel(transform, midpoint, right, idx, nodes)
                old["pending_children"].append(second)
                old["children"] = [first, second]
                old.pop("pending_children")
                propagate(engine, nodes, idx)
                heapq.heappush(heap, priority(nodes[first], pending))
                heapq.heappush(heap, priority(nodes[second], pending))
        record["status"] = ("completed" if all(s == "qualified" for s in statuses.values())
                            else "bound_method_rejected")
        record["acceptance"] = all(s == "qualified" for s in statuses.values())
        return record["acceptance"]
    except BaseException as exc:
        record["status"], record["error"], record["acceptance"] = "failed", repr(exc), False
        raise
