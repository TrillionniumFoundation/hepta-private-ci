"""Frozen label-free checks for the newly defined price-conjugate QIF model."""

import hashlib
import json
from pathlib import Path
import platform
from time import perf_counter

import numpy as np
import scipy
from scipy.integrate import solve_ivp
from scipy.optimize import brentq
from threadpoolctl import threadpool_limits

import flow

HERE = Path(__file__).resolve().parent


def canonical_field(phase, drive):
    return 2*np.sin(phase/2)**2 + 2*drive*np.cos(phase/2)**2


def flow_checks():
    phases, drives = np.meshgrid(np.linspace(-np.pi, np.pi, 129),
                                np.r_[np.linspace(-0.2, 1.2, 33), 0, -1e-10, 1e-10, -1e-6, 1e-6])
    phases, drives = phases.ravel(), drives.ravel()
    state = flow.phase_state(phases)
    answer = flow.advance(state, drives)
    reference = solve_ivp(lambda t, phase: canonical_field(phase, drives), (0, 0.2), phases,
                          method="DOP853", rtol=2e-13, atol=2e-14, max_step=0.0125)
    assert reference.success
    endpoint = reference.y[:, -1]
    reference_embedding = np.stack((np.cos(endpoint), np.sin(endpoint)), axis=-1)
    error = float(np.max(np.abs(flow.embedding(answer)-reference_embedding)))
    half = flow.advance(flow.advance(state, drives, 0.1), drives, 0.1)
    composition_error = float(np.max(np.abs(flow.embedding(half)-flow.embedding(answer))))
    grad_phase, grad_drive = np.meshgrid(np.r_[np.linspace(-np.pi, np.pi, 17), np.pi-1e-7, np.pi+1e-7],
                                        np.r_[np.linspace(-.2, 1.2, 9), -1e-10, 0, 1e-10])
    grad_state = flow.phase_state(grad_phase.ravel())
    drive = grad_drive.ravel()
    value, derivative = flow.advance(grad_state, drive, gradient=True)
    _, analytic = flow.embedding(value, derivative)
    fd = (flow.embedding(flow.advance(grad_state, drive+1e-6)) -
          flow.embedding(flow.advance(grad_state, drive-1e-6)))/(2e-6)
    gradient_error = float(np.max(np.abs(fd-analytic)))
    return dict(cases=len(phases), max_reference_error=error, max_semigroup_error=composition_error,
                gradient_cases=len(drive), max_analytic_gradient_fd_error=gradient_error)


def inverse_checks(inverse):
    q = np.linspace(0, 1, 65537)
    x, slope = inverse(q, True)
    residual = flow.price_coordinate(x)/flow.H_R-q
    reference_q = np.r_[0., (np.arange(255)+0.37)/255, 1.]
    root = np.array([0 if target == 0 else flow.R if target == 1 else
                     brentq(lambda xx: flow.price_coordinate(xx)/flow.H_R-target, 0, flow.R,
                             xtol=1e-14, rtol=1e-14) for target in reference_q])
    estimate, derivative = inverse(reference_q, True)
    exact_derivative = flow.H_R/flow.price_coordinate(root, True)[1]
    physical = np.linspace(0, flow.R, 8193)
    value, prime = flow.price_coordinate(physical, True)
    u, g, gp = physical/flow.R, value/flow.H_R, flow.R*prime/flow.H_R
    ratio = np.empty_like(u)
    ratio[1:-1] = np.sqrt(g[1:-1]*(1-g[1:-1])/(u[1:-1]*(1-u[1:-1])))
    ratio[0], ratio[-1] = np.sqrt(gp[0]), np.sqrt(gp[-1])
    circle_derivative = gp/ratio
    lost = flow.scalar.BASE_LOSS-flow.scalar.L_R
    return dict(knots=len(inverse.grid), construction_seconds=inverse.preparation_seconds,
                H_R=flow.H_R, minimum_sampled_H_derivative=float(prime.min()),
                maximum_coordinate_residual=float(abs(residual).max()),
                independent_roots=len(root), max_inverse_x_error=float(abs(estimate-root).max()),
                max_inverse_derivative_error=float(abs(derivative-exact_derivative).max()),
                minimum_inverse_table_derivative=float(slope.min()),
                minimum_sampled_circle_derivative=float(circle_derivative.min()),
                maximum_sampled_circle_derivative=float(circle_derivative.max()),
                dual_price_spike_and_rest_derivative=[float(circle_derivative[0]), float(circle_derivative[-1])],
                equity_only_spike_derivative=0.0,
                loss_only_spike_and_rest_derivative=[
                    float(np.sqrt(flow.R*(-flow.scalar.DL_ZERO)/lost)),
                    float(np.sqrt(flow.R*(-flow.scalar.DL_R)/lost))],
                numerical_limit="Sampled FP64 checks, not outward-rounded bounds.")


def price_embedding_checks(inverse):
    phase = np.linspace(-np.pi, np.pi, 513)
    state = flow.phase_state(phase)
    phase_derivative = np.stack((state[:, 1]/2, -state[:, 0]/2), axis=-1)
    _, slope = flow.price_embedding(state, inverse, phase_derivative)
    minimum = float(np.linalg.norm(slope, axis=1).min())
    grad_phase, grad_drive = np.meshgrid(np.r_[np.linspace(-np.pi, np.pi, 17), np.pi-1e-7, np.pi+1e-7],
                                        np.r_[np.linspace(-.2, 1.2, 9), -1e-10, 0, 1e-10])
    initial = flow.phase_state(grad_phase.ravel())
    drive = grad_drive.ravel()
    value, tangent = flow.advance(initial, drive, gradient=True)
    _, analytic = flow.price_embedding(value, inverse, tangent)
    fd = (flow.price_embedding(flow.advance(initial, drive+1e-6), inverse)-
          flow.price_embedding(flow.advance(initial, drive-1e-6), inverse))/(2e-6)
    return dict(phase_points=len(phase), minimum_sampled_phase_derivative_norm=minimum,
                gradient_points=len(drive), maximum_drive_gradient_fd_error=float(abs(analytic-fd).max()),
                initial_readout=flow.price_embedding(flow.phase_state(0.), inverse).tolist())


def spike_checks():
    records = []
    for drive in (0.01, 0.1, 1.2):
        period = np.pi/np.sqrt(drive)
        initial = flow.phase_state(0.3)
        final = flow.advance(initial, drive, period)
        records.append(dict(drive=drive, period=float(period),
                            full_rotation_embedding_error=float(np.max(abs(flow.embedding(final)-flow.embedding(initial)))),
                            diagnostic_count=flow.spike_count(initial, drive, period)))
    nonrotating = []
    for drive in (-0.2, 0.0):
        for voltage in (-2., -0.1, 0.2, 2.):
            phase = 2*np.arctan(voltage)
            def event(t, state):
                return np.cos(state[0]/2)
            solved = solve_ivp(lambda t, p: canonical_field(p, drive), (0, 10), [phase],
                               events=event, method="DOP853", rtol=2e-12, atol=2e-13, max_step=0.05)
            assert solved.success
            exact = flow.spike_count(flow.phase_state(phase), drive, 10)
            nonrotating.append(dict(drive=drive, initial_voltage=voltage, diagnostic_count=exact,
                                    ode_count=len(solved.t_events[0])))
    # Set the initial state analytically so D=.3 reaches the spike at t=.2.
    drive = 0.3
    c, s, _, _ = flow.entire_coefficients(drive, 0.2)
    initial = np.array([float(c), float(s)])
    initial /= np.linalg.norm(initial)
    value, derivative = flow.advance(initial, drive, gradient=True)
    embed, slope = flow.embedding(value, derivative)
    perturbation = 1e-6
    left = flow.advance(initial, drive-perturbation)
    right = flow.advance(initial, drive+perturbation)
    fd = (flow.embedding(right)-flow.embedding(left))/(2*perturbation)
    crossing = dict(drive=drive, duration=.2, initial_state=initial.tolist(),
                    continuous_embedding=embed.tolist(), analytic_gradient=slope.tolist(),
                    finite_difference=fd.tolist(), max_gradient_error=float(abs(fd-slope).max()),
                    risk_readout_gradient=float(-slope[0]/2),
                    complete_embedding_gradient_norm=float(np.linalg.norm(slope)),
                    left_count=flow.spike_count(initial, drive-perturbation, .2),
                    right_count=flow.spike_count(initial, drive+perturbation, .2))
    return dict(rotations=records, nonrotating=nonrotating, count_changing_endpoint=crossing)


def timing(inverse):
    phase = np.linspace(-np.pi, np.pi, 4096)
    drive = np.linspace(-.2, 1.2, 4096)
    state = flow.phase_state(phase)
    functions = {
        "exact_projective_flow": lambda: flow.embedding(flow.advance(state, drive)),
        "rk4_four_steps_same_qif": lambda: flow.embedding(flow.phase_state(flow.canonical_rk4(phase, drive))),
        "exact_flow_plus_price_margin": lambda: inverse(flow.advance(state, drive)[..., 1]**2),
        "rk4_plus_price_margin": lambda: inverse(np.cos(flow.canonical_rk4(phase, drive)/2)**2),
        "inverse_table_only": lambda: inverse(np.linspace(0, 1, 4096)),
        "exact_flow_plus_complete_price_readout": lambda: flow.price_embedding(flow.advance(state, drive), inverse),
        "rk4_plus_complete_price_readout": lambda: flow.price_embedding(flow.phase_state(flow.canonical_rk4(phase, drive)), inverse),
    }
    for function in functions.values():
        function()
    times = {name: [] for name in functions}
    for repeat in range(9):
        names = list(functions)
        if repeat % 2:
            names.reverse()
        for name in names:
            begin = perf_counter()
            functions[name]()
            times[name].append((perf_counter()-begin)*1000)
    medians = {name: float(np.median(values)) for name, values in times.items()}
    return dict(queries=4096, repeats=9, milliseconds=times, median_milliseconds=medians,
                same_qif_flow_ratio=medians["rk4_four_steps_same_qif"]/medians["exact_projective_flow"],
                same_conjugate_margin_ratio=medians["rk4_plus_price_margin"]/medians["exact_flow_plus_price_margin"],
                same_complete_price_readout_ratio=medians["rk4_plus_complete_price_readout"]/medians["exact_flow_plus_complete_price_readout"],
                scope="CPU FP64 local kernels only; no GPU training-speed or classification inference.")


def main():
    begin = perf_counter()
    with threadpool_limits(limits=1):
        inverse = flow.InversePrice(1025)
        core = flow_checks()
        price = inverse_checks(inverse)
        price_output = price_embedding_checks(inverse)
        spike = spike_checks()
        speed = timing(inverse)
    gates = dict(exact_flow=core["max_reference_error"] < 1e-10,
                 analytic_gradient=core["max_analytic_gradient_fd_error"] < 2e-8,
                 inverse_price=price["max_inverse_x_error"] < 1e-8,
                 positive_inverse=price["minimum_inverse_table_derivative"] > 0,
                 complete_price_embedding=price_output["minimum_sampled_phase_derivative_norm"] > 0 and
                                          price_output["maximum_drive_gradient_fd_error"] < 2e-8,
                 counts=all(row["diagnostic_count"] == 1 for row in spike["rotations"]) and
                        all(row["diagnostic_count"] == row["ode_count"] for row in spike["nonrotating"]),
                 count_change=spike["count_changing_endpoint"]["left_count"] !=
                              spike["count_changing_endpoint"]["right_count"])
    files = (Path(__file__), HERE/"flow.py", HERE/"PROTOCOL.zh.md", HERE/"NUMERICAL_FOLLOWUP.zh.md", flow.scalar.NATIVE/"native_graph.py",
             flow.scalar.NATIVE/"native_contract.py")
    result = dict(model="New native-price coordinate conjugate of QIF; not the old additive-price ODE.",
                  classification_labels_used=False, flow=core, inverse_price=price, price_embedding=price_output,
                  spike=spike, timing=speed,
                  gates=gates, passed=all(gates.values()), elapsed_seconds=perf_counter()-begin,
                  environment=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__),
                  source_sha256={path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in files})
    (HERE/"results.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps(result, indent=2, allow_nan=False))
    if not result["passed"]:
        raise SystemExit("A frozen check failed; keep the result.")


if __name__ == "__main__":
    main()
