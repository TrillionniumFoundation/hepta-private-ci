"""Frozen two-cell boundary-message graph; manual discrete BP, no Torch."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import traceback

import numpy as np
import scipy
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

HERE = Path(__file__).resolve().parent
PROTOCOL = HERE / "boundary_graph_protocol_v1.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class BoundaryGraph:
    def __init__(self, protocol):
        self.p = protocol
        source = HERE / protocol["coefficient_source"]
        assert digest(source) == protocol["coefficient_source_sha256"]
        record = json.loads(source.read_text())
        self.ac = np.array(record["channels"]["call_positive"]["float_coefficients"])
        self.rc = np.array(record["channels"]["risk_positive"]["float_coefficients"])
        self.scale, self.rho = .08, 1-self.rc[0]
        self.base = np.array(record["physical_parameters"])
        self.theta = np.array(protocol["theta"])
        self.initial_x = np.array(protocol["initial_x_state"])
        self.initial_a = self.initial_x.copy()
        self.initial_a[::2] += self.theta[1:]*np.tanh(self.initial_x[::2])
        self.target = np.array(protocol["terminal_target"])
        self.weights = np.array(protocol["terminal_weights"])
        assert protocol["beta"] == [0., 0.]

    def basis(self, x):
        if x <= 0:
            exp = self.rho*np.exp(x)
            return 0., 1-exp, 0., -exp
        t = x/self.scale
        value = np.polynomial.polynomial.polyval
        acd, rcd = np.arange(1, len(self.ac))*self.ac[1:], np.arange(1, len(self.rc))*self.rc[1:]
        return value(t, self.ac), value(t, self.rc), value(t, acd)/self.scale, value(t, rcd)/self.scale

    def components(self, state, theta):
        assert state.shape == (4,) and theta.shape == (3,)
        assert np.isfinite(state).all() and np.isfinite(theta).all()
        assert abs(theta[0]) <= self.p["parameter_guard"]["abs_w_max"]
        assert np.all((theta[1:] >= 0) & (theta[1:] <= .002))
        x, memory = state[::2], state[1::2]
        assert np.max(np.abs(x)) <= self.p["margin_abs_guard"]
        t, q = np.tanh(x), 1-np.tanh(x)**2
        scale = np.exp(theta[1:]*t)
        assert np.all((self.base[3]*scale >= 6.36) & (self.base[3]*scale <= 6.42))
        assert np.all((self.base[4]*scale >= 61.5) & (self.base[4]*scale <= 61.86))
        call, risk, call_dx, risk_dx = np.array([self.basis(v) for v in x]).T
        restoring = 1+.25*call/(1+call)
        restoring_dx = .25*call_dx/(1+call)**2
        forcing = np.array([0., theta[0]*theta[1]*t[0]/self.p["kappa_reference"]])
        f = -restoring*(x-.05)-1.62*risk+memory+forcing
        g = .03*(1.62*risk-memory)
        own_dx = -restoring-restoring_dx*(x-.05)-1.62*risk_dx
        return t, q, 1+theta[1:]*q, f, g, own_dx, risk_dx

    def rhs(self, state, theta):
        t, q, denominator, f, g, own_dx, risk_dx = self.components(state, theta)
        value = np.empty(4)
        value[::2], value[1::2] = f/denominator, g
        jac, partial = np.zeros((4, 4)), np.zeros((4, 3))
        for i in range(2):
            row, d = 2*i, denominator[i]
            denominator_dx = -2*theta[i+1]*t[i]*q[i]
            jac[row, row] = own_dx[i]/d-f[i]*denominator_dx/d**2
            jac[row, row+1] = 1/d
            jac[row+1, row], jac[row+1, row+1] = .03*1.62*risk_dx[i], -.03
            partial[row, i+1] = -f[i]*q[i]/d**2
        ref = self.p["kappa_reference"]
        jac[2, 0] = theta[0]*theta[1]*q[0]/(ref*denominator[1])
        partial[2, 0] = theta[1]*t[0]/(ref*denominator[1])
        partial[2, 1] = theta[0]*t[0]/(ref*denominator[1])
        return value, jac, partial

    @staticmethod
    def inverse(a, kappa):
        if kappa == 0:
            return a
        return brentq(lambda x: x+kappa*np.tanh(x)-a, a-kappa, a+kappa,
                      xtol=5e-15, rtol=4*np.finfo(float).eps)

    def initial(self, theta, policy):
        value, partial = self.initial_x.copy(), np.zeros((4, 3))
        if policy == "fixed_a":
            for i in range(2):
                x = self.inverse(self.initial_a[2*i], theta[i+1])
                value[2*i] = x
                t = np.tanh(x)
                partial[2*i, i+1] = -t/(1+theta[i+1]*(1-t*t))
        elif policy != "fixed_x":
            raise ValueError("unknown initial-coordinate policy")
        return value, partial

    def step(self, state, theta, dt):
        identity = np.eye(4)
        k1, j1, p1 = self.rhs(state, theta)
        k2, j2, p2 = self.rhs(state+dt*k1/2, theta)
        j2, p2 = j2@(identity+dt*j1/2), j2@(dt*p1/2)+p2
        k3, j3, p3 = self.rhs(state+dt*k2/2, theta)
        j3, p3 = j3@(identity+dt*j2/2), j3@(dt*p2/2)+p3
        k4, j4, p4 = self.rhs(state+dt*k3, theta)
        j4, p4 = j4@(identity+dt*j3), j4@(dt*p3)+p4
        return (state+dt*(k1+2*k2+2*k3+k4)/6,
                identity+dt*(j1+2*j2+2*j3+j4)/6,
                dt*(p1+2*p2+2*p3+p4)/6)

    def run(self, theta, policy):
        state, initial_partial = self.initial(theta, policy)
        sensitivity, states, maps = initial_partial.copy(), [state.copy()], []
        dt = self.p["duration"]/self.p["rk4_steps"]
        for _ in range(self.p["rk4_steps"]):
            state, jac, partial = self.step(state, theta, dt)
            sensitivity = jac@sensitivity+partial
            states.append(state.copy())
            maps.append((jac, partial))
        error = state-self.target
        loss = .5*np.dot(self.weights*error, error)
        adjoint = self.weights*error
        forward_gradient = sensitivity.T@adjoint
        gradient = np.zeros(3)
        for jac, partial in reversed(maps):
            gradient += partial.T@adjoint
            adjoint = jac.T@adjoint
        gradient += initial_partial.T@adjoint
        return loss, gradient, forward_gradient, np.stack(states)


def one_step_check(graph, protocol):
    state, theta = graph.initial_x, graph.theta
    dt = protocol["duration"]/protocol["rk4_steps"]
    _, jac, partial = graph.step(state, theta, dt)
    jac_fd, partial_fd = np.empty_like(jac), np.empty_like(partial)
    step = protocol["one_step_state_fd_step"]
    for i in range(4):
        direction = np.eye(4)[i]*step
        jac_fd[:, i] = (graph.step(state+direction, theta, dt)[0]-graph.step(state-direction, theta, dt)[0])/(2*step)
    for i, step in enumerate(protocol["parameter_fd_steps"]):
        direction = np.eye(3)[i]*step
        partial_fd[:, i] = (graph.step(state, theta+direction, dt)[0]-graph.step(state, theta-direction, dt)[0])/(2*step)
    budget = protocol["budgets"]
    checks = [np.all(np.abs(a-b) <= budget["one_step_jacobian_atol"]+budget["one_step_jacobian_rtol"]*np.maximum(np.abs(a), np.abs(b)))
              for a, b in ((jac, jac_fd), (partial, partial_fd))]
    return {"status": "pass" if all(checks) else "fail",
            "state_jacobian_abs": float(np.max(np.abs(jac-jac_fd))),
            "parameter_jacobian_abs": float(np.max(np.abs(partial-partial_fd))),
            "state_jacobian": jac.tolist(), "state_jacobian_fd": jac_fd.tolist(),
            "parameter_jacobian": partial.tolist(), "parameter_jacobian_fd": partial_fd.tolist()}


def coordinate_check(graph, protocol, relative_states):
    def physical_rhs(t, state):
        relative = state.copy()
        for i in range(2):
            relative[2*i] = graph.inverse(state[2*i], graph.theta[i+1])
        _, _, _, f, g, _, _ = graph.components(relative, graph.theta)
        output = np.empty(4)
        output[::2], output[1::2] = f, g
        return output
    settings = protocol["physical_reference"]
    solution = solve_ivp(physical_rhs, (0., protocol["duration"]), graph.initial_a,
                         method=settings["method"], rtol=settings["rtol"], atol=settings["atol"], dense_output=True)
    assert solution.success
    times = np.linspace(0., protocol["duration"], protocol["rk4_steps"]+1)
    reference = solution.sol(times).T
    for row in reference:
        for i in range(2):
            row[2*i] = graph.inverse(row[2*i], graph.theta[i+1])
    error = float(np.max(np.abs(relative_states-reference)))
    return {"status": "pass" if error < protocol["budgets"]["coordinate_absolute_error"] else "fail",
            "maximum_state_difference": error, "reference_rhs_calls": solution.nfev,
            "reference_is_certified_exact_flow": False,
            "reference_relative_states": reference.tolist()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    protocol = json.loads(PROTOCOL.read_text())
    result = {
        "status": "fail", "created_utc": datetime.now(timezone.utc).isoformat(),
        "runtime": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__, "device": "cpu", "dtype": "float64"},
        "sources": {name: digest(HERE/name) for name in
                    ("boundary_graph_reference.py", "boundary_graph_protocol_v1.json", "THEORY_BOUNDARY_GRAPH_ZH.md", protocol["coefficient_source"])},
        "scope": protocol["scope"], "protocol": protocol, "policies": [],
    }
    try:
        graph = BoundaryGraph(protocol)
        result["contact_roundoff"] = {"value_jump": float((1-graph.rho)-graph.rc[0]),
                                      "derivative_jump": float(graph.rc[1]/graph.scale+graph.rho),
                                      "scope": "Stored FP64 coefficients; do not infer exact C1 from rounded constants."}
        result["one_step"] = one_step_check(graph, protocol)
        for policy in protocol["initial_policies"]:
            loss, gradient, forward, states = graph.run(graph.theta, policy)
            finite, perturbed_losses = np.zeros(3), []
            for i, step in enumerate(protocol["parameter_fd_steps"]):
                direction = np.eye(3)[i]*step
                plus = graph.run(graph.theta+direction, policy)[0]
                minus = graph.run(graph.theta-direction, policy)[0]
                finite[i] = (plus-minus)/(2*step)
                perturbed_losses.append({"coordinate": i, "step": step, "plus": plus, "minus": minus})
            budget = protocol["budgets"]
            allowed = budget["gradient_atol"]+budget["gradient_rtol"]*np.maximum(np.abs(gradient), np.abs(finite))
            passed = np.all(np.abs(gradient-finite) <= allowed)
            passed &= np.max(np.abs(gradient-forward)) <= budget["forward_adjoint_abs"]
            messages = np.tanh(states[:, ::2])*graph.theta[1:]
            result["policies"].append({
                "policy": policy, "status": "pass" if passed else "fail", "loss": float(loss),
                "adjoint_gradient": gradient.tolist(), "forward_gradient": forward.tolist(),
                "central_fd_gradient": finite.tolist(), "gradient_abs_error": np.abs(gradient-finite).tolist(),
                "allowed_component_errors": allowed.tolist(), "perturbed_losses": perturbed_losses,
                "forward_adjoint_max_abs": float(np.max(np.abs(gradient-forward))),
                "states": states.tolist(), "initial_parameter_jacobian": graph.initial(graph.theta, policy)[1].tolist(),
                "observed_margin_range": [float(states[:, ::2].min()), float(states[:, ::2].max())],
                "message_ranges": [[float(messages[:, i].min()), float(messages[:, i].max())] for i in range(2)],
                "node_sign_changes": [int(np.count_nonzero(states[:-1, 2*i]*states[1:, 2*i] < 0)) for i in range(2)],
                "all_rhs_stage_inputs_checked_against_declared_guards": True,
            })
        first, second = result["policies"]
        difference = np.linalg.norm(np.array(first["adjoint_gradient"])-np.array(second["adjoint_gradient"]))
        result["initial_policy_gradient_difference_norm"] = float(difference)
        result["coordinate_comparison"] = coordinate_check(graph, protocol, np.array(first["states"]))
        passed = all(v["status"] == "pass" for v in result["policies"])
        passed &= result["one_step"]["status"] == result["coordinate_comparison"]["status"] == "pass"
        passed &= difference > protocol["budgets"]["initial_policy_gradient_difference_minimum"]
        result["status"] = "pass" if passed else "fail"
    except Exception as error:
        result["error"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+"\n")
    summary = {"status": result["status"], "sources": result["sources"],
               "policy_metrics": [{k: v for k, v in row.items() if k in
                                   ("policy", "loss", "adjoint_gradient", "central_fd_gradient", "gradient_abs_error", "forward_adjoint_max_abs", "observed_margin_range", "node_sign_changes")}
                                  for row in result["policies"]],
               "coordinate_error": result.get("coordinate_comparison", {}).get("maximum_state_difference"),
               "error": result.get("error")}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if result["status"] != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
