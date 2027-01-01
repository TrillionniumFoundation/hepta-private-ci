"""Small fixed-H equilibrium reference; exact implicit math, finite-tolerance solves.

New coupling algebra uses NumPy. The unchanged scalar inverse retains its own
SciPy/mpmath dependencies and rejection rules. Gradients concern actual W,
not solver branches, floating-point rounding or a raw tanh parameter.
"""
from dataclasses import dataclass
import math
from types import MappingProxyType
import numpy as np
from fixed_upper import FixedUpperModel


def frozen(value):
    out = np.array(value, dtype=float, copy=True)
    if not np.isfinite(out).all():
        raise ValueError("all entries must be finite")
    out.setflags(write=False)
    return out


def sigmoid(z):
    if not np.isfinite(z).all():
        raise ArithmeticError("nonfinite sigmoid drive")
    exp = np.exp(-np.abs(z))
    return np.where(z >= 0, 1/(1+exp), exp/(1+exp))


@dataclass(frozen=True)
class FieldBatch:
    boundary: np.ndarray
    features: np.ndarray                 # order: normalized Call, Risk, margin
    cost_partials: np.ndarray
    spatial_partials: np.ndarray
    boundary_partial: np.ndarray
    scalar_residual: np.ndarray


@dataclass(frozen=True)
class Equilibrium:
    cost: np.ndarray
    fields: FieldBatch
    s: np.ndarray
    u: np.ndarray
    x: np.ndarray
    encoder_slope: np.ndarray
    parameters: dict
    jacobian: np.ndarray
    drive_slope: np.ndarray
    residual: float
    iterations: int
    scalar_solves: int
    scalar_residual_max: float
    rho_budget: float


class Nonconvergence(ArithmeticError):
    def __init__(self, residual, iterations, scalar_solves):
        self.residual, self.iterations, self.scalar_solves = residual, iterations, scalar_solves
        super().__init__(f"coupled solve did not converge: residual={residual:.6g}, iterations={iterations}")


class CoupledLayer:
    """Finite cost boxes and fixed physical models; no probability grid or resets.

    Endpoint bounds are binary64 estimates inflated by 1%, with an additional
    rho<0.8 guard. This numerical slack is not an interval-arithmetic proof.
    The exact real-arithmetic sufficient bounds are in COUPLED_BOUNDARY.md.
    """
    bound_inflation = 1.01
    rho_limit = 0.8

    def __init__(self, models=None, input_size=2, cost_lower=0.05,
                 cost_upper=0.8, x_lower=-1.5):
        self.models = tuple(models) if models is not None else (FixedUpperModel(),)*3
        self.n, self.input_size = len(self.models), input_size
        if self.n < 1 or not isinstance(input_size, int) or input_size < 1:
            raise ValueError("positive layer and input sizes required")
        self.scalar_solves_total = 0
        self.lower = self.vector(np.broadcast_to(cost_lower, (self.n,)))
        self.upper = self.vector(np.broadcast_to(cost_upper, (self.n,)))
        self.x_lower = self.vector(np.broadcast_to(x_lower, (self.n,)))
        self.H = self.vector([m.upper for m in self.models])
        self.span = frozen(self.upper-self.lower)
        if (np.any(self.span <= 0) or np.any(self.x_lower >= self.H)
                or any(lo <= max(0, m.minimum_cost) for m, lo in zip(self.models, self.lower))):
            raise ValueError("cost and physical boxes must lie in the admissible open domains")
        L, M, B = [], [], []
        for m, lo, hi, xl in zip(self.models, self.lower, self.upper, self.x_lower):
            fp = m.fields(self.inverse(m, lo).boundary)
            fm = m.fields(self.inverse(m, hi).boundary)
            ellmax, lmin = -fm.hprime_zero, fp.length
            amin = fp.curvature/ellmax
            hr, hh = fp.hitting(m.reset), fm.hitting(m.upper)
            dmin, emin = m.missing+m.survival*(1-hr), m.missing+m.survival*(1-hr)**2
            bmax, nmin, amax = 1/(amin*dmin), fp.call(m.upper), m.missing/emin
            gpsi = ellmax*bmax/2
            L.append([(1-hh)/(dmin*nmin), amax*gpsi*(1+m.survival/emin),
                      (m.upper-xl)*bmax/lmin**2])
            M.append([m.reward/(m.discount*nmin), amax*(-m.roots[1])/2, 1/lmin])
            B.append(bmax)
        self.L = frozen(np.array(L).T*self.bound_inflation)
        self.M = frozen(np.array(M).T*self.bound_inflation)
        self.B = frozen(np.array(B)*self.bound_inflation)
        if min(self.L.min(), self.M.min(), self.B.min()) <= 0:
            raise ArithmeticError("unresolved endpoint derivative bounds")
        self.setup_scalar_solves = self.scalar_solves_total
        self.coupling_cap = frozen(4*0.5/(3*self.n*self.span[None, :, None]*self.L[:, None, :]))

    def vector(self, value, size=None):
        out = frozen(value)
        if out.shape != (self.n if size is None else size,):
            raise ValueError("incorrect vector shape")
        return out

    def inverse(self, model, cost):
        self.scalar_solves_total += 1
        return model.solve_cost(float(cost))

    def default_parameters(self):
        n, p = self.n, self.input_size
        grid = np.arange(3*n*n).reshape(3, n, n)
        small = np.arange(n*p).reshape(n, p)
        return dict(W=self.coupling_cap*np.tanh(0.7*np.sin(0.41+grid)),
                    U=0.5*np.cos(0.3+small), V=0.04*np.sin(0.2+np.arange(n*n).reshape(n, n)),
                    bias=np.linspace(-0.2, 0.25, n), E=0.3*np.sin(0.7+small), xi=np.zeros(n))

    def parameters(self, supplied=None):
        p = self.default_parameters() if supplied is None else supplied
        shapes = dict(W=(3, self.n, self.n), U=(self.n, self.input_size),
                      V=(self.n, self.n), bias=(self.n,), E=(self.n, self.input_size), xi=(self.n,))
        if set(p) != set(shapes):
            raise ValueError("parameter names must match the layer interface")
        out = {k: frozen(p[k]) for k in shapes}
        if any(out[k].shape != shapes[k] for k in shapes):
            raise ValueError("incorrect parameter shape")
        gbar = self.span[:, None]/4*np.einsum('aij,aj->ij', np.abs(out['W']), self.L)
        rho = float(np.max(np.sum(gbar, axis=1)))
        if not rho < self.rho_limit:
            raise ValueError("coupling exceeds the numerical contraction budget")
        return MappingProxyType(out), rho

    def fields(self, cost, x):
        cost, x = self.vector(cost), self.vector(x)
        if (np.any(cost < self.lower) or np.any(cost > self.upper)
                or np.any(x < self.x_lower) or np.any(x > self.H)):
            raise ValueError("field arguments outside the declared boxes")
        bs, phis, ks, xs, dbs, residuals = [], [], [], [], [], []
        for m, k, physical in zip(self.models, cost, x):
            sol = self.inverse(m, k)
            f = m.fields(sol.boundary)
            h, hr, scale = f.hitting(physical), f.hitting(m.reset), f.call(m.upper)
            amp = m.missing/(m.missing+m.survival*(1-hr)**2)
            bs.append(sol.boundary)
            phis.append([f.normalized_call(physical), f.risk(physical), (physical-sol.boundary)/f.length])
            ks.append([f.normalized_call_cost_derivative(physical), f.risk_cost_derivative(physical),
                       -sol.db_dcost*(m.upper-physical)/f.length**2])
            xs.append([f.call_slope(physical)/scale, 2*amp*(1-h)*f.hitting_slope(physical), 1/f.length])
            dbs.append(sol.db_dcost)
            residuals.append(max(abs(sol.cost_residual), abs(f.cost-k)))
        return FieldBatch(*(frozen(v) for v in
                            (bs, np.array(phis).T, np.array(ks).T, np.array(xs).T, dbs, residuals)))

    def solve(self, s, u, parameters=None, *, initial=None, tolerance=5e-15, max_iterations=200):
        s, u = self.vector(s), self.vector(u, self.input_size)
        p, rho = self.parameters(parameters)
        if not math.isfinite(tolerance) or tolerance <= 0 or not isinstance(max_iterations, int) or max_iterations < 1:
            raise ValueError("positive finite tolerance and integer iteration budget required")
        cost = self.vector((self.lower+self.upper)/2 if initial is None else initial)
        if np.any(cost < self.lower) or np.any(cost > self.upper):
            raise ValueError("initial cost outside the declared box")
        sx = sigmoid(s+p['E']@u+p['xi'])
        x = frozen(self.x_lower+(self.H-self.x_lower)*sx)
        encoder_slope = frozen((self.H-self.x_lower)*sx*(1-sx))
        start, scalar_max = self.scalar_solves_total, 0.0
        for iteration in range(1, max_iterations+1):
            f = self.fields(cost, x)
            scalar_max = max(scalar_max, float(np.max(f.scalar_residual)))
            z = p['U']@u+p['V']@s+p['bias']+np.einsum('aij,aj->i', p['W'], f.features)
            sig = sigmoid(z)
            target = self.lower+self.span*sig
            residual = float(np.max(np.abs(target-cost)))
            if residual <= tolerance:
                drive_slope = self.span*sig*(1-sig)
                jacobian = drive_slope[:, None]*np.einsum('aij,aj->ij', p['W'], f.cost_partials)
                return Equilibrium(frozen(cost), f, s, u, x, encoder_slope, p, frozen(jacobian),
                                   frozen(drive_slope), residual, iteration,
                                   self.scalar_solves_total-start, scalar_max, rho)
            cost = target
        raise Nonconvergence(residual, max_iterations, self.scalar_solves_total-start)

    def vjp(self, solution, *, boundary=None, features=None, cost=None, tolerance=1e-12):
        """VJP of the exact equilibrium evaluated at the converged numeric state.

        Reports the residual of the adjoint solve; it does not differentiate
        the finite Picard iteration or any branches in the scalar solver.
        """
        f, p = solution.fields, solution.parameters
        bar_b = self.vector(np.zeros(self.n) if boundary is None else boundary)
        bar_k = self.vector(np.zeros(self.n) if cost is None else cost)
        bar_phi = frozen(np.zeros((3, self.n)) if features is None else features)
        if bar_phi.shape != (3, self.n) or not math.isfinite(tolerance) or tolerance <= 0:
            raise ValueError("invalid feature cotangent or adjoint tolerance")
        q = bar_k+f.boundary_partial*bar_b+np.sum(f.cost_partials*bar_phi, axis=0)
        matrix = np.eye(self.n)-solution.jacobian
        adjoint = np.linalg.solve(matrix.T, q)
        residual = float(np.linalg.norm(matrix.T@adjoint-q, 1))
        if not np.isfinite(adjoint).all() or residual > tolerance*(1+np.linalg.norm(q, 1)):
            raise ArithmeticError("adjoint solve did not meet its residual tolerance")
        zeta = solution.drive_slope*adjoint
        bar_x = np.sum(f.spatial_partials*(bar_phi+np.einsum('aij,i->aj', p['W'], zeta)), axis=0)
        bar_encoder = solution.encoder_slope*bar_x
        gradients = dict(W=np.einsum('i,aj->aij', zeta, f.features),
                         U=np.outer(zeta, solution.u), V=np.outer(zeta, solution.s), bias=zeta,
                         E=np.outer(bar_encoder, solution.u), xi=bar_encoder,
                         s=p['V'].T@zeta+bar_encoder,
                         u=p['U'].T@zeta+p['E'].T@bar_encoder)
        if any(not np.isfinite(g).all() for g in gradients.values()):
            raise ArithmeticError("implicit VJP exceeds floating-point range")
        return dict(gradients=gradients, adjoint_residual_l1=residual,
                    adjoint_error_indicator_l1=residual/(1-solution.rho_budget),
                    matrix_condition_inf=float(np.linalg.cond(matrix, np.inf)))
