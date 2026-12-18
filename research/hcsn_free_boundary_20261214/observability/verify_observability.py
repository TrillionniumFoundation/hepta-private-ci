"""Exact observation-jet identities and finite probes of the existing clock cell.

Run: python verify_observability.py --output observability_results.json
Requires SymPy, NumPy, SciPy, and the unchanged parent clock/field/table files.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import scipy
import sympy as sp
from numpy.polynomial.chebyshev import chebder, chebval
from scipy.optimize import brentq

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
sys.path.insert(0, str(PARENT))
from bounded_clock import BoundedClock
from liquidity_field import channels_numpy


def symbolic_checks():
    x, h, z, eta = sp.symbols("x h z eta", real=True)
    q, b = sp.Function("q")(x), sp.Function("b")(z)
    f, gh = sp.Function("f")(x, z), sp.Function("gh")(x, h, z)
    bz, s = sp.diff(b, z), 2*x-z
    velocity = sp.Matrix([q*(h+f-bz*eta*s), q*gh, eta*q*s])
    state = sp.Matrix([x, h, z])
    lie = lambda a: (sp.Matrix([a]).jacobian(state)*velocity)[0]
    jet = sp.Matrix([b, lie(b), lie(lie(b))])
    D = sp.diff(q, x)*s+2*q
    determinant = eta**2*bz**3*D**2*q
    residual = sp.simplify(jet.jacobian(state).det()-determinant)
    raw = sp.simplify(determinant.subs(sp.diff(q, x), 0).subs(q, 1))
    assert residual == 0 and sp.simplify(raw-4*eta**2*bz**3) == 0
    xs, hs, zs = [sp.symbols(k+"1:3", real=True) for k in ("x", "h", "z")]
    es, ws = sp.symbols("eta1:3"), sp.symbols("w12 w21")
    qs = [sp.Function("q"+str(i))(xs[i]) for i in range(2)]
    bs = [sp.Function("b"+str(i))(zs[i]) for i in range(2)]
    vxs, vzs = [], []
    for i in range(2):
        f_i = sp.Function("f"+str(i))(xs[i], zs[i])
        vz = es[i]*qs[i]*(2*xs[i]-zs[i])
        vzs.append(vz)
        vxs.append(qs[i]*(hs[i]+f_i+ws[i]*bs[1-i])-sp.diff(bs[i], zs[i])*vz)
    state2 = sp.Matrix([*zs, *xs, *hs])
    velocity2 = sp.Matrix([*vzs, *vxs, sp.Symbol("gh1"), sp.Symbol("gh2")])
    lie2 = lambda a: (sp.Matrix([a]).jacobian(state2)*velocity2)[0]
    jet2 = sp.Matrix([*bs, *map(lie2, bs), *[lie2(lie2(a)) for a in bs]])
    expected2 = sp.prod(es[i]**2*sp.diff(bs[i], zs[i])**3*qs[i]*
                       (sp.diff(qs[i], xs[i])*(2*xs[i]-zs[i])+2*qs[i])**2 for i in range(2))
    coupled_residual = sp.simplify(jet2.jacobian(state2).det()-expected2)
    assert coupled_residual == 0
    U = sp.Rational(*float(.3).as_integer_ratio())
    poly = (x+1)*(U-x)/U
    qp0 = sp.diff(poly, x).subs(x, 0)
    zfold = 2/qp0
    fold_D = sp.simplify(qp0*(-zfold)+2*poly.subs(x, 0))
    assert fold_D == 0 and poly.subs(x, 0) == 1
    return {"state_order": ["x", "h", "z"], "jet_order": ["b", "db/dt", "d2b/dt2"],
            "single_determinant_formula": str(determinant),
            "single_residual": str(residual), "raw_determinant": str(raw),
            "coupled_two_cell_residual": str(coupled_residual),
            "fold": {"U": str(U), "qprime0": str(qp0), "z": str(zfold),
                     "z_float": float(zfold), "q": "1", "D": str(fold_D)}}


def finite_checks(zfold):
    clock = BoundedClock()
    theta = np.array(clock.protocol["theta"], dtype=np.float64)
    low, high, eta = clock.low, clock.high, theta[1]
    beta = clock.static["matrix"][:, 0]
    def evaluate(y, amp=theta[2]):
        x, h, z = np.asarray(y)
        th = theta.copy(); th[2] = amp
        conditioned, bz0 = clock.boundary(np.array([z]), th)
        b, bz = conditioned["b"][0], bz0[0]
        t, half = np.tanh(z), clock.static["half"]
        n = amp*t/half
        bz2 = (chebval(n, chebder(beta, 2))/half**2*(amp*(1-t*t))**2
               -chebval(n, chebder(beta))/half*2*amp*t*(1-t*t))
        A, R = channels_numpy(conditioned, np.array([x]))[0, 1:]
        q = (x-low)*(high-x)/(-low*high)
        D = (high+low-2*x)/(-low*high)*(2*x-z)+2*q
        vx = q*(-(1+.25*A/(1+A))*(x-.05)-1.62*R+h-bz*eta*(2*x-z))
        vz = eta*q*(2*x-z)
        jet = np.array([b, bz*vz, bz2*vz*vz+bz*eta*(D*vx-q*vz)])
        return jet, (bz, bz2, q, D, A, R, vx, vz)
    rows = []
    for label, y, amp in [("protocol_first_cell", [.018, 0., .3], theta[2]),
                          ("rounded_exact_fold", [0., 0., zfold], theta[2]),
                          ("zero_amplitude", [.018, 0., .3], 0.)]:
        y = np.array(y); jet, (bz, bz2, q, D, A, R, vx, vz) = evaluate(y, amp)
        J = np.column_stack([evaluate(y+1j*1e-28*np.eye(3)[i], amp)[0].imag/1e-28 for i in range(3)])
        row = {"label": label, "state_x_h_z": y.tolist(), "amplitude": float(amp),
               "jet": jet.tolist(), "jacobian": J.tolist(), "singular_values_unscaled": np.linalg.svd(J, compute_uv=False).tolist(),
               "q": float(q), "D": float(D), "b_z": float(bz),
               "det_observed": float(np.linalg.det(J)), "det_formula": float(eta**2*bz**3*D**2*q)}
        if label == "protocol_first_cell":
            zr = brentq(lambda zz: evaluate([y[0], y[1], zz])[0][0]-jet[0], .25, .35, xtol=5e-15)
            _, (bzr, bzzr, *_) = evaluate([y[0], y[1], zr])
            zdot = jet[1]/bzr
            xr = brentq(lambda xx: eta*(xx-low)*(high-xx)/(-low*high)*(2*xx-zr)-zdot, .016, .020, xtol=5e-15)
            _, (_, _, qr, Dr, Ar, Rr, *_) = evaluate([xr, 0., zr])
            zddot = (jet[2]-bzzr*zdot**2)/bzr
            xdot = (zddot+eta*qr*zdot)/(eta*Dr)
            hr = xdot/qr+(1+.25*Ar/(1+Ar))*(xr-.05)+1.62*Rr+bzr*eta*(2*xr-zr)
            rebuilt = np.array([xr, hr, zr])
            coord = np.array([np.log((y[0]-low)/(high-y[0])), y[1], y[2]])
            rhs = clock.rhs(coord, theta)
            physical = rhs*np.array([(y[0]-low)*(high-y[0])/(high-low), 1., 1.])
            expected = np.array([vx, q*.03*(1.62*R-y[1]), vz])
            row.update(reconstructed_state=rebuilt.tolist(), max_reconstruction_error=float(abs(rebuilt-y).max()),
                       parent_rhs_max_error=float(abs(physical-expected).max()))
            assert np.allclose(row["det_observed"], row["det_formula"], rtol=1e-10, atol=0)
            assert row["max_reconstruction_error"] < 1e-10 and row["parent_rhs_max_error"] < 1e-12
        if label == "zero_amplitude":
            assert np.array_equal(J, np.zeros((3, 3))) and jet[1] == jet[2] == 0
        rows.append(row)
    return {"theta": theta.tolist(), "complex_step": 1e-28, "cases": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=HERE/"observability_results.json")
    args = parser.parse_args()
    symbolic = symbolic_checks()
    sources = ["bounded_clock.py", "bounded_clock_protocol_v1.json", "liquidity_field.py", "liquidity_field_table_v1.json"]
    result = {"schema": "hcsn-observation-jet-review-v1", "symbolic": symbolic,
              "finite": finite_checks(symbolic["fold"]["z_float"]),
              "source_sha256": {name: hashlib.sha256((PARENT/name).read_bytes()).hexdigest() for name in sources},
              "versions": {"sympy": sp.__version__, "numpy": np.__version__, "scipy": scipy.__version__}}
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "symbolic": symbolic}, ensure_ascii=False))
