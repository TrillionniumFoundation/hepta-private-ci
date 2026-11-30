"""Validate sparse boundary propagation, conditional BP and a large directed ring."""
import json

import numpy as np
import torch

from boundary_graph import BoundaryGraph
from directed_response import directed_cases, gain_function
from graph_kernel import reference_kernel, shorten_for_mixing


def make_graph(q, spec):
    p = np.eye(len(q)) + q / spec["gamma"]
    if p.min() < -1e-14:
        raise ValueError("uniformization rate below the maximum exit rate")
    source, destination = np.nonzero(p > 1e-14)
    return BoundaryGraph(len(q), source, destination, p[source, destination],
                         spec["coefficients"], spec["static_gain"])


def main():
    torch.set_num_threads(1)
    torch.manual_seed(3802)
    f = gain_function(4096)
    cases, _, _ = directed_cases(f)
    audit = []
    for tol in (.05, .005, .0005):
        spec = reference_kernel(1.5, tol)
        fine = reference_kernel(1.5, tol, panels=4096)
        err_coeff = np.linalg.norm(np.subtract(spec["coefficients"], fine["coefficients"]), 1)
        row = dict(requested=tol, degree=spec["degree"], quadrature_weight_change_l1=float(err_coeff),
                   analytic_relative_operator_bound=spec["analytic_relative_operator_bound"], errors={})
        for name, (q, exact) in cases.items():
            model = make_graph(q, spec)
            with torch.no_grad():
                measured = model(torch.eye(4, dtype=torch.float64)).numpy()
            rel = np.linalg.norm(measured - exact, np.inf) / f(0)
            if rel > spec["analytic_relative_operator_bound"] + 2 * err_coeff + 1e-7:
                raise ValueError(f"graph approximation failed on {name}")
            row["errors"][name] = float(rel)
        audit.append(row)

    compressed = {}
    for name, (q, exact) in cases.items():
        p = np.eye(len(q)) + q/spec["gamma"]
        # For these small fixed graphs compute the row total-variation coefficient.
        # Round up to a conservative bound instead of relying on its last bit.
        pp = np.linalg.matrix_power(p, 4)
        tau = .5*np.abs(pp[:, None, :]-pp[None, :, :]).sum(axis=2).max()
        upper = float(np.ceil(100*tau) / 100)
        short = shorten_for_mixing(spec, 4, upper, .001)
        fixed = make_graph(q, short)
        with torch.no_grad():
            approx = fixed(torch.eye(4, dtype=torch.float64)).numpy()
        rel = np.linalg.norm(approx-exact, np.inf)/f(0)
        if rel > short["analytic_relative_operator_bound"] + 1e-7:
            raise ValueError("fixed-graph mixing certificate failed")
        compressed[name] = dict(degree=short["degree"], block=4, required_tau_upper=upper,
                                relative_error=float(rel), analytic_bound=short["analytic_relative_operator_bound"])

    # Input-conditioned edge laws are shared over each conditional horizon.
    q, exact = cases["defective"]
    model = make_graph(q, spec)
    x = torch.randn(3, 4, 2, dtype=torch.float64, requires_grad=True)
    offset = torch.randn(3, 16, dtype=torch.float64, requires_grad=True)
    offset_dir = torch.randn_like(offset)
    input_dir = torch.randn_like(x)
    readout = torch.randn_like(x)
    loss = (model(x, offset) * readout).sum()
    dx, de, trained = torch.autograd.grad(loss, (x, offset, model.edge_logits))
    manual = (dx * input_dir).sum() + (de * offset_dir).sum()
    h = 1e-5
    with torch.no_grad():
        plus = (model(x + h*input_dir, offset + h*offset_dir) * readout).sum()
        minus = (model(x - h*input_dir, offset - h*offset_dir) * readout).sum()
        centered = (plus-minus)/(2*h)
        batched = model(x, offset)
        stacked = torch.stack([model(x[j], offset[j]) for j in range(3)])
        fixed = model(torch.ones(4, dtype=torch.float64), offset)
        constant_err = (fixed - spec["static_gain"]).abs().max().item()
        error = abs(manual.item() - centered.item())
        sharing = torch.max(torch.abs(trained - de.sum(dim=0))).item()
        batcherr = torch.max(torch.abs(batched - stacked)).item()
    if max(error, sharing, batcherr, constant_err) > 2e-7:
        raise ValueError("conditional batched BP or constant-mode check failed")

    # No dense adjacency or response is created for this test.
    n, gamma, jump = 4096, .4, .65
    sparse_spec = reference_kernel(gamma, .001)
    states = np.arange(n)
    src = np.repeat(states, 2)
    dest = np.stack((states, (states + 1) % n), axis=1).ravel()
    initial = np.tile((1-jump, jump), n)
    ring = BoundaryGraph(n, src, dest, initial, sparse_spec["coefficients"], sparse_spec["static_gain"])
    freqs = np.array([7, 907])
    angles = 2*np.pi*freqs/n
    waves = np.exp(1j*states[:, None]*angles)
    reference = np.real(waves * np.array([f(gamma*jump*(1-np.exp(1j*k))) for k in angles]))
    with torch.no_grad():
        output = ring(torch.from_numpy(waves.real.copy())).numpy()
    ring_err = np.max(abs(output-reference))/f(0)
    if ring_err > .00101:
        raise ValueError("large sparse graph disagrees with exact Fourier modes")

    print(json.dumps(dict(kernel_example=spec, reference_graphs=audit, fixed_graph_compression=compressed,
          conditional_bp=dict(autodiff=manual.item(), finite_difference=centered.item(), max_difference=error,
                              trainable_logit_shared_gradient_error=sharing, batch_error=batcherr,
                              constant_mode_error=constant_err),
          sparse_ring=dict(states=n, directed_edges=len(src), feature_frequencies=freqs.tolist(),
                           degree=sparse_spec["degree"], relative_error=float(ring_err),
                           analytic_relative_operator_bound=sparse_spec["analytic_relative_operator_bound"]),
          software=dict(torch=torch.__version__, numpy=np.__version__, device="CPU, float64")), indent=2))


if __name__ == "__main__":
    main()
