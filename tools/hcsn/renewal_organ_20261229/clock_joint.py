"""Shared inverse-half clock through one split and state-dependent feedback.

Independent CPU F64 implementation. --upstream also checks the pinned repository
generators and the one-date means. The physical state order is 00,10,01,11.
"""
import argparse
from hashlib import sha256
import importlib.util
import json
import math
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import expm
from scipy.special import erf, erfc, erfcx, roots_legendre


PROFILES = ([.12, .32, .29, .27], [.27, .16, .19, .38])
COPY = np.array([[1., 0.], [0., 0.], [0., 0.], [0., 1.]])
BITS = np.array([[0, 0], [1, 0], [0, 1], [1, 1]])
PIN = "2b59076f64d65e5068fddbbae5590b07c517368f"
HASHES = {"theta_clock": "81fe12685ffec6edddfc2d9a4d7988d722f9461ed5ca55fbee36a1012646b1c9",
          "joint_feedback": "cf94711b1c0f62536bd9b434da31105ee71c51cca4d7c37ffa7e306048af1c39"}


def check(pred, error):
    if not pred:
        raise ArithmeticError(error)


def pin(root, name):
    path = Path(root) / "tools/hcsn" / (name+"_20261229_r2") / "model.py"
    check(sha256(path.read_bytes()).hexdigest() == HASHES[name], "source mismatch")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def rule(stationary):
    """Write the four firing rates from a target reversible stationary law."""
    pi = np.asarray(stationary, dtype=float)
    if (pi.shape != (4,) or not np.isfinite(pi).all() or np.min(pi) < .05 or
            abs(pi.sum()-1) > 1e-13):
        raise ValueError("out of profile stationary target")
    p, q, r, z = pi
    rates = .5*np.array([[p/q, r/z], [p/r, q/z]])
    if np.max(rates) > 1.:
        raise ValueError("target requires a rate above one")
    return rates


def feedback(pi, eta):
    a, b, c, d = rule(pi).ravel()
    u, v = np.exp(eta)
    return np.array([[-1., a*u, c*v, 0.],
                     [.5, -.5-a, 0., d*v],
                     [.5, 0., -.5-c, b*u],
                     [0., .5, .5, -b-d]])


def half(x, t):
    return np.exp(-x*x/(4*t))/math.sqrt(math.pi*t)


def J(x, t, eigen):
    arg = x/(2*math.sqrt(t))
    return np.exp(-arg**2)*erfcx(arg-eigen*math.sqrt(t))


def grid(upper, n=96):
    q, w = roots_legendre(n)
    return upper*(q+1)/2, upper*w/2


class Children:
    def __init__(self, pi, eta=(0., 0.)):
        eta = np.asarray(eta, dtype=float)
        if eta.shape != (2,) or not np.isfinite(eta).all() or eta.min() < 0 or eta.max() > .25:
            raise ValueError("tilt outside profile")
        self.q = feedback(pi, eta)
        self.eta = eta
        scale = np.sqrt(np.asarray(pi)*np.exp(-(BITS @ eta)))
        sym = self.q * scale[None, :] / scale[:, None]
        check(np.max(abs(sym-sym.T)) < 1e-13, "not symmetrizable")
        eigen, v = np.linalg.eigh(sym)
        self.eigen = eigen
        self.l = scale[:, None] * v
        self.r = v.T / scale[None, :]

    def matrix(self, diagonal):
        return (self.l*diagonal[..., None, :]) @ self.r

    def finish(self, gap, s):
        """Unnormalized post-split tilted transition at elapsed physical time s."""
        d = np.asarray(gap, dtype=float)
        if not np.isfinite(d).all() or d.min() < 0 or not .0625 <= s <= 4.:
            raise ValueError("physical time or gap outside profile")
        x = d[..., None]
        return self.matrix(erf(x/(2*math.sqrt(s))) + J(x, s, self.eigen))

    def transition(self, previous, next_gap, s):
        """Joint density in next_gap and state, retaining common clock history."""
        x = np.asarray(previous, dtype=float)
        y = np.asarray(next_gap, dtype=float)
        if (not np.isfinite(x).all() or not np.isfinite(y).all() or
                min(x.min(), y.min()) < 0 or not .0625 <= s <= 4.):
            raise ValueError("physical time or gap outside profile")
        base = .5*(half(x-y, s)+half(x+y, s))
        return self.matrix(base[..., None]+self.eigen*J((x+y)[..., None], s, self.eigen))


class Parent:
    def __init__(self, t, hazard, ready):
        if not (.125 <= t <= 4 and 0 <= hazard <= 1 and 0 <= ready <= 1):
            raise ValueError("parent outside profile")
        self.t, self.hazard, self.ready = t, hazard, ready
        self.g = hazard+.5
        self.eq = .5/self.g
        self.modes = np.array([[1-self.eq, self.eq],
                               [self.eq-ready, ready-self.eq]])

    def marginal(self):
        return np.array([1., erfcx(self.g*math.sqrt(self.t))]) @ self.modes

    def density(self, d):
        base = half(d, self.t)
        return np.stack((base, base-self.g*J(d, self.t, -self.g)), axis=-1) @ self.modes

    def checkpoint(self, bins):
        """Positive hat masses from integrated joint tails. Last node gets tail."""
        if type(bins) is not int or not 4 <= bins <= 4096:
            raise ValueError("bin budget")
        t = self.t
        x = np.linspace(0., 10*math.sqrt(t), bins+1)
        h = x[1]
        tail0 = erfc(x/(2*math.sqrt(t)))
        tail1 = J(x, t, -self.g)
        primitive0 = x*tail0 - 2*t*half(x, t)
        # J' = -half + g*J. Hence (J-tail0)/g is its primitive.
        avg0 = np.diff(primitive0)/h
        avg1 = np.diff(tail1-tail0)/(self.g*h)
        average = np.column_stack((avg0, avg1)) @ self.modes
        weights = np.vstack((self.marginal(), average))
        weights[:-1] -= average
        check(np.min(weights) >= -1e-13 and abs(weights.sum()-1) < 1e-13, "bad hat masses")
        # Capture any tiny roundoff correction explicitly, without silently
        # interpreting a signed state as a probability distribution.
        fixed = np.maximum(weights, 0.)
        fixed /= fixed.sum()
        return x, fixed, float(np.sum(abs(fixed-weights)))


def replay(snapshot, child, s):
    d, mass, _ = snapshot
    return np.einsum("nij,nj->i", child.finish(d, s), mass @ COPY.T)


def limit(snapshot, child, t, s):
    """Real arithmetic vector L1 bound, before normalization of a count tilt."""
    d = snapshot[0]
    height = math.exp(float(child.eta.max()))
    norm = 2*(1+height)
    envelope = float(erfcx(-2*(height-1)*math.sqrt(s)))
    return (d[1]**2/8*(norm/math.sqrt(math.pi*t)+norm**2*envelope)
            +2*envelope*float(erfc(d[-1]/(2*math.sqrt(t)))))


def exact(parent, child, s, n=112):
    d, w = grid(16*math.sqrt(parent.t), n)
    return np.einsum("n,nij,nj->i", w, child.finish(d, s), parent.density(d) @ COPY.T)


def oracle(parent, pi, eta, s, n=112):
    """Independent 3D quadrature using literal event flips + matrix exponentials."""
    t = parent.t
    h = parent.hazard
    a = np.array([[-.5, h], [.5, -h]])
    y = np.array([1-parent.ready, parent.ready])
    v, w = grid(16*math.sqrt(t), n)
    m, u = grid(16*math.sqrt(t), n)
    op, z = grid(16*math.sqrt(s), n)
    # v is old gap, m is past operational time, op positive future increment.
    density = (v[:, None]+m[None, :])
    density = density * np.exp(-density**2/(4*t))/(2*math.sqrt(math.pi)*t**1.5)
    old = density @ (u[:, None]*np.array([expm(a*r) @ y for r in m]))
    born = np.zeros((n, 4))
    born[:, 0], born[:, 3] = old.T
    generator = np.zeros((4, 4))
    for src in range(4):
        for i in (0, 1):
            dst = src ^ (1 << i)
            spike = bool(src & (1 << i))
            rate = .5*pi[dst]/pi[src] if spike else .5
            generator[src, src] -= rate
            generator[dst, src] += rate*(math.exp(eta[i]) if spike else 1.)
    after = np.array([expm(r*generator) for r in op])
    unchanged = erf(v/(2*math.sqrt(s)))[:, None]*born
    weights = np.exp(-(v[:, None]+op[None, :])**2/(4*s))/math.sqrt(math.pi*s)
    jumped = np.einsum("da,a,aij,dj->di", weights, z, after, born)
    return w @ (unchanged+jumped)


def two_stages(parent, child, s, next_child, r):
    """One extra physical date, passing the entire marked state-gap density."""
    d, w = grid(16*math.sqrt(parent.t), 112)
    g, z = grid(16*math.sqrt(parent.t+s), 144)
    before = parent.density(d) @ COPY.T
    transition = child.transition(d[:, None], g[None, :], s)
    joint = np.einsum("n,nmij,nj->mi", w, transition, before)
    marginal = z @ joint
    end = np.einsum("m,mij,mj->i", z, next_child.finish(g, r), joint)
    return marginal, end


def distance(a, b):
    return float(.5*np.sum(abs(a-b)))


def counterexample():
    parent = Parent(1., .75, 1.)
    p = parent.marginal()
    twin = Parent(1., .5*(1-p[1])/p[1], p[1])
    child = Children(PROFILES[0])
    ideal = exact(parent, child, 1.)
    alternative = exact(twin, child, 1.)
    restart = child.finish(0., 1.) @ COPY @ p
    independent = np.kron(p, p)
    d, w = grid(16., 112)
    joint = parent.density(d)
    ready = joint[:, 1]/half(d, 1.)
    product = np.column_stack(((1-ready)**2, ready*(1-ready),
                               ready*(1-ready), ready**2))
    wrong = np.einsum("n,nij,nj->i", w*half(d, 1.), child.finish(d, 1.), product)
    product_restart = child.finish(0., 1.) @ independent
    check(distance(p, twin.marginal()) < 1e-13, "counterexample mismatch")
    gaps = dict(same_marginals_different_joint=distance(ideal, alternative),
                reset_clock=distance(ideal, restart), conditionally_independent_birth=distance(ideal, wrong),
                product_and_restart=distance(ideal, product_restart))
    check(min(gaps.values()) > 1e-4, "weak control")
    return dict(parent_hazard=parent.hazard, parent_initial=parent.ready,
                twin_hazard=twin.hazard, twin_initial=twin.ready,
                identical_split_state=p.tolist(), actual=ideal.tolist(),
                lost_clock_state_correlation=alternative.tolist(),
                wrong_restart=restart.tolist(), wrong_conditional_birth=wrong.tolist(),
                total_variation=gaps)



def packet(snapshot, t):
    import base64
    from struct import pack
    bins = len(snapshot[0])-1
    data = pack("<dI", t, bins) + np.asarray(snapshot[1], dtype="<f8").tobytes()
    return dict(schema="linear-hat.gap.parent.v1", sha256=sha256(data).hexdigest(),
                data_base64=base64.b64encode(data).decode("ascii"))


def restore(bundle):
    import base64
    from struct import unpack
    if bundle["schema"] != "linear-hat.gap.parent.v1":
        raise ValueError("unknown schema")
    data = base64.b64decode(bundle["data_base64"], validate=True)
    if len(data) < 12 or sha256(data).hexdigest() != bundle["sha256"]:
        raise ValueError("inconsistent checkpoint")
    t, n = unpack("<dI", data[:12])
    if not .125 <= t <= 4 or not 4 <= n <= 4096 or len(data) != 12+16*(n+1):
        raise ValueError("checkpoint shape")
    prob = np.frombuffer(data[12:], dtype="<f8").reshape(n+1, 2)
    if not np.isfinite(prob).all() or prob.min() < 0 or abs(prob.sum()-1.) > 1e-13:
        raise ValueError("checkpoint outside simplex")
    return np.linspace(0., 10*math.sqrt(t), n+1), prob, 0.


def quantized_replay(checkpoint, rates, s):
    """F64 integration of the physical law after reading Q24 hazard coefficients.

    Separate exponential implementation. Q24 rounding can break reversibility.
    """
    a, b, c, d = rates.ravel()
    q = np.array([[-1., a, c, 0.], [.5, -.5-a, 0., d],
                  [.5, 0., -.5-c, b], [0., .5, .5, -b-d]])
    gaps, masses, _ = checkpoint
    born = masses @ COPY.T
    u, w = grid(16*math.sqrt(s), 96)
    density = half(gaps[:, None]+u[None, :], s)
    jumps = (density.T @ born)*w[:, None]
    return (erf(gaps/(2*math.sqrt(s))) @ born
            +np.sum([expm(q*t) @ v for t, v in zip(u, jumps, strict=True)], axis=0))


def hardware_readout(cp, native):
    # One-hot addresses read four separate weights. The validity check only
    # controls deterministic rate readout, not stochastic event simulation.
    if native:
        if __package__:
            from . import hia_q38 as h
        else:
            import hia_q38 as h
        engine = h.CarryNative()
        check((h.Q, h.S) == (2**24, 2**38), "numeric profile mismatch")
    q, k = 2**24, 2**38
    profiles = []
    for pi in PROFILES:
        real = rule(pi)
        weights = np.rint(real*k).astype(np.int64)
        rows = tuple((i, i, int(a), 0, 0) for i, a in enumerate(weights.ravel()))
        rows += ((0, 0, 0, 0, 0),)*16
        recovered = np.zeros((2, 2))
        for r0, r1 in BITS.tolist():
            word = (q*(1-r1), q*r1, q*(1-r0), q*r0) + (0,)*28
            ref = tuple(divmod(x*row[2]+k//2, k) for x, row in zip(word[:20], rows))
            y, residual = tuple(zip(*ref))
            if native:
                got = engine.step(word, rows, (k//2,)*20)
                check(got == (y, residual), "native integer mismatch")
                y = got[0]
            recovered[0, r1] = (y[0]+y[1])/q
            recovered[1, r0] = (y[2]+y[3])/q
        target = replay(cp, Children(pi), 1.)
        actual = quantized_replay(cp, recovered, 1.)
        delta = float(np.max(abs(real-recovered)))
        bound = 4*delta/math.sqrt(math.pi)
        check(delta <= 2**-25 + 2**-39, "rate budget")
        check(distance(target, actual) <= bound + 1e-11, "coupling budget")
        profiles.append(dict(source_q38=weights.tolist(), observed_rates=recovered.tolist(),
                             max_rate_error=delta, physical_law=actual.tolist(),
                             physical_tv=distance(target, actual), real_tv_limit=bound))
    return dict(native=native, calls=engine.calls if native else 0,
                backend=engine.backend if native else "integer-reference",
                elf_sha256=h.ELF if native else None, profiles=profiles)


def exercise_checkpoint(parent, native):
    truth = parent.checkpoint(256)
    bundle = json.loads(json.dumps(packet(truth, parent.t)))
    restored = restore(bundle)
    check(np.array_equal(restored[1], truth[1]), "payload changed")
    broken = dict(bundle)
    broken["data_base64"] = "A" + broken["data_base64"][1:]
    if broken["data_base64"] == bundle["data_base64"]:
        broken["data_base64"] = "B" + broken["data_base64"][1:]
    try:
        restore(broken)
    except ValueError:
        pass
    else:
        raise ArithmeticError("changed checkpoint accepted")
    return dict(checkpoint=bundle, altered_record_rejected=True, exact_float_roundtrip=True,
                rate_readout=hardware_readout(restored, native))


def upstream_order(clock):
    params = ((.35, .5, .25), (.75, .5, .71))
    def product(p, q):
        return np.kron([1-q, q], [1-p, p])
    pi = product(*(.5/(.5+x[0]) for x in params))
    initial = product(*(x[2] for x in params))
    actual = Children(pi).finish(0., .5) @ initial
    api = clock.common_clock_pair(*params, .5)["probability"]
    right = distance(actual, api[[0, 2, 1, 3]])
    wrong = distance(actual, api)
    check(right < 1e-13 and wrong > .01, "API order")
    return dict(correct_permutation_tv=right, wrong_order_tv=wrong)



def checks(root=None, native=False):
    upstream = None
    if root is not None:
        clock = pin(root, "theta_clock")
        joint = pin(root, "joint_feedback")
        upstream = dict(reference_commit=PIN, verified_source_hashes=HASHES,
                        order_check=upstream_order(clock),
                        rate_matrix_error=0., first_moment_error=0.)
    samples = []
    max_reference, max_bound_ratio, min_mass = 0., 0., 1.
    resolution = {n: [] for n in (8, 16, 32, 64, 128, 256)}
    for t, h, r in ((.125, .25, .05), (1., .75, 1.), (2.25, .5, .65)):
        parent = Parent(t, h, r)
        if upstream is not None:
            value = clock.one_time_mean(h, .5, r, t)["value"][0]
            upstream["first_moment_error"] = max(upstream["first_moment_error"],
                                                 abs(float(value)-parent.marginal()[1]))
        snapshots = {n:parent.checkpoint(n) for n in resolution}
        for pi in PROFILES:
            for eta in ((0., 0.), (.15, .25)):
                child = Children(pi, eta)
                if upstream is not None:
                    diff = float(np.max(abs(child.q-joint.generator(rule(pi), eta))))
                    upstream["rate_matrix_error"] = max(upstream["rate_matrix_error"], diff)
                for s in (.0625, .5, 3.):
                    expected = exact(parent, child, s)
                    other = oracle(parent, pi, eta, s)
                    ref_error = float(np.linalg.norm(other-expected, 1))
                    check(ref_error <= 1e-10, "quadrature disagreement")
                    max_reference = max(max_reference, ref_error)
                    min_mass = min(min_mass, np.min(expected))
                    check(np.min(expected) >= 0. and expected.sum() >= 1.-1e-12, "marked mass")
                    if eta == (0., 0.):
                        check(abs(expected.sum()-1.) <= 2e-12, "nonconservative law")
                    for n, cp in snapshots.items():
                        got = replay(cp, child, s)
                        bound = limit(cp, child, t, s)
                        error = float(np.linalg.norm(got-expected, 1))
                        check(error <= bound+1e-10, "checkpoint bound")
                        check(np.min(got) >= -1e-13, "negative mark mass")
                        max_bound_ratio = max(max_bound_ratio, error/bound)
                        resolution[n].append((error, eta[1], cp[2]))
                    samples.append(dict(t=t, s=s, rates=rule(pi).tolist(), eta=eta,
                                  state=(expected/expected.sum()).tolist(),
                                  log_mgf=math.log(float(expected.sum()))))
    if upstream is not None:
        check(max(upstream["first_moment_error"], upstream["rate_matrix_error"]) < 1e-13,
              "repository API mismatch")
    parent, pi = Parent(1., .75, 1.), PROFILES[0]
    laws = []
    for p in PROFILES:
        q = feedback(p, (0., 0.))
        check(np.max(abs(q@p)) < 1e-13, "stationarity")
        laws.append(dict(target=p, rates=rule(p).tolist(),
                         actual_after_one=exact(parent, Children(p), 1.).tolist()))
    split_checks = []
    for eta in ((0., 0.), (.15, .25)):
        a = Children(pi, eta)
        b = Children(PROFILES[1], eta)
        first, unchanged = two_stages(parent, a, .75, a, 1.25)
        _, changed = two_stages(parent, a, .75, b, 1.25)
        wrong = b.finish(0., 1.25) @ first
        err1 = float(np.linalg.norm(first - exact(parent, a, .75), 1))
        err2 = float(np.linalg.norm(unchanged - exact(parent, a, 2.), 1))
        check(max(err1, err2) < 2e-10, "nonrestart replay disagreement")
        split_checks.append(dict(eta=eta, first_l1=err1, same_rule_final_l1=err2,
                     changed=(changed/changed.sum()).tolist(), changed_log_mgf=math.log(changed.sum()),
                     wrong_reset_l1=float(np.linalg.norm(wrong-changed, 1))))
    results = []
    for n, values in resolution.items():
        results.append(dict(bins=n, probability_payload_bytes=(n+1)*2*8,
          max_tv=max(e/2 for e, k, _ in values if not k),
          max_tilted_unnormalized_l1=max(e for e, k, _ in values if k),
          max_roundoff_repair=max(f for _, _, f in values)))
    return dict(schema="hepta.shared-clock.split.v1", upstream=upstream,
           materialized=exercise_checkpoint(parent, native),
           direct_writes=laws, reference_cases=len(samples), checkpoint_cases=sum(map(len, resolution.values())),
           max_reference_l1=max_reference, min_marked_mass=min_mass,
           max_bound_fraction=max_bound_ratio, grid=results, split_checks=split_checks,
           counterexample=counterexample(), oracle_samples=samples)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", help="source root of the pinned Hepta commit")
    parser.add_argument("--native", action="store_true")
    args = parser.parse_args()
    print(json.dumps(checks(args.upstream, args.native), indent=2, allow_nan=False))
