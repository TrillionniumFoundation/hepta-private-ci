"""Converged finite-difference checks of the coupled reference; no training."""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import platform
import time
import numpy as np
from coupled import CoupledLayer, Nonconvergence, sigmoid


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def loss(solution, weights):
    return float(np.dot(weights['boundary'], solution.fields.boundary)
                 +np.sum(weights['features']*solution.fields.features)
                 +np.dot(weights['cost'], solution.cost))


class Qualification:
    def __init__(self):
        self.layer = CoupledLayer()
        self.forward_calls, self.forward_scalar_solves = 0, 0
        self.max_forward_residual = self.max_scalar_residual = self.max_adjoint_residual = 0.0
        self.min_iterations, self.max_iterations = 10**9, 0
        self.cases = {}

    def solve(self, s, u, parameters, initial=None):
        result = self.layer.solve(s, u, parameters, initial=initial, tolerance=2e-15)
        self.forward_calls += 1
        self.forward_scalar_solves += result.scalar_solves
        self.max_forward_residual = max(self.max_forward_residual, result.residual)
        self.max_scalar_residual = max(self.max_scalar_residual, result.scalar_residual_max)
        self.min_iterations = min(self.min_iterations, result.iterations)
        self.max_iterations = max(self.max_iterations, result.iterations)
        require(result.scalar_solves == result.iterations*self.layer.n, "scalar solve accounting mismatch")
        require(result.residual <= 2e-15, "unconverged qualification forward")
        require(np.max(np.sum(np.abs(result.jacobian), axis=1)) <= result.rho_budget,
                "local Jacobian exceeds numerical budget")
        return result

    def anchor(self, mode):
        layer = self.layer
        p = layer.default_parameters()
        s, u, target = np.array([-0.1, 0.2, 0.05]), np.array([0.15, -0.2]), np.array([0.16, 0.35, 0.62])
        b = layer.fields(target, layer.x_lower).boundary
        offsets = {'stopped': [-0.12, -0.18, -0.24], 'active': [0.2, 0.35, 0.5], 'contact': [0, 0, 0]}
        x = b+np.array(offsets[mode])
        fraction = (x-layer.x_lower)/(layer.H-layer.x_lower)
        p['xi'] = np.log(fraction/(1-fraction))-s-p['E']@u
        actual_x = layer.x_lower+(layer.H-layer.x_lower)*sigmoid(s+p['E']@u+p['xi'])
        f = layer.fields(target, actual_x)
        t = (target-layer.lower)/layer.span
        p['bias'] = np.log(t/(1-t))-p['U']@u-p['V']@s-np.einsum('aij,aj->i', p['W'], f.features)
        return s, u, p, target

    def fd(self, s, u, p, weights, name, direction, step):
        values = []
        # Each side independently converges from a different box corner.
        for sign, initial in [(1, self.layer.lower), (-1, self.layer.upper)]:
            pp, ss, uu = {k: v.copy() for k, v in p.items()}, s.copy(), u.copy()
            if name == 's':
                ss += sign*step*direction
            elif name == 'u':
                uu += sign*step*direction
            else:
                pp[name] += sign*step*direction
            values.append(loss(self.solve(ss, uu, pp, initial), weights))
        return (values[0]-values[1])/(2*step)

    def derivatives(self, s, u, p, result, weights, step):
        before = self.layer.scalar_solves_total
        reverse = self.layer.vjp(result, **weights)
        require(before == self.layer.scalar_solves_total, "adjoint unexpectedly called scalar inverse")
        self.max_adjoint_residual = max(self.max_adjoint_residual, reverse['adjoint_residual_l1'])
        worst, by_variable = 0.0, {}
        for name in ('u', 's', 'W', 'U', 'V', 'bias', 'E', 'xi'):
            gradient = reverse['gradients'][name]
            directions = []
            if name in ('u', 's', 'W'):
                for index in np.ndindex(gradient.shape):
                    direction = np.zeros_like(gradient)
                    direction[index] = 1
                    directions.append(direction)
            else:
                direction = np.sin(0.37+np.arange(gradient.size)).reshape(gradient.shape)
                directions.append(direction/np.linalg.norm(direction))
            error = 0.0
            for direction in directions:
                expected = float(np.sum(gradient*direction))
                finite_difference = self.fd(s, u, p, weights, name, direction, step)
                error = max(error, abs(finite_difference-expected)/(1+abs(expected)))
            by_variable[name] = error
            worst = max(worst, error)
        return worst, by_variable, reverse

    def run(self):
        weights = dict(boundary=np.array([-0.5, 0.3, 0.4]), cost=np.array([0.2, -0.1, 0.05]),
                       features=np.array([[0.2, -0.3, 0.5], [0.7, 0.1, -0.4], [-0.2, 0.6, 0.3]]))
        for mode in ('stopped', 'active', 'contact'):
            s, u, p, target = self.anchor(mode)
            result = self.solve(s, u, p)
            lower = self.solve(s, u, p, self.layer.lower)
            upper = self.solve(s, u, p, self.layer.upper)
            agreement = float(np.max(np.abs(lower.cost-upper.cost)))
            require(agreement < 2e-14 and np.max(np.abs(result.cost-target)) < 2e-14,
                    "corner solves disagree with the constructed equilibrium")
            gap = result.x-result.fields.boundary
            require((np.all(gap < -0.1) if mode == 'stopped' else np.all(gap > 0.1))
                    if mode != 'contact' else np.max(np.abs(gap)) < 5e-14, "wrong contact regime")
            coarse, by_variable, reverse = self.derivatives(s, u, p, result, weights, 2e-5)
            fine = None
            if mode == 'contact':
                fine, by_variable, reverse = self.derivatives(s, u, p, result, weights, 1e-5)
                require(fine < 2e-5 and fine <= 0.7*coarse+5e-10, "contact finite differences fail to improve")
            else:
                require(coarse < 2e-7, "interior/stopped implicit gradient mismatch")
            messages = {}
            for message in ('boundary', 'margin'):
                w = dict(boundary=np.zeros(3), cost=np.zeros(3), features=np.zeros((3, 3)))
                if message == 'boundary':
                    w['boundary'] = np.array([0.4, -0.7, 0.2])
                else:
                    w['features'][2] = [0.4, -0.7, 0.2]
                vjp = self.layer.vjp(result, **w)
                self.max_adjoint_residual = max(self.max_adjoint_residual, vjp['adjoint_residual_l1'])
                error = 0.0
                for name in ('u', 'W'):
                    g = vjp['gradients'][name]
                    direction = np.cos(0.29+np.arange(g.size)).reshape(g.shape)
                    direction /= np.linalg.norm(direction)
                    expected = float(np.sum(g*direction))
                    fd = self.fd(s, u, p, w, name, direction, 1e-5)
                    error = max(error, abs(fd-expected)/(1+abs(expected)))
                require(error < (2e-5 if mode == 'contact' else 2e-7), "boundary-message VJP mismatch")
                messages[message+'_only_scaled_error'] = error
            self.cases[mode] = dict(cost=result.cost.tolist(), boundary=result.fields.boundary.tolist(),
                contact_gap=gap.tolist(), rho_budget=result.rho_budget, corner_solution_difference=agreement,
                forward_residual=result.residual, forward_cost_error_indicator=result.residual/(1-result.rho_budget),
                forward_iterations=result.iterations, scalar_solves=result.scalar_solves,
                scalar_residual_max=result.scalar_residual_max,
                coarse_step=2e-5, coarse_scaled_error=coarse, fine_step=1e-5 if fine is not None else None,
                fine_scaled_error=fine, scaled_error_by_variable=by_variable, **messages,
                input_gradient=reverse['gradients']['u'].tolist(),
                coupling_gradient=reverse['gradients']['W'].tolist(),
                adjoint_residual_l1=reverse['adjoint_residual_l1'], matrix_condition_inf=reverse['matrix_condition_inf'])
        require(np.all(p['W'] != 0) and np.linalg.norm(p['W']-p['W'].transpose(0, 2, 1)) > 0,
                "reference must use nonzero nonsymmetric coupling")
        try:
            self.layer.solve(s, u, p, initial=self.layer.lower, tolerance=1e-30, max_iterations=1)
        except Nonconvergence as error:
            require(error.scalar_solves == 3 and error.residual > 1e-30, "incorrect rejection accounting")
            rejection = dict(residual=error.residual, scalar_solves=error.scalar_solves, iterations=error.iterations)
        else:
            raise AssertionError("nonconvergence was silently accepted")
        for invalid in ('budget', 'input', 'initial'):
            pp, uu, initial = {k: v.copy() for k, v in p.items()}, u.copy(), self.layer.lower.copy()
            if invalid == 'budget':
                pp['W'] *= 100
            elif invalid == 'input':
                uu[0] = np.nan
            else:
                initial[0] -= 0.01
            try:
                self.layer.solve(s, uu, pp, initial=initial)
            except ValueError:
                pass
            else:
                raise AssertionError(f"invalid {invalid} was accepted")
        return dict(cases=self.cases, rejected_nonconvergence=rejection,
                    rejected_invalid_inputs=['coupling_budget', 'nonfinite_input', 'initial_outside_box'])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=Path(__file__).with_name('COUPLED_QUALIFICATION.json'))
    args = parser.parse_args()
    start = time.perf_counter()
    q = Qualification()
    report = q.run()
    root = Path(__file__).parent
    sources = ['coupled.py', 'qualify_coupled.py', 'COUPLED_BOUNDARY.md', 'fixed_upper.py', 'qualify.py', 'LOCAL_QUALIFICATION.json']
    report.update(status='passed', scope='three-cell fixed-H equilibrium and implicit gradients; no training or flow test',
        dependencies=dict(python=platform.python_version(), numpy=np.__version__),
        sources_sha256={name: hashlib.sha256((root/name).read_bytes()).hexdigest() for name in sources},
        physics=[asdict(m) for m in q.layer.models], cost_lower=q.layer.lower.tolist(), cost_upper=q.layer.upper.tolist(),
        x_lower=q.layer.x_lower.tolist(), derivative_cost_bounds=q.layer.L.tolist(),
        derivative_space_bounds=q.layer.M.tolist(), boundary_cost_bounds=q.layer.B.tolist(),
        bound_inflation=q.layer.bound_inflation, rho_limit=q.layer.rho_limit,
        numerical_bound_caveat='Binary64 endpoint estimates with 1% inflation and rho<0.8 guard; not interval-enclosed bounds.',
        derivative_scope='Exact mathematical equilibrium VJP evaluated at the converged floating-point state; no solver-branch derivative.',
        setup_scalar_solves=q.layer.setup_scalar_solves, forward_calls=q.forward_calls,
        forward_scalar_solves=q.forward_scalar_solves, total_scalar_solves=q.layer.scalar_solves_total,
        forward_iteration_range=[q.min_iterations, q.max_iterations],
        max_forward_residual=q.max_forward_residual, max_scalar_residual=q.max_scalar_residual,
        max_adjoint_residual_l1=q.max_adjoint_residual, elapsed_seconds=time.perf_counter()-start)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps({key: report[key] for key in ('status', 'forward_calls', 'total_scalar_solves',
          'max_forward_residual', 'max_adjoint_residual_l1', 'elapsed_seconds')}, indent=2))


if __name__ == '__main__':
    main()
