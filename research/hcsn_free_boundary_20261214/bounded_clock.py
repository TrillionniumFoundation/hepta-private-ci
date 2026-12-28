"""Explicit bounded neural clock; fixed-table FP64/complex probe reference.

This changes the physical dynamics. It is not a clamp and it is not the raw
coupled network in different coordinates. Complex values are derivative probes.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
from numpy.polynomial.chebyshev import chebder, chebval

from liquidity_field import channels_numpy, condition_numpy, prepare_numpy


HERE = Path(__file__).resolve().parent
PROTOCOL = HERE / "bounded_clock_protocol_v1.json"


class StageDomainError(ValueError):
    def __init__(self, cause, state, stage):
        super().__init__(str(cause))
        self.state = np.array(state, copy=True)
        self.stage = stage


class BoundedClock:
    def __init__(self):
        self.protocol = json.loads(PROTOCOL.read_text())
        if hashlib.sha256((HERE / "liquidity_field.py").read_bytes()).hexdigest() != self.protocol["field_sha256"]:
            raise ValueError("field source identity")
        self.static = prepare_numpy(HERE / "liquidity_field_table_v1.json",
                                    self.protocol["table_sha256"])
        self.low, self.high = self.protocol["domain"]
        self.derivative_coefficients = chebder(self.static["matrix"][:, 0]) / self.static["half"]
        self.coordinate_rate = (self.high-self.low)/(-self.low*self.high)

    def validate(self, state, theta):
        state, theta = np.asarray(state), np.asarray(theta)
        for name, array in (("state", state), ("theta", theta)):
            if array.dtype not in (np.dtype("float64"), np.dtype("complex128")) or not np.all(np.isfinite(array)):
                raise ValueError(name + " must be finite binary64 or complex128")
        if state.shape[-1] not in (3, 6) or theta.shape[-1] != 3:
            raise ValueError("one or two cells and three parameters required")
        guard = self.protocol["parameter_guard"]
        w, eta, amp = np.moveaxis(theta.real, -1, 0)
        if (np.any(abs(w) > guard["weight_abs_max"])
            or np.any(eta < guard["rate_range"][0])
            or np.any(eta > guard["rate_range"][1])
            or np.any(abs(amp) > guard["amplitude_abs_max"])):
            raise ValueError("parameter guard")
        return state, theta

    def margin(self, coordinate):
        s = .5*(1+np.tanh(coordinate/2))
        return (1-s)*self.low+s*self.high

    def boundary(self, z, theta):
        liquidity = self.static["mid"]+theta[..., 2, None]*np.tanh(z)
        conditioned = condition_numpy(self.static, liquidity)
        normalized = (liquidity-self.static["mid"])/self.static["half"]
        derivative = chebval(normalized, self.derivative_coefficients)
        bz = derivative*theta[..., 2, None]*(1-np.tanh(z)**2)
        return conditioned, bz

    def components(self, state, theta, clock):
        state, theta = self.validate(state, theta)
        h, z = state[..., 1::3], state[..., 2::3]
        conditioned, bz = self.boundary(z, theta)
        b = conditioned["b"]
        x = self.margin(state[..., 0::3]) if clock else state[..., 0::3]-b
        values = channels_numpy(conditioned, x)
        return b, x, h, z, bz, values[..., 1], values[..., 2]

    def rhs(self, state, theta, clock=True):
        b, x, h, z, bz, call, risk = self.components(state, theta, clock)
        u = np.zeros_like(b)
        if b.shape[-1] == 2:
            u[..., 1] = theta[..., 0]*b[..., 0]/.001
        fa = -(1+.25*call/(1+call))*(x-.05)-1.62*risk+h+u
        gh = .03*(1.62*risk-h)
        fz = theta[..., 1, None]*(2*x-z)
        if clock:
            q = (x-self.low)*(self.high-x)/(-self.low*self.high)
            values = (self.coordinate_rate*(fa-bz*fz), q*gh, q*fz)
        else:
            values = (fa, gh, fz)
        return np.stack(values, -1).reshape(state.shape)

    def absolute(self, state, theta, clock=True):
        self.validate(state, theta)
        if not clock:
            return np.array(state, copy=True)
        b = self.boundary(state[..., 2::3], theta)[0]["b"]
        return np.stack((self.margin(state[..., 0::3])+b,
                         state[..., 1::3], state[..., 2::3]), -1).reshape(state.shape)

    def initial(self, theta, clock=True, relative=None):
        relative = self.protocol["relative_initial"] if relative is None else relative
        state = np.array(relative, dtype=np.result_type(theta, np.float64))
        x = state[0::3].copy()
        if np.any(x.real <= self.low) or np.any(x.real >= self.high):
            raise ValueError("initial margin must be strictly interior")
        if clock:
            state[0::3] = np.log((x-self.low)/(self.high-x))
        else:
            state[0::3] += self.boundary(state[2::3], theta)[0]["b"]
        return state

    def local_derivatives(self, state, theta):
        n = state.size
        sy = np.broadcast_to(state, (n+3, n)).astype(complex).copy()
        st = np.broadcast_to(theta, (n+3, 3)).astype(complex).copy()
        eps = self.protocol["gradient_complex_step"]
        sy[np.arange(n), np.arange(n)] += 1j*eps
        st[n+np.arange(3), np.arange(3)] += 1j*eps
        value = self.rhs(sy, st)
        jac = (value.imag/eps).T
        return value[0].real, jac[:, :n], jac[:, n:]

    def step(self, state, theta, dt, derivatives=False, clock=True):
        stages = []
        if not derivatives:
            def evaluate(value):
                stages.append(value.copy())
                try:
                    return self.rhs(value, theta, clock)
                except ValueError as exc:
                    raise StageDomainError(exc, value, len(stages)) from exc
            k1 = evaluate(state)
            k2 = evaluate(state+dt*k1/2)
            k3 = evaluate(state+dt*k2/2)
            k4 = evaluate(state+dt*k3)
            return state+dt*(k1+2*k2+2*k3+k4)/6, None, None, stages
        if not clock:
            raise ValueError("raw derivative path not part of this protocol")
        eye = np.eye(state.size)
        stages.append(state.copy())
        k1, j1, p1 = self.local_derivatives(stages[-1], theta)
        stages.append(state+dt*k1/2)
        k2, j2, p2 = self.local_derivatives(stages[-1], theta)
        j2, p2 = j2@(eye+dt*j1/2), p2+j2@(dt*p1/2)
        stages.append(state+dt*k2/2)
        k3, j3, p3 = self.local_derivatives(stages[-1], theta)
        j3, p3 = j3@(eye+dt*j2/2), p3+j3@(dt*p2/2)
        stages.append(state+dt*k3)
        k4, j4, p4 = self.local_derivatives(stages[-1], theta)
        j4, p4 = j4@(eye+dt*j3), p4+j4@(dt*p3)
        return (state+dt*(k1+2*k2+2*k3+k4)/6,
                eye+dt*(j1+2*j2+2*j3+j4)/6,
                dt*(p1+2*p2+2*p3+p4)/6, stages)

    def loss(self, state, theta):
        absolute = self.absolute(state, theta)
        error = absolute-np.array(self.protocol["terminal_target"])
        return .5*np.sum(np.array(self.protocol["terminal_weights"])*error**2, axis=-1)

    def terminal_derivatives(self, state, theta):
        n, eps = state.size, self.protocol["gradient_complex_step"]
        sy = np.broadcast_to(state, (n+3, n)).astype(complex).copy()
        st = np.broadcast_to(theta, (n+3, 3)).astype(complex).copy()
        sy[np.arange(n), np.arange(n)] += 1j*eps
        st[n+np.arange(3), np.arange(3)] += 1j*eps
        gradient = self.loss(sy, st).imag/eps
        return gradient[:n], gradient[n:]
