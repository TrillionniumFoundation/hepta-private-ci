"""Independent forward replay of the frozen acoustic encoder definitions.

No Torch import, optimizer, training, or teacher construction. The true speech
study uses sixteen HCSN cells and only emitted boundary messages in its
downstream readout. It is distinct from the earlier eight-cell/all-state
synthetic qualification. The HCSN flow uses the previously frozen NumPy
SmoothNoisyFlow, with graph=2W and gain=.5. The linearized sibling changes only
K/R as specified by the new protocol.
This module must be executed only after official prediction artifacts arrive.
"""

import hashlib
import math
from pathlib import Path
import sys

import numpy as np
from numpy.polynomial.chebyshev import chebder, chebval
from numpy.polynomial.polynomial import polyder, polyval


ROOT = Path(__file__).resolve().parents[1]
REFERENCE_SHA256 = {
    "smooth_receiver.py": "86d9ec6035fac70c15b773a1a5b4718af96306f6bc63d1c040bbce05e08f4152",
    "causal_network.py": "61dce2d874fe94d7c9515a0a5496d04367bf8a0ee64cc1e4217bc4cf2b543826",
    "confinement.py": "611ec6ee3006b4909648e70a3181f2c776b596504a5f223b844f82e76d47df3a",
    "reference/liquidity_field.py": "807a07ecba6341ea4f05884ead447e5e44b7fa2ce6f5d3aa3c1ec502f3c7e903",
    "reference/liquidity_field_table_v1.json": "917aa1e199f80caffe3a8039bcae8d7791b56b7eaead58e237951b1e9923fcd8",
}
THETA = np.array([.5, .7, .0004, 2.], dtype=np.float64)


def verify_references():
    observed = {}
    for name, expected in REFERENCE_SHA256.items():
        observed[name] = hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
        if observed[name] != expected:
            raise ValueError("frozen independent reference changed: "+name)
    return observed


def softmax(values):
    centered = values-np.max(values, axis=-1, keepdims=True)
    exponential = np.exp(centered)
    return exponential/exponential.sum(axis=-1, keepdims=True)


def anchor_channels(flow):
    """Old field values plus independent polynomial first derivatives."""
    x, z, amplitude = .05, .1, .0004
    prepared, _ = flow.base.boundary(np.array([z]), THETA[:3])
    from confinement import field
    _, call, risk = field.channels_numpy(prepared, np.array([x]))[0]
    static = flow.base.static
    tangent = np.tanh(z)
    argument = (static["mid"]+amplitude*tangent-static["mid"])/static["half"]
    derivative = chebval(argument, chebder(static["matrix"], axis=0)/static["half"])
    q, rho = prepared["Q"][0], prepared["rho"][0]
    u = x/static["scale"]
    rx = -rho+2*x*polyval(u, q)+x*x*polyval(u, polyder(q))/static["scale"]
    rz = (-derivative[1]*(1+x)+x*x*polyval(u, derivative[33:64]))*amplitude*(1-tangent*tangent)
    return {"K0": 1+.25*call/(1+call), "R0": risk, "Rx0": rx, "Rz0": rz}


def make_old_flow(weights, mode):
    verify_references()
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from smooth_receiver import SmoothNoisyFlow
    from confinement import restoring

    if mode == "hcsn":
        return SmoothNoisyFlow(2*weights)
    if mode != "linearized_hcsn":
        raise ValueError("declared HCSN reference mode required")

    class LinearizedReference(SmoothNoisyFlow):
        def __init__(self, graph):
            super().__init__(graph)
            self.anchor = anchor_channels(self)

        def rhs(self, state, theta, drive=0.):
            state, theta = self.validate(state, theta)
            x, h, z, w = (state[..., j::4] for j in range(4))
            external = np.asarray(drive, dtype=np.float64)
            if not np.isfinite(external).all() or np.any(np.abs(external) > .05):
                raise ValueError("independent linearized input guard")
            _, bz = self.base.boundary(z, theta[:3])
            risk = self.anchor["R0"]+self.anchor["Rx0"]*(x-.05)+self.anchor["Rz0"]*(z-.1)
            if np.any(risk < 0) or np.any(risk > 1):
                raise ValueError("independent linearized risk guard")
            _, received, decoded = self.wire(state, theta)
            dz = theta[1]*(2*x-z)
            dx = (-self.anchor["K0"]*(x-.05)-1.62*risk+h+external
                  +theta[0]*(decoded@self.graph.T)-bz*dz+restoring(x, 4.))
            return np.stack((dx, .03*(1.62*risk-h), dz,
                             theta[1]*theta[3]*(received-w)), -1).reshape(state.shape)

    return LinearizedReference(2*weights)


class NumpyEncoder:
    def __init__(self, name, parameters, substeps=16):
        self.name, self.p, self.substeps = name, parameters, substeps
        self.flow = None
        self.minimum = np.full(4, np.inf)
        self.maximum = np.full(4, -np.inf)
        self.minimum_lif_threshold_distance = np.inf
        self.samples = self.substep_network_vectors = 0
        if name in ("hcsn", "linearized_hcsn"):
            self.cells = 16
            if parameters["raw_connection"].shape != (16, 16):
                raise ValueError("real boundary-only study requires sixteen cells")
            self.weights = .5*np.tanh(parameters["raw_connection"])/16
            self.flow = make_old_flow(self.weights, name)
            self.anchor = anchor_channels(self.flow)
        elif name == "lif":
            self.cells = 16
            self.weights = .5*np.tanh(parameters["raw_connection"])/16
        elif name != "sdpa":
            raise ValueError("unknown frozen encoder")

    def linear(self, value, prefix):
        return value@self.p[prefix+".weight"].T+self.p[prefix+".bias"]

    def emitted_boundary(self, state):
        # The sender uses amplitude*tanh(z)/half directly. Do not replace it
        # with the physical-coordinate boundary's cancellation-prone path.
        return self.flow.boundary_differentials(state[..., 2::4], THETA)[0]

    def hcsn(self, features):
        batch = len(features)
        initial = np.tile([.05, 1.62*self.anchor["R0"], .1, .1], self.cells)
        state = np.broadcast_to(initial, (batch, initial.size)).copy()
        initial_message = self.emitted_boundary(state)
        events = np.zeros((batch, self.cells), dtype=np.int64)
        messages = []
        for frame in range(6):
            drive = .05*np.tanh(self.linear(features[:, frame], "input"))
            for _ in range(self.substeps):
                before = state[:, 0::4].copy()
                state, _, _, stages = self.flow.step(state, THETA, dt=1/128, drive=drive)
                events += (before > 0) & (state[:, 0::4] <= 0)
                all_stages = np.stack(stages).reshape(-1, 4)
                self.minimum = np.minimum(self.minimum, all_stages.min(axis=0))
                self.maximum = np.maximum(self.maximum, all_stages.max(axis=0))
                if self.name == "linearized_hcsn":
                    risk = (self.anchor["R0"]+self.anchor["Rx0"]*(all_stages[:, 0]-.05)
                            +self.anchor["Rz0"]*(all_stages[:, 2]-.1))
                    if np.any(risk < 0) or np.any(risk > 1):
                        raise ValueError("independent all-stage linearized risk guard")
                self.substep_network_vectors += batch
            messages.append((self.emitted_boundary(state)-initial_message)/.05)
        history = np.stack(messages, axis=1)
        representation = np.concatenate((history.mean(axis=1), history[:, -1]), axis=1)
        return self.linear(representation, "readout"), events

    def lif(self, features):
        voltage = np.zeros((len(features), self.cells), dtype=np.float64)
        previous = np.zeros_like(voltage)
        accumulated = np.zeros_like(voltage)
        leak = math.exp(-(1/128)/.1)
        for frame in range(6):
            affine = self.linear(features[:, frame], "input")
            # Torch's declared F.softplus uses beta=1, threshold=20.
            current = np.where(affine > 20., affine, np.logaddexp(0., affine))
            for _ in range(self.substeps):
                candidate = leak*voltage+(1-leak)*(current+previous@self.weights.T)
                self.minimum_lif_threshold_distance = min(
                    self.minimum_lif_threshold_distance, float(np.min(np.abs(candidate-1.))))
                spike = (candidate >= 1.).astype(np.float64)
                voltage, previous = candidate-spike, spike
                accumulated += spike
                self.substep_network_vectors += len(features)
        representation = np.concatenate((accumulated/(6*self.substeps), voltage), axis=1)
        return self.linear(representation, "readout"), accumulated.astype(np.int64)

    def layer_norm(self, value, prefix):
        mean = value.mean(axis=-1, keepdims=True)
        centered = value-mean
        variance = np.mean(centered*centered, axis=-1, keepdims=True)
        return centered/np.sqrt(variance+1e-5)*self.p[prefix+".weight"]+self.p[prefix+".bias"]

    def attention(self, features):
        hidden = self.linear(features, "input")+self.p["position"]
        joined = self.linear(self.layer_norm(hidden, "norm_attention"), "qkv")
        q, k, v = [item.reshape(len(features), 6, 2, 4).transpose(0, 2, 1, 3)
                   for item in np.split(joined, 3, axis=-1)]
        scores = q@k.transpose(0, 1, 3, 2)/math.sqrt(4.)
        attended = (softmax(scores)@v).transpose(0, 2, 1, 3).reshape(len(features), 6, 8)
        hidden = hidden+self.linear(attended, "output")
        intermediate = self.linear(self.layer_norm(hidden, "norm_feedforward"), "feedforward.0")
        erf = np.vectorize(math.erf, otypes=[np.float64])
        activated = .5*intermediate*(1+erf(intermediate/math.sqrt(2.)))
        hidden = hidden+self.linear(activated, "feedforward.2")
        representation = np.concatenate((hidden.mean(axis=1), hidden[:, -1]), axis=1)
        return self.linear(representation, "readout"), None

    def forward(self, features):
        features = np.asarray(features, dtype=np.float64)
        if features.ndim != 3 or features.shape[1:] != (6, 16) or not np.isfinite(features).all():
            raise ValueError("finite fixed features required")
        if self.name in ("hcsn", "linearized_hcsn"):
            result = self.hcsn(features)
        elif self.name == "lif":
            result = self.lif(features)
        else:
            result = self.attention(features)
        if not np.isfinite(result[0]).all():
            raise ValueError("nonfinite independent forward result")
        self.samples += len(features)
        return result

    def diagnostics(self):
        result = {"model": self.name, "samples": self.samples,
                  "substep_network_vectors": self.substep_network_vectors,
                  "training_executed": False, "torch_imported_by_this_module": False}
        if self.flow is not None:
            result.update(state_min=self.minimum.tolist(), state_max=self.maximum.tolist(),
                          actual_inverse_evaluations=self.flow.inverse_evaluations,
                          inverse_residual=self.flow.max_visited_inverse_residual,
                          actual_newton_iterations=6*self.flow.inverse_evaluations)
        if self.name == "lif":
            result["minimum_threshold_distance"] = self.minimum_lif_threshold_distance
        return result
