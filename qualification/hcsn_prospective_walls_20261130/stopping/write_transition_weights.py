"""Write the transition logits of an interior directed wall layer to a specified response."""
import json

import numpy as np
import torch

from chain_response import coupled_grid
from directed_response import directed_cases, gain_function
from finite_edit import solve
from graph_kernel import reference_kernel
from verify_boundary_graph import make_graph


class ContourResponse:
    """Two local inverse branches around the distinct eigenvalues of the reference generator."""

    def __init__(self, gain, count):
        self.branches = []
        for center, radius in ((0., .014), (1.1, .24)):
            phase = np.exp(2j*np.pi*np.arange(count)/count)
            dz = radius * phase
            z = center + dz
            w = np.asarray([gain(x) for x in z])
            modes = np.fft.fftfreq(count, d=1/count)
            # On a periodic contour, dw/dtheta = IFFT(i k FFT(w)).
            dw = np.fft.ifft(1j*modes*np.fft.fft(w))
            self.branches.append((z, dz/count, w, dw/(1j*count)))

    def forward_and_derivative(self, generator, directions):
        n = len(generator)
        eye = np.eye(n)
        result = np.zeros((n,n), dtype=complex)
        tangent = np.zeros((len(directions),n,n), dtype=complex)
        for z, weight, w, _ in self.branches:
            for zi, wi, fi in zip(z,weight,w):
                inv = np.linalg.inv(zi*eye+generator)
                result += wi*fi*inv
                for h, step in enumerate(directions):
                    tangent[h] -= wi*fi*(inv @ step @ inv)
        if max(np.max(abs(result.imag)), np.max(abs(tangent.imag), initial=0)) > 1e-8:
            raise ArithmeticError("unresolved forward contour")
        return result.real, tangent.real

    def inverse(self, target, static_gain):
        eye = np.eye(len(target))
        if np.max(abs(target.sum(axis=1)-static_gain)) > 1e-10:
            raise ValueError("target violates the constant-wall response")
        values = np.linalg.eigvals(target)
        covered = np.zeros(len(values))
        recovered = np.zeros(target.shape, dtype=complex)
        separations = []
        for z, _, w, weight in self.branches:
            shifted = w[:,None]-values[None,:]
            winding = np.angle(np.roll(shifted,-1,axis=0)/shifted).sum(axis=0)/(2*np.pi)
            rounded = np.rint(winding)
            if np.any(np.abs(winding-rounded) > 1e-8) or np.any((rounded<0)|(rounded>1)):
                raise ValueError("ambiguous inverse branch")
            covered += rounded
            separations.append(float(np.min(abs(shifted))))
            for zi, wi, dwi in zip(z,w,weight):
                recovered -= zi*dwi*np.linalg.inv(wi*eye-target)
        if np.any(covered != 1) or np.max(abs(recovered.imag)) > 1e-8:
            raise ValueError("target does not have the selected local real inverse")
        return recovered.real, separations


def main():
    torch.set_num_threads(1)
    f = gain_function()
    q, analytic = directed_cases(f)[0]["defective"]
    t = ContourResponse(f, 128)
    directions = []
    off = ~np.eye(4,dtype=bool)
    for i,j in zip(*np.nonzero(off)):
        step = np.zeros_like(q)
        step[i,j], step[i,i] = 1., -1.
        directions.append(step)
    current, derivative = t.forward_and_derivative(q,directions)
    design = derivative[:,off].T
    if np.max(abs(current-analytic)) > 1e-8:
        raise ArithmeticError("contour disagrees with analytic Jordan formula")
    # Independently specified desired changes, with row sums restored at the diagonal.
    delta = .001 * np.array([[0,5,-3,1],[-2,0,4,-1],[1,-3,0,2],[4,1,-2,0]],dtype=float)
    delta -= np.diag(delta.sum(axis=1))
    desired = analytic+delta
    linear_rates = np.linalg.solve(design,delta[off])
    linear_q = q+np.tensordot(linear_rates,directions,axes=1)
    direct_q, gaps = t.inverse(desired,f(0))
    linear_map, _ = t.forward_and_derivative(linear_q,[])
    direct_map, _ = t.forward_and_derivative(direct_q,[])
    if direct_q[off].min() <= 0 or np.max(abs(direct_q.sum(axis=1))) > 1e-9:
        raise ArithmeticError("target is not an admissible generator")
    fine = ContourResponse(f,192)
    refined, _ = fine.inverse(desired,f(0))
    if np.max(abs(refined-direct_q)) > 1e-9:
        raise ArithmeticError("contour refinement changed the write")
    p = np.eye(4)+direct_q/1.5
    if p.min() <= 0:
        raise ValueError("inadmissible edge-logit write at the specified uniformization rate")
    graph = make_graph(q, reference_kernel(1.5, 5e-4))
    with torch.no_grad():
        before = graph(torch.eye(4, dtype=torch.float64)).numpy()
        original_logits = graph.edge_logits.clone()
        graph.edge_logits.copy_(torch.from_numpy(np.log(p[graph.source.numpy(),graph.destination.numpy()])))
        after = graph(torch.eye(4, dtype=torch.float64)).numpy()
        logit_change = float((graph.edge_logits-original_logits).abs().max())
    pde = []
    for nx,nt in ((300,300),(700,1400),(900,2000)):
        base, edited = (coupled_grid(g,nx,nt) for g in (q,direct_q))
        pde.append(dict(space=nx,time=nt,absolute_target_error=float(np.max(abs(edited-desired))),
                        differential_edit_error=float(np.max(abs(edited-base-delta)))))
    costs = np.array([.20,-.10,.15,-.05])
    finite_targets = []
    predicted = delta@costs
    for nx,nt in ((300,400),(600,850)):
        positive0, check0 = solve(costs,q,nx,nt)
        positive1, check1 = solve(costs,direct_q,nx,nt)
        negative0, check2 = solve(-costs,q,nx,nt)
        negative1, check3 = solve(-costs,direct_q,nx,nt)
        finite_targets.append(dict(space=nx,time=nt,positive_transition_edit=(positive1-positive0).tolist(),
            single_positive_max_error=float(np.max(abs(positive1-positive0-predicted))),
            symmetric_error=float(np.max(abs((positive1-positive0-negative1+negative0)/2-predicted))),
            minimum_continuation_equity=min(c["minContinuationEquity"] for c in (check0,check1,check2,check3)),
            maximum_stopping_flow=max(c["maxStoppingFlow"] for c in (check0,check1,check2,check3))))
    invalid = desired.copy()
    invalid[0,1] += .01
    rejected = False
    try:
        t.inverse(invalid,f(0))
    except ValueError:
        rejected=True
    if (not rejected or pde[-1]["differential_edit_error"]>2e-6 or
            np.max(abs(after-before-delta))>2e-6):
        raise ArithmeticError("failed physical or trainable-weight validation")
    print(json.dumps(dict(initial_generator=q.tolist(), desired_wall_change=delta.tolist(),
        edited_generator=direct_q.tolist(), edited_transition=p.tolist(),
        edited_spectrum=[[float(z.real),float(z.imag)] for z in np.linalg.eigvals(-direct_q)],
        maximum_logit_change=logit_change, off_diagonal_rate_margin=float(direct_q[off].min()),
        frechet_condition_two=float(np.linalg.cond(design)),
        one_linear_solve_response_error=float(np.max(abs(linear_map-desired))),
        inverse_contour_response_error=float(np.max(abs(direct_map-desired))),
        inverse_contour_refinement=float(np.max(abs(direct_q-refined))),
        eigenvalue_to_contour_gaps=gaps,
        torch_absolute_target_error=float(np.max(abs(after-desired))),
        torch_differential_edit_error=float(np.max(abs(after-before-delta))),
        physical_cost_probe=costs.tolist(), requested_finite_probe_response=predicted.tolist(),
        nonlinear_walls=finite_targets,
        independent_coupled_pde=pde, rejected_constant_violating_target=rejected),indent=2))


if __name__ == "__main__":
    main()
