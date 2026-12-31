"""Endogenous HX boundaries through two continuous renewal layers and time.

The existing full financial kernel supplies its exact first-order arithmetic
Jacobian. Matrix-exponential Frechet derivatives and a reverse tape supply the
new composition. This is a frozen-coefficient neural system, not a claim that
arbitrary moving financial boundaries retain the stationary closed form.
"""

import importlib.util
from pathlib import Path

import numpy as np
from scipy.linalg import expm, expm_frechet


SOURCE = Path(__file__).resolve().parents[1] / "calibrated_operator_r11_20261031/numerics/kernel.py"
_SPEC = importlib.util.spec_from_file_location("parameter_flow_full_hx", SOURCE)
HX = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(HX)
SCALES = np.array([.006, .004, .025, .04, .04, .002, .1, .3, 2.])


def _boundary_partial(theta, asset):
    """Partial derivative in b, holding financial parameters and asset fixed.

    Used only by the intentionally incorrect stop-boundary-gradient control.
    All financial formulas and derivative rules are delegated to the old core.
    """
    model = HX.FullHX([HX.Dual(p, np.zeros(1)) for p in theta])
    model.b = HX.Dual(model.b.v, np.ones(1))
    x = HX.log(HX.Dual(asset, np.zeros(1)) / model.b)
    equity = model.equity(x)
    hit, put = model.first_hit(x, model.m)
    debt = model.c / model.R + model.discount * model.q * (1 - hit)
    debt += (model.alpha * model.b / model.m - model.c / model.R) * put
    return np.array([v.g[0] for v in (model.b, equity, hit, put, debt)])


def financial_channels(theta, asset, derivative_mode="full"):
    values, jac = HX.evaluate(theta, asset, coordinate="asset")
    boundary, equity, hit, put, _ = values
    if asset <= boundary or equity < 0:
        raise ValueError("The differentiable composition requires continuation states")
    recovery = theta[3] * boundary
    q_recovery = (theta[0] + theta[5]) * recovery
    eps = 128 * np.finfo(float).eps
    if (theta[8] - recovery <= eps * max(1., abs(theta[8]), abs(recovery))
            or theta[7] - q_recovery <= eps * max(1., abs(theta[7]), abs(q_recovery))):
        raise ValueError("Outside the established sufficient stopping-admission margins")
    if derivative_mode == "frozen_boundary":
        jac = jac - np.outer(_boundary_partial(theta, asset), jac[0])
    elif derivative_mode != "full":
        raise ValueError("Unknown derivative mode")
    denominator = equity + boundary
    transform = np.zeros((3, 5))
    transform[0, 0] = -equity / denominator ** 2
    transform[0, 1] = boundary / denominator ** 2
    transform[1, 3] = transform[2, 2] = 1.
    channels = np.array([equity / denominator, put, hit])
    return channels, transform @ jac, np.log(asset / boundary), boundary


def renewal_step(channels, initial, dt, with_jacobian):
    """Exact frozen-step state and expected event count, including readiness.

    a'=.5-(.5+h)a; z'=-.75z+.75[(3(1-c)+9p)/16+.25ha]; n'=ha.
    n starts at zero in every interval. It counts expected events, not samples.
    """
    if np.iscomplexobj(channels) or np.iscomplexobj(initial) or np.iscomplexobj(dt):
        raise ValueError("Real channels, state and step required")
    channels, initial = np.asarray(channels, dtype=float), np.asarray(initial, dtype=float)
    if (channels.shape != (3,) or initial.shape != (2,) or not np.isfinite(dt) or dt <= 0
            or not np.isfinite(channels).all() or not np.isfinite(initial).all()
            or np.any((channels < 0) | (channels > 1)) or np.any((initial < 0) | (initial > 1))):
        raise ValueError("Finite channels/readiness/state in [0,1] and positive dt required")
    call, put, hit = channels
    matrix = np.array([
        [-.75, .75 * .25 * hit, 0., .75 * (3 * (1 - call) + 9 * put) / 16],
        [0., -(.5 + hit), 0., .5],
        [0., hit, 0., 0.],
        [0., 0., 0., 0.],
    ])
    augmented = np.array([initial[0], initial[1], 0., 1.])
    transition = expm(dt * matrix)
    output = (transition @ augmented)[:3]
    if not with_jacobian:
        return output, None, None
    directions = np.zeros((3, 4, 4))
    directions[0, 0, 3] = -.75 * 3 / 16
    directions[1, 0, 3] = .75 * 9 / 16
    directions[2, 0, 1] = .75 * .25
    directions[2, 1, 1] = -1.
    directions[2, 2, 1] = 1.
    channels_jac = np.column_stack([
        (expm_frechet(dt * matrix, dt * direction, compute_expm=False) @ augmented)[:3]
        for direction in directions
    ])
    return output, transition[:3, :2], channels_jac


class ParameterFlow:
    """Two full-parameter financial cells with physical-asset input charts.

    Reference assets are fixed at construction, never tied to trainable b*.
    Within each interval the financial channels are held fixed. Both carried
    state and the previous layer's current output participate in the next step.
    """

    def __init__(self, dt=.2):
        if np.iscomplexobj(dt):
            raise ValueError("Real step required")
        if not np.isfinite(dt) or dt <= 0:
            raise ValueError("Positive finite step required")
        self.dt = dt
        boundary = HX.evaluate(HX.BASE, .3, coordinate="log_distance")[0][0]
        self.reference_assets = boundary * np.exp([.26, .30])
        self.initial = np.array([[.32, .8], [.38, .75]])
        self.input_gain = np.array([.14, .09])
        self.recurrent_gain = .12
        self.coupling = np.array([.35, -.12, 1.8])
        self.coupling_center = np.array([.4, .7, .025])

    def forward(self, theta, inputs, *, with_jacobian=False, derivative_mode="full"):
        if np.iscomplexobj(theta) or np.iscomplexobj(inputs):
            raise ValueError("Real parameters and inputs required")
        theta, inputs = np.asarray(theta, dtype=float), np.asarray(inputs, dtype=float)
        if theta.shape != (2, 9) or inputs.ndim != 1 or not inputs.size or not np.isfinite(inputs).all():
            raise ValueError("Expected [2,9] parameters and a finite nonempty input sequence")
        outputs = np.zeros((len(inputs), 2, 3))
        margins, boundaries, assets, tape = [], [], [], []
        state = self.initial.copy()
        for time, external in enumerate(inputs):
            for layer in range(2):
                log_asset = self.input_gain[layer] * external + self.recurrent_gain * (state[layer, 0] - .4)
                if layer:
                    log_asset += self.coupling @ (outputs[time, layer - 1] - self.coupling_center)
                asset = self.reference_assets[layer] * np.exp(log_asset)
                channels, financial_jac, margin, boundary = financial_channels(theta[layer], asset, derivative_mode)
                output, initial_jac, channels_jac = renewal_step(channels, state[layer], self.dt, with_jacobian)
                outputs[time, layer] = output
                margins.append(margin)
                boundaries.append(boundary)
                assets.append(asset)
                if with_jacobian:
                    financial_pull = channels_jac @ financial_jac
                    asset_jac = financial_pull[:, -1]
                    previous_jac = initial_jac.copy()
                    previous_jac[:, 0] += asset_jac * asset * self.recurrent_gain
                    previous_layer_jac = np.outer(asset_jac, asset * self.coupling) if layer else None
                    tape.append((time, layer, financial_pull[:, :9], previous_jac,
                                 previous_layer_jac, asset_jac * asset * self.input_gain[layer]))
                state[layer] = output[:2]
        return dict(outputs=outputs, state=state, margins=np.array(margins).reshape(-1, 2),
                    boundaries=np.array(boundaries).reshape(-1, 2), assets=np.array(assets).reshape(-1, 2), tape=tape)

    def prediction(self, outputs):
        return outputs[:, -1] * np.array([1., 1., 1 / self.dt])

    def loss(self, theta, inputs, target, *, gradient=False, derivative_mode="full"):
        if np.iscomplexobj(target):
            raise ValueError("Real target required")
        result = self.forward(theta, inputs, with_jacobian=gradient, derivative_mode=derivative_mode)
        prediction = self.prediction(result["outputs"])
        target = np.asarray(target, dtype=float)
        if target.shape != prediction.shape or not np.isfinite(target).all():
            raise ValueError("Finite target must match upper-layer [time,3] prediction")
        difference = prediction - target
        weights = np.array([1., .3, 1.5])
        result["prediction"] = prediction
        result["loss"] = .5 * np.sum(weights * difference ** 2) / len(inputs)
        if not gradient:
            return result
        adjoint = np.zeros_like(result["outputs"])
        adjoint[:, -1] = difference * weights * np.array([1., 1., 1 / self.dt]) / len(inputs)
        parameter_gradient, input_gradient, initial_gradient = np.zeros((2, 9)), np.zeros(len(inputs)), np.zeros((2, 2))
        for time, layer, parameters_jac, previous_jac, lower_jac, external_jac in reversed(result["tape"]):
            bar = adjoint[time, layer].copy()
            parameter_gradient[layer] += parameters_jac.T @ bar
            input_gradient[time] += external_jac @ bar
            if time:
                adjoint[time - 1, layer, :2] += previous_jac.T @ bar
            else:
                initial_gradient[layer] += previous_jac.T @ bar
            if layer:
                adjoint[time, layer - 1] += lower_jac.T @ bar
        result.update(gradient=parameter_gradient, input_gradient=input_gradient, initial_gradient=initial_gradient)
        return result
