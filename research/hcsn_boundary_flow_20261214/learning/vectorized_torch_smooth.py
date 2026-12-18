"""Vectorized FP64 four-state field with the actual six-step smooth receiver.

Only gain-free physical W, external drive and initial state are differentiable
inputs. eta=.7, amplitude=.0004 and kappa=2 are fixed. The inverse custom
autograd primitive differentiates all six finite Newton stages analytically;
it does not substitute an ideal inverse. Only first-order BP is supported.

Numeric guards collect every SSPRK Euler/convex-combination stage on device.
Call diagnostics(require_valid=True) before an optimizer update. No neural
state or linearized risk is clipped. track_guard=False is unqualified use.
"""
import hashlib
import json
import math
from pathlib import Path

import torch
from torch.autograd.function import once_differentiable

TABLE_SHA = "917aa1e199f80caffe3a8039bcae8d7791b56b7eaead58e237951b1e9923fcd8"
ETA, AMPLITUDE, KAPPA, MAX_STEP = .7, .0004, 2., 1/128
LOW, HIGH = (-1., 0., -2., -2.), (.3, 1.62, .6, .6)


def _boundary_value(t, beta, half):
    argument = AMPLITUDE*t/half
    previous, current = torch.ones_like(argument), argument
    value = beta[0]+beta[1]*current
    for degree in range(2, 7):
        following = 2*argument*current-previous
        value = value+beta[degree]*following
        previous, current = current, following
    return value/.001


def _boundary_details(t, beta, half):
    """Same value/first/second Chebyshev recurrence as SmoothNoisyFlow."""
    argument = AMPLITUDE*t/half
    previous, current = torch.ones_like(argument), argument
    d_previous, d_current = torch.zeros_like(argument), torch.ones_like(argument)
    dd_previous, dd_current = torch.zeros_like(argument), torch.zeros_like(argument)
    value, first, second = beta[0]+beta[1]*current, beta[1]*d_current, beta[1]*dd_current
    for degree in range(2, 7):
        following = 2*argument*current-previous
        d_following = 2*current+2*argument*d_current-d_previous
        dd_following = 4*d_current+2*argument*dd_current-dd_previous
        value, first, second = (value+beta[degree]*following, first+beta[degree]*d_following,
                                second+beta[degree]*dd_following)
        previous, current = current, following
        d_previous, d_current = d_current, d_following
        dd_previous, dd_current = dd_current, dd_following
    return value/.001, first*AMPLITUDE/half/.001, second*(AMPLITUDE/half)**2/.001


def _inverse_program(projected, beta, half, midpoint, initial_slope, tangent):
    t = (projected-midpoint)/initial_slope
    derivative = torch.ones_like(t)/initial_slope
    maximum_t = t.detach().abs().amax()
    minimum_slope = initial_slope.detach()
    for _ in range(6):
        value, slope, curvature = _boundary_details(t, beta, half)
        residual = value-projected
        if tangent:
            derivative = residual*curvature/slope.square()*derivative+1/slope
        t = t-residual/slope
        maximum_t = torch.maximum(maximum_t, t.detach().abs().amax())
        minimum_slope = torch.minimum(minimum_slope, slope.detach().amin())
    received = torch.atanh(t)
    return received, derivative/(1-t.square()), maximum_t, minimum_slope


class _SixNewtonInverse(torch.autograd.Function):
    @staticmethod
    def forward(ctx, projected, beta, half, midpoint, initial_slope):
        received, derivative, max_t, min_slope = _inverse_program(
            projected, beta, half, midpoint, initial_slope, True)
        ctx.save_for_backward(derivative)
        ctx.mark_non_differentiable(derivative, max_t, min_slope)
        return received, derivative, max_t, min_slope

    @staticmethod
    @once_differentiable
    def backward(ctx, output_gradient, derivative_gradient, max_gradient, min_gradient):
        derivative, = ctx.saved_tensors
        return output_gradient*derivative if output_gradient is not None else None, None, None, None, None


class TorchSmoothFlow:
    def __init__(self, table_path, mode="financial", track_guard=True):
        raw = Path(table_path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != TABLE_SHA:
            raise ValueError("fixed financial table identity required")
        document = json.loads(raw)
        if document["coefficient_shape"] != [7, 64] or mode not in ("financial", "linearized"):
            raise ValueError("fixed table shape and declared mode required")
        self.rows = document["chebyshev_coefficients"]
        if not all(math.isfinite(value) for row in self.rows for value in row):
            raise ValueError("finite table coefficients required")
        self.mid, self.half, self.scale = [document[key] for key in ("liquidity_mid", "liquidity_half", "state_scale")]
        self.mode, self.track_guard, self._cache = mode, bool(track_guard), {}
        self.reset_diagnostics()

    def reset_diagnostics(self):
        self._statistics = {}
        self.steps = self.rhs_calls = self.inverse_evaluations = 0
        self.stage_state_vectors = self.stage_cell_states = 0

    def _constants(self, reference):
        if reference.dtype != torch.float64:
            raise ValueError("only frozen FP64 kernel is qualified")
        key = reference.device
        if key not in self._cache:
            # Normal tensors remain usable in training after inference callers.
            with torch.inference_mode(False), torch.enable_grad():
                matrix = torch.tensor(self.rows, dtype=torch.float64, device=key)
                beta = matrix[:, 0]
                dc = [0.]*6
                dc[5], dc[4] = 12*self.rows[6][0], 10*self.rows[5][0]
                for j in range(3, 0, -1):
                    dc[j] = 2*(j+1)*self.rows[j+1][0]+dc[j+2]
                dc[0] = self.rows[1][0]+dc[2]/2
                constants = {"matrix": matrix, "beta": beta,
                             "beta_ell": torch.tensor([x/self.half for x in dc], dtype=torch.float64, device=key),
                             "low": matrix.new_tensor(LOW), "high": matrix.new_tensor(HIGH)}
                zero = matrix.new_zeros(())
                midpoint, initial_slope, _ = _boundary_details(zero, beta, self.half)
                constants.update(midpoint=midpoint, initial_slope=initial_slope,
                                 lower=_boundary_value(torch.tanh(matrix.new_tensor(-2.)), beta, self.half),
                                 upper=_boundary_value(torch.tanh(matrix.new_tensor(.6)), beta, self.half))
                x0, z0 = matrix.new_tensor(.05, requires_grad=True), matrix.new_tensor(.1, requires_grad=True)
                coeff, _ = self._condition(z0, constants)
                call0, risk0 = self._channels(x0, coeff)
                rx0, rz0 = torch.autograd.grad(risk0, (x0, z0))
                constants.update(K0=(1+.25*call0/(1+call0)).detach(), R0=risk0.detach(),
                                 Rx0=rx0.detach(), Rz0=rz0.detach())
                self._cache[key] = constants
        return self._cache[key]

    @staticmethod
    def _cheb_scalar(argument, coefficients):
        last, previous = torch.zeros_like(argument), torch.zeros_like(argument)
        for index in range(len(coefficients)-1, 0, -1):
            current = 2*argument*last-previous+coefficients[index]
            previous, last = last, current
        return argument*last-previous+coefficients[0]

    def _condition(self, z, constants):
        tangent = torch.tanh(z)
        argument = (self.mid+AMPLITUDE*tangent-self.mid)/self.half
        terms = [torch.ones_like(argument), argument]
        for _ in range(2, 7):
            terms.append(2*argument*terms[-1]-terms[-2])
        coeff = torch.stack(terms, -1)@constants["matrix"]
        bz = self._cheb_scalar(argument, constants["beta_ell"])*AMPLITUDE*(1-tangent.square())
        return coeff, bz

    def _neural_boundary(self, z, constants):
        tangent = torch.tanh(z)
        argument = (self.mid+AMPLITUDE*tangent-self.mid)/self.half
        b = self._cheb_scalar(argument, constants["beta"])
        bz = self._cheb_scalar(argument, constants["beta_ell"])*AMPLITUDE*(1-tangent.square())
        return b, bz

    def _channels(self, x, coeff):
        positive = torch.where(x > 0, x, torch.zeros_like(x))
        u = positive/self.scale
        powers = torch.cumprod(torch.cat((torch.ones_like(u).unsqueeze(-1),
                                          u.unsqueeze(-1).expand(u.shape+(30,))), -1), -1)
        rho = coeff[..., 1]
        call = positive.square()*(coeff[..., 2:33]*powers).sum(-1)
        positive_risk = 1-rho-rho*positive+positive.square()*(coeff[..., 33:64]*powers).sum(-1)
        risk = torch.where(x > 0, positive_risk, 1-rho*torch.exp(x))
        return call, risk

    @staticmethod
    def _project(value, lower, upper):
        width = .001*(upper-lower)
        left = ((torch.minimum(torch.maximum(value, lower), lower+width)-lower)/width).clamp(0., 1.)
        right = ((upper-torch.minimum(torch.maximum(value, upper-width), upper))/width).clamp(0., 1.)
        lo_value, hi_value = lower+width/2+width*left.square()/2, upper-width/2-width*right.square()/2
        return torch.where(value < lower+width, lo_value, torch.where(value > upper-width, hi_value, value))

    def inverse_plain(self, projected):
        """Qualification only: native autograd through the same finite program."""
        c = self._constants(projected)
        return _inverse_program(projected, c["beta"], self.half, c["midpoint"], c["initial_slope"], False)[0]

    def inverse_custom(self, projected):
        c = self._constants(projected)
        return _SixNewtonInverse.apply(projected, c["beta"], self.half, c["midpoint"], c["initial_slope"])[0]

    def _record(self, key, value, minimum=False):
        if self.track_guard:
            value = value.detach()
            previous = self._statistics.get(key)
            self._statistics[key] = value if previous is None else (
                torch.minimum(previous, value) if minimum else torch.maximum(previous, value))

    def _finite(self, *values):
        if self.track_guard:
            failure = torch.stack([(~torch.isfinite(value.detach())).any() for value in values]).any()
            previous = self._statistics.get("nonfinite")
            self._statistics["nonfinite"] = failure if previous is None else torch.logical_or(previous, failure)

    def _wire(self, z, w, c, noise=0.):
        message = _boundary_value(torch.tanh(z), c["beta"], self.half)
        noisy = message+noise
        projected = self._project(noisy, c["lower"], c["upper"])
        received, inverse_p, maximum_t, minimum_slope = _SixNewtonInverse.apply(
            projected, c["beta"], self.half, c["midpoint"], c["initial_slope"])
        decoded = (KAPPA*received+(1-KAPPA)*w)/2
        self.inverse_evaluations += received.numel()
        if self.track_guard:
            with torch.no_grad():
                recovered = _boundary_value(torch.tanh(received), c["beta"], self.half)
                self._finite(message, projected, received, decoded, inverse_p)
                self._record("inverse_residual", (recovered-projected).abs().amax())
                self._record("inverse_t_abs", maximum_t)
                self._record("inverse_slope", minimum_slope, True)
                self._record("received_min", received.amin(), True)
                self._record("received_max", received.amax())
                self._record("decoded_abs", decoded.abs().amax())
                hard = torch.minimum(torch.maximum(noisy, c["lower"]), c["upper"])
                self._record("projection_displacement", (projected-hard).abs().amax())
        return received, decoded

    @staticmethod
    def _transition(t):
        return torch.where(t <= 0, torch.zeros_like(t),
                           torch.where(t >= 1, torch.ones_like(t), t.square()*(3-2*t)))

    def _shape(self, state, W=None, drive=None):
        if (not isinstance(state, torch.Tensor) or state.dtype != torch.float64 or state.ndim != 3
                or state.shape[-1] != 4 or min(state.shape[:2]) < 1):
            raise ValueError("nonempty [batch,cells,4] FP64 state required")
        if W is None:
            return None
        cells = state.shape[1]
        if (not isinstance(W, torch.Tensor) or W.shape != (cells, cells)
                or W.device != state.device or W.dtype != state.dtype):
            raise ValueError("matching physical W[cells,cells] required")
        if not isinstance(drive, torch.Tensor):
            drive = torch.as_tensor(drive, dtype=state.dtype, device=state.device)
        if drive.device != state.device or drive.dtype != state.dtype or tuple(drive.shape) not in ((), (cells,), tuple(state.shape[:2])):
            raise ValueError("matching scalar, cell-wise or full [batch,cells] drive required")
        self._finite(state, W, drive)
        self._record("weight_row_abs", W.detach().abs().sum(-1).amax())
        self._record("drive_abs", drive.detach().abs().amax())
        return drive

    def rhs(self, state, W, drive=0.):
        drive = self._shape(state, W, drive)
        c = self._constants(state)
        x, h, z, w = state.unbind(-1)
        if self.mode == "financial":
            coeff, bz = self._condition(z, c)
            call, risk = self._channels(x, coeff)
            restoring_factor = 1+.25*call/(1+call)
        else:
            _, bz = self._neural_boundary(z, c)
            risk = c["R0"]+c["Rx0"]*(x-.05)+c["Rz0"]*(z-.1)
            restoring_factor = c["K0"]
        received, decoded = self._wire(z, w, c)
        dz = ETA*(2*x-z)
        inward = 4*(self._transition((-.12-x)/(-.12-(-1.)))-self._transition((x-.2)/(.3-.2)))
        dx = -restoring_factor*(x-.05)-1.62*risk+h+drive+decoded@W.T-bz*dz+inward
        result = torch.stack((dx, .03*(1.62*risk-h), dz, ETA*KAPPA*(received-w)), -1)
        self._finite(result, risk, bz)
        self._record("risk_min", risk.detach().amin(), True)
        self._record("risk_max", risk.detach().amax())
        self.rhs_calls += 1
        return result

    def step(self, state, W, drive=0., dt=MAX_STEP):
        if not math.isfinite(dt) or not 0 < dt <= MAX_STEP:
            raise ValueError("fixed SSPRK3 step contract")
        first = state+dt*self.rhs(state, W, drive)
        second_euler = first+dt*self.rhs(first, W, drive)
        second = state+.25*(second_euler-state)
        third_euler = second+dt*self.rhs(second, W, drive)
        result = state+(2/3)*(third_euler-state)
        self.steps += 1
        self.stage_state_vectors += 6*state.shape[0]
        self.stage_cell_states += 6*state.shape[0]*state.shape[1]
        if self.track_guard:
            with torch.no_grad():
                stages = torch.stack([x.detach() for x in (state, first, second_euler, second, third_euler, result)])
                self._finite(stages)
                self._record("state_min", stages.amin((0, 1, 2)), True)
                self._record("state_max", stages.amax((0, 1, 2)))
                if self.mode == "linearized":
                    c = self._constants(state)
                    risk = c["R0"]+c["Rx0"]*(stages[..., 0]-.05)+c["Rz0"]*(stages[..., 2]-.1)
                    self._finite(risk)
                    self._record("risk_min", risk.amin(), True)
                    self._record("risk_max", risk.amax())
        return result

    def initial_state(self, batch, cells, device="cpu", dtype=torch.float64):
        if not isinstance(batch, int) or not isinstance(cells, int) or min(batch, cells) < 1:
            raise ValueError("positive integer batch and cell counts required")
        reference = torch.empty((), dtype=dtype, device=device)
        c = self._constants(reference)
        anchor = torch.stack((reference.new_tensor(.05), 1.62*c["R0"], reference.new_tensor(.1), reference.new_tensor(.1)))
        return anchor.expand(batch, cells, 4).clone()

    def initial_physical(self, batch, cells, device="cpu", dtype=torch.float64):
        return self.as_physical(self.initial_state(batch, cells, device, dtype))

    def from_physical(self, state):
        self._shape(state)
        b = self._condition(state[..., 2], self._constants(state))[0][..., 0]
        return torch.stack((state[..., 0]-b, state[..., 1], state[..., 2], state[..., 3]), -1)

    def as_physical(self, state):
        self._shape(state)
        b = self._condition(state[..., 2], self._constants(state))[0][..., 0]
        return torch.stack((state[..., 0]+b, state[..., 1], state[..., 2], state[..., 3]), -1)

    def diagnostics(self, require_valid=True):
        if not self.track_guard or "state_min" not in self._statistics:
            if require_valid:
                raise ValueError("a complete guarded run is required before qualification/update")
            return {"guarded": False, "qualified": False}
        stats = {key: value.detach().cpu().tolist() for key, value in self._statistics.items()}
        checks = {"finite": not stats["nonfinite"],
                  "state_domain": all(lo <= actual for lo, actual in zip(LOW, stats["state_min"]))
                    and all(actual <= hi for actual, hi in zip(stats["state_max"], HIGH)),
                  "physical_weights": stats["weight_row_abs"] <= .5,
                  "drive": stats["drive_abs"] <= .05,
                  "six_step_inverse": stats["inverse_t_abs"] < .99 and stats["inverse_slope"] > 0
                    and -2 <= stats["received_min"] <= stats["received_max"] <= .6
                    and stats["inverse_residual"] <= 2e-11,
                  "risk_range": 0 <= stats["risk_min"] <= stats["risk_max"] <= 1}
        qualified = all(checks.values())
        result = {"guarded": True, "qualified": qualified, "checks": checks, "mode": self.mode, **stats,
                  "ssprk_steps": self.steps, "rhs_batch_calls": self.rhs_calls,
                  "actual_inverse_evaluations": self.inverse_evaluations,
                  "actual_newton_iterations": 6*self.inverse_evaluations,
                  "all_stage_network_vectors_checked": self.stage_state_vectors,
                  "all_stage_cell_states_checked": self.stage_cell_states,
                  "inverse_backward": "exact finite-six-step first derivative; no double backward"}
        if require_valid and not qualified:
            raise ValueError("finite/domain qualification failed: "+json.dumps(result, allow_nan=True))
        return result
