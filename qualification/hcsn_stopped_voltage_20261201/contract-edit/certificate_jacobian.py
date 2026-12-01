"""Arb enclosures for the two-smooth-contract price map, with m=B=1.

Install python-flint==0.9.0 and run this file with Python 3.10+.
Each rectangle is evaluated with outward-rounded balls, including erf and exp.
"""
import json
from flint import arb, ctx, __version__ as flint_version

ctx.prec = 192
Q = arb
r, delta, sigma, tax, premium = map(Q, ("0.08", "0.02", "0.23", "0.27", "0.08"))
q, k, mu = r + premium, (-(r + premium)).exp(), r - delta - sigma**2/2
sqrt2, sqrt2pi = Q(2).sqrt(), (2 * Q.pi()).sqrt()
a0, x0 = Q("0.6"), Q("0.3")


def components(j):
    w = (mu**2 + 2*sigma**2*j).sqrt()
    return (((w-mu)/sigma**2, -w), ((-w-mu)/sigma**2, w))


eta, neg = (pv[0] for pv in components(r))
scale = sigma**2*(eta-neg)/2
fg = [components(Q(0)), components(q)]


def cdf(z):
    return (-z/sqrt2).erfc()/2


def phi(z):
    return (-z**2/2).exp()/sqrt2pi


def half_gaussian(u, v):
    assert not u.contains(0), "A removable-zero special case would need independent treatment"
    shifted = (-u*v + (u*sigma)**2/2).exp() * cdf(v/sigma-u*sigma)
    return (cdf(v/sigma) - shifted)/u


def passage(terms, x):
    value = derivative = Q(0)
    for p, v in terms:
        z, exponential = (v-x)/sigma, (p*x).exp()
        probability = cdf(z)
        value += exponential * probability
        derivative += exponential*(p*probability-phi(z)/sigma)
    return value, derivative


def transform(terms):
    return sum(half_gaussian(eta-p, v) for p, v in terms)


def resolvent(upper, lower):
    return (upper+lower)/scale, (eta*upper+neg*lower)/scale


def exponential_response(power, x):
    y, tail = (power*x).exp(), (neg*x).exp()
    return resolvent(y/(eta-power), (y-tail)/(power-neg))


def passage_response(terms, x):
    upper = lower = Q(0)
    e_neg = (neg*x).exp()
    for p, v in terms:
        e_p = (p*x).exp()
        upper += e_p * half_gaussian(eta-p, v-x)
        lower += e_neg*half_gaussian(neg-p, v) - e_p*half_gaussian(neg-p, v-x)
    return resolvent(upper, lower)


def cash(coupon, principal):
    amortized = coupon/q
    terminal = k*(principal-amortized)
    fixed = amortized + terminal - ((1-tax)*coupon + principal)
    return amortized, terminal, fixed


def determinant(m):
    return m[0][0]*m[1][1] - m[0][1]*m[1][0]


def solve(m, rhs):
    (a,b), (c,d) = m
    det = determinant(m)
    assert not det.contains(0)
    u, v = rhs
    return (d*u-b*v)/det, (a*v-c*u)/det


j0, jq = map(transform, fg)
f, g = (passage(t, Q(0))[1] for t in fg)


def wall_functional(coupon, principal):
    a, h, fixed = cash(coupon, principal)
    return -fixed/eta + h*j0 + a*jq


matrix = ((wall_functional(1, 0), wall_functional(0, 1)), ((k*f-g)/q, -k*f))
c0, p0 = solve(matrix, [delta/(eta-1) + a0*jq, a0*(1-g)])
dc, dp = solve(matrix, [jq, 1-g])
aa, hh, fixed0 = cash(c0, p0)
da, dh, dfixed = cash(dc, dp)


def basis(x):
    fval, fx = passage(fg[0], x)
    gval, gx = passage(fg[1], x)
    e1, e1x = exponential_response(Q(1), x)
    u1, u1x = exponential_response(Q(0), x)
    uf, ufx = passage_response(fg[0], x)
    ug, ugx = passage_response(fg[1], x)
    e0 = delta*e1 + fixed0*u1 - hh*uf + (a0-aa)*ug
    e0x = delta*e1x + fixed0*u1x - hh*ufx + (a0-aa)*ugx
    ea = dfixed*u1 - dh*uf + (1-da)*ug
    eax = dfixed*u1x - dh*ufx + (1-da)*ugx
    n0 = hh*fval + (aa-a0)*gval
    n0x = hh*fx + (aa-a0)*gx
    na = dh*fval + (da-1)*gval
    nax = dh*fx + (da-1)*gx
    return e0, e0x, ea, eax, n0, n0x, na, nax


def evaluate(local_basis, alpha):
    e0, e0x, ea, eax, n0, n0x, na, nax = local_basis
    shift = alpha - a0
    principal = p0 + dp*shift
    assert principal > 0
    equity, loss = e0 + ea*shift, (n0+na*shift)/principal
    ex, lx = e0x+eax*shift, (n0x+nax*shift)/principal
    la = (na*p0 - n0*dp)/principal**2
    return (equity, loss), ((ex, ea), (lx, la))


def stopped_prices(x, alpha):
    """Instantaneous below-wall liquidation pays alpha*exp(x), where B=m=1."""
    shift = alpha - a0
    a, h, principal = aa+da*shift, hh+dh*shift, p0+dp*shift
    recovery = alpha*x.exp()
    return (Q(0), (a+h-recovery)/principal), (Q(0), -recovery/principal)


def wall_checks():
    continuation = basis(Q(0))
    records = []
    for alpha in map(Q, ("0.57","0.6","0.63")):
        live, jac = evaluate(continuation, alpha)
        stop, stop_x = stopped_prices(Q(0), alpha)
        gaps = (live[0]-stop[0], live[1]-stop[1], jac[0][0]-stop_x[0], jac[1][0]-stop_x[1])
        assert all(gap.contains(0) and abs(gap)<Q("1e-48") for gap in gaps)
        records.append({"alpha":alpha.str(8), "absolute_gap_bound":"1e-48"})
    return records


def inverse(m):
    (a,b), (c,d) = m
    det = determinant(m)
    return ((d/det, -b/det), (-c/det, a/det))


def row_error(precond, jac, radii, i):
    errs = []
    for j in range(2):
        product = sum(precond[i][k]*jac[k][j] for k in range(2))
        errs.append(abs((int(i == j) - product) * radii[j]/radii[i]))
    return sum(errs)


def text_bounds(b):
    # These strings give separate outward endpoint balls for inspection.
    return [b.lower().str(16), b.upper().str(16)]


def partition(center, radius, count):
    nodes = [center-radius+2*radius*i/count for i in range(count+1)]
    return [low.union(high) for low, high in zip(nodes, nodes[1:])]


def certify_corners(center_prices, precond, radii):
    """Round proposed iterates to dyadics, then certify with the true residual."""
    results = []
    for sign_e in (-1, 1):
        for sign_l in (-1, 1):
            changes = (sign_e*Q("0.0015"), sign_l*Q("0.0015"))
            target = [center_prices[i]+changes[i] for i in range(2)]
            z = (x0.mid(), a0.mid())
            for step in range(64):
                observed, _ = evaluate(basis(z[0]), z[1])
                residual = [observed[i]-target[i] for i in range(2)]
                correction = [sum(row[j]*residual[j] for j in range(2)) for row in precond]
                if all(abs(correction[i])/radii[i] < Q("1e-21") for i in range(2)):
                    break
                z = tuple((z[i]-correction[i]).mid() for i in range(2))
                assert abs(z[0]-x0)<radii[0] and abs(z[1]-a0)<radii[1]
            else:
                raise ArithmeticError("The target residual did not contract")
            # a posteriori fixed-point error <= scaled fixed-point residual/(1-0.111)
            pad = Q("1e-21")/(1-Q("0.111"))
            certified = [(z[i]-radii[i]*pad).union(z[i]+radii[i]*pad) for i in range(2)]
            results.append({"signs":[sign_e,sign_l], "updates":step,
                            "certified_root":[v.str(24) for v in certified]})
    return results


def run():
    center_prices, jac0 = evaluate(basis(x0), a0)
    # Fixed actual preconditioner is the inverse of the exact center Jacobian.
    # Entries of its Arb enclosure are reused on every box.
    precond = inverse(jac0)
    radii = (Q("0.0025"), Q("0.03"))
    xboxes, aboxes = partition(x0, radii[0], 64), partition(a0, radii[1], 32)
    bounds = {}

    def record(key, ball):
        bounds[key] = bounds[key].union(ball) if key in bounds else ball

    for xb in xboxes:
        local = basis(xb)
        for ab in aboxes:
            shift = ab-a0
            principal, coupon = p0+dp*shift, c0+dc*shift
            record("principal_minus_recovery", principal-ab)
            record("amortized_minus_recovery", coupon/q-ab)
            record("coupon", coupon)
            _, jac = evaluate(local, ab)
            for i, row in enumerate(jac):
                for j, item in enumerate(row):
                    record(f"J{i}{j}", item)
                record(f"scaled_contraction_rowsum_{i}", row_error(precond, jac, radii, i))
                record(f"scaled_target_shift_{i}", Q("0.0015")/radii[i]*sum(abs(v) for v in precond[i]))
            record("determinant", determinant(jac))

    # ||I-D^-1 A J D||_infty and the two affine target shifts share row index.
    # Rowwise inequalities imply contraction and a self-map of the closed box.
    for i in range(2):
        bound = bounds[f"scaled_contraction_rowsum_{i}"]+bounds[f"scaled_target_shift_{i}"]
        record(f"selfmap_row_{i}", bound)
    assert Q("-0.093453") < bounds["determinant"] < Q("-0.077581")
    assert bounds["J00"] > 1 and bounds["J01"] < 0
    assert bounds["J10"] < 0 and bounds["J11"] < 0
    frobenius_squared = sum(abs(bounds[f"J{i}{j}"])**2 for i in range(2) for j in range(2))
    assert frobenius_squared < Q("1.33")**2
    assert Q("0.077581")/Q("1.33") > Q("0.0583")
    for key in ("coupon","amortized_minus_recovery","principal_minus_recovery"):
        assert bounds[key] > 0, key
    for i in range(2):
        assert bounds[f"scaled_contraction_rowsum_{i}"] < Q("0.111")
        assert bounds[f"selfmap_row_{i}"] < Q("0.999")
    return {
        "library": f"python-flint {flint_version}", "precision_bits": ctx.prec,
        "interval_note": "Signed ball lower endpoints for norm estimates can be negative. Only their rigorous upper endpoints are used.",
        "variables": ["log_margin","recovery"], "prices": ["equity / B","(amortized + terminal - new_bond) / principal"],
        "parameters": {"rate":"0.08", "dividend":"0.02", "volatility":"0.23", "tax":"0.27", "premium":"0.08","maturity":"1","barrier":"1"},
        "domain": [["0.2975","0.3025"],["0.57","0.63"]], "partition":[len(xboxes),len(aboxes)],
        "center_prices": [v.str(32) for v in center_prices],
        "center_determinant": determinant(jac0).str(32),
        "center_jacobian": [[v.str(32) for v in row] for row in jac0],
        "contract_matrix_determinant": determinant(matrix).str(32),
        "center_coupon_principal": [v.str(32) for v in (c0,p0)],
        "derivative_coupon_principal": [v.str(32) for v in (dc,dp)],
        "wall_value_and_slope_checks": wall_checks(),
        "verified_target_corners": certify_corners(center_prices, precond, radii),
        "singular_value_lower_bound":"0.0583",
        "target_sup_norm_radius": "0.0015", "bound_endpoint_balls": {k:text_bounds(v) for k,v in bounds.items()},
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
