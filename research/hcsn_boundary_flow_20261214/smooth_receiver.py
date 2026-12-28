"""C1 bounded noisy receiver, separate from the frozen clean four-state flow.

The projection is exactly the identity on an inner interval, one-Lipschitz,
and C1 at every join. Noise is a fixed, known exogenous vector per instance;
piecewise-constant schedules use independently prepared instances. The new
inverse has six unclipped Newton stages, differentiated as actually written.
"""

import hashlib
from pathlib import Path

import numpy as np

import causal_network


CAUSAL_SHA = "61dce2d874fe94d7c9515a0a5496d04367bf8a0ee64cc1e4217bc4cf2b543826"
if hashlib.sha256(Path(causal_network.__file__).read_bytes()).hexdigest() != CAUSAL_SHA:
    raise ValueError("frozen clean causal dependency changed")
WIDTH_FRACTION = .001


def project_c1(value, lower, upper, lower_parameter=0., upper_parameter=0.):
    """Return projected value, d/d(value), and endpoint-induced derivative.

    The last derivative holds value fixed. It includes the derivative of
    width=.001*(upper-lower). All inputs may broadcast to a common shape.
    Clipping is used to evaluate bounded quadratic branches safely, while
    their mathematical joins have matching first derivatives.
    """
    value, lower, upper, lower_parameter, upper_parameter = np.broadcast_arrays(
        *[np.asarray(a, dtype=np.float64) for a in
          (value, lower, upper, lower_parameter, upper_parameter)]
    )
    if not all(np.isfinite(a).all() for a in
               (value, lower, upper, lower_parameter, upper_parameter)):
        raise ValueError("finite projection inputs required")
    width = WIDTH_FRACTION * (upper - lower)
    width_parameter = WIDTH_FRACTION * (upper_parameter - lower_parameter)
    if (np.any(width <= 0) or not np.isfinite(width).all()
            or np.any(lower + width >= upper - width)):
        raise ValueError("ordered finite projection endpoints required")
    left = (np.clip(value, lower, lower + width) - lower) / width
    right = (upper - np.clip(value, upper - width, upper)) / width
    left = np.clip(left, 0., 1.)
    right = np.clip(right, 0., 1.)
    lower_value = lower + width / 2 + width * left**2 / 2
    upper_value = upper - width / 2 - width * right**2 / 2
    lower_derivative = ((1 - left) * lower_parameter
                        + (1 - left**2) * width_parameter / 2)
    upper_derivative = ((1 - right) * upper_parameter
                        - (1 - right**2) * width_parameter / 2)
    below, above = value < lower + width, value > upper - width
    projected = np.where(below, lower_value, np.where(above, upper_value, value))
    slope = np.where(below, left, np.where(above, right, 1.))
    parameter = np.where(below, lower_derivative, np.where(above, upper_derivative, 0.))
    if not all(np.isfinite(a).all() for a in (projected, slope, parameter)):
        raise ValueError("nonfinite projection result")
    return projected, slope, parameter


class SmoothNoisyFlow(causal_network.AugmentedFlow):
    """Four-state flow with a C1 saturating, calibrated boundary receiver.

    The inherited SSPRK3 integrator calls the overridden wire and derivative
    routines, so every internal stage uses the actual nonlinear inverse.
    This is a distinct model outside the unchanged identity region.
    """

    def __init__(self, graph, noise=0.):
        super().__init__(graph)
        noise = np.asarray(noise, dtype=np.float64)
        if noise.ndim == 0:
            noise = np.full(self.cells, noise, dtype=np.float64)
        if noise.shape != (self.cells,) or not np.isfinite(noise).all():
            raise ValueError("finite cell-wise exogenous message noise required")
        self.noise = noise.copy()
        self.noise.flags.writeable = False
        self.max_visited_inverse_residual = 0.
        self.max_visited_projection_displacement = 0.

    def boundary_differentials(self, z, theta):
        """Normalized boundary g and its z/e partial derivatives."""
        tangent = np.tanh(z)
        value, derivative_t, derivative_e, _, _ = self.boundary_t_details(tangent, theta[..., 2, None])
        return value, derivative_t * (1 - tangent**2), derivative_e

    def boundary_t_details(self, t, amplitude):
        """The degree-six boundary polynomial and exact symbolic partials.

        Chebyshev values and their first two derivatives are accumulated
        together, without pre-rounding a separately differentiated table.
        """
        half = self.base.static["half"]
        argument = amplitude * t / half
        if np.any(np.abs(argument) > 1) or not np.isfinite(argument).all():
            raise ValueError("Newton polynomial argument outside table")
        coefficients = self.base.static["matrix"][:, 0]
        previous, current = np.ones_like(argument), argument
        d_previous, d_current = np.zeros_like(argument), np.ones_like(argument)
        dd_previous, dd_current = np.zeros_like(argument), np.zeros_like(argument)
        value = coefficients[0] + coefficients[1] * current
        first = coefficients[1] * d_current
        second = coefficients[1] * dd_current
        for index in range(2, len(coefficients)):
            following = 2 * argument * current - previous
            d_following = 2 * current + 2 * argument * d_current - d_previous
            dd_following = 4 * d_current + 2 * argument * dd_current - dd_previous
            value = value + coefficients[index] * following
            first = first + coefficients[index] * d_following
            second = second + coefficients[index] * dd_following
            previous, current = current, following
            d_previous, d_current = d_current, d_following
            dd_previous, dd_current = dd_current, dd_following
        derivative_t = first * amplitude / half / .001
        derivative_e = first * t / half / .001
        derivative_tt = second * (amplitude / half)**2 / .001
        derivative_te = (first / half + second * amplitude * t / half**2) / .001
        return value / .001, derivative_t, derivative_e, derivative_tt, derivative_te

    def inverse_smooth(self, projected, amplitude):
        """Six fixed, unclipped Newton steps and their complete derivatives.

        Rational bounds separately show that all exact-arithmetic iterates
        remain inside |t|<.98. Execution guards reject a numerical violation;
        they never silently replace an iterate by an endpoint.
        """
        midpoint, slope, _, _, midpoint_slope_e = self.boundary_t_details(np.zeros_like(projected), amplitude)
        t = (projected - midpoint) / slope
        tangent_p = 1 / slope
        tangent_e = -t * midpoint_slope_e / slope
        for _ in range(6):
            if np.any(np.abs(t) >= .99):
                raise ValueError("unclipped Newton iterate guard")
            value, slope, value_e, slope_t, slope_e = self.boundary_t_details(t, amplitude)
            if not np.all(slope > 0):
                raise ValueError("nonpositive Newton slope")
            residual = value - projected
            local_t = residual * slope_t / slope**2
            tangent_p = local_t * tangent_p + 1 / slope
            tangent_e = local_t * tangent_e - value_e / slope + residual * slope_e / slope**2
            t = t - residual / slope
        received = np.arctanh(t)
        if (not np.isfinite(received).all() or np.any(received < -2) or np.any(received > .6)):
            raise ValueError("smooth inverse outside received state range")
        return received, tangent_p / (1 - t**2), tangent_e / (1 - t**2)

    def wire_details(self, state, theta):
        z, w = state[..., 2::4], state[..., 3::4]
        message, sender_z, sender_e = self.boundary_differentials(z, theta)
        lower, _, lower_e = self.boundary_differentials(np.full_like(z, -2.), theta)
        upper, _, upper_e = self.boundary_differentials(np.full_like(z, .6), theta)
        noisy = message + self.noise
        projected, projection_y, projection_e = project_c1(noisy, lower, upper, lower_e, upper_e)
        received, inverse_p, inverse_e = self.inverse_smooth(projected, theta[..., 2, None])
        recovered_message = self.boundary_differentials(received, theta)[0]
        received_z = inverse_p * projection_y * sender_z
        received_e = inverse_p * (projection_y * sender_e + projection_e) + inverse_e
        received_noise = inverse_p * projection_y
        ratio = theta[..., 3, None]
        decoded = (ratio * received + (1 - ratio) * w) / 2
        residual = float(np.max(np.abs(recovered_message - projected)))
        if residual > 2e-11:
            raise ValueError("numeric inverse residual exceeds declared execution guard")
        self.inverse_evaluations += int(received.size)
        self.max_visited_inverse_residual = max(self.max_visited_inverse_residual, residual)
        self.max_visited_decoded_output = max(self.max_visited_decoded_output, float(np.max(np.abs(decoded))))
        self.max_visited_projection_displacement = max(
            self.max_visited_projection_displacement,
            float(np.max(np.abs(projected - np.clip(noisy, lower, upper))))
        )
        return {"message": message, "noisy": noisy, "projected": projected,
                "received": received, "decoded": decoded, "received_z": received_z,
                "received_e": received_e, "received_noise": received_noise,
                "lower": lower, "upper": upper}

    def wire(self, state, theta):
        detail = self.wire_details(state, theta)
        return detail["message"], detail["received"], detail["decoded"]

    def local_derivatives(self, state, theta, drive=0.):
        """Complete C1 stage derivatives with fixed additive message noise."""
        state, theta = self.validate(state, theta)
        if state.ndim != 1 or theta.ndim != 1:
            raise ValueError("one state and one parameter vector required")
        value = self.rhs(state, theta, drive)
        _, neural_j, neural_p = self.base.local_derivatives(self.neural_state(state), theta[:3], drive)
        jacobian = np.zeros((state.size, state.size))
        parameters = np.zeros((state.size, 4))
        jacobian[np.ix_(self.neural_indices, self.neural_indices)] = neural_j
        parameters[self.neural_indices, :3] = neural_p
        detail = self.wire_details(state, theta)
        gain, eta, _, ratio = theta
        x = np.arange(0, state.size, 4)
        z, w = x + 2, x + 3
        dz, de = detail["received_z"], detail["received_e"]
        difference = detail["received"] - state[3::4]
        jacobian[np.ix_(x, z)] += gain * ratio * self.graph * dz[None, :] / 2
        jacobian[np.ix_(x, w)] += gain * (1 - ratio) * self.graph / 2
        parameters[x, 0] += self.graph @ detail["decoded"]
        parameters[x, 2] += gain * ratio * (self.graph @ de) / 2
        parameters[x, 3] += gain * (self.graph @ difference) / 2
        jacobian[w, z] = eta * ratio * dz
        jacobian[w, w] = -eta * ratio
        parameters[w, 1] = ratio * difference
        parameters[w, 2] = eta * ratio * de
        parameters[w, 3] = eta * difference
        if not np.isfinite(jacobian).all() or not np.isfinite(parameters).all():
            raise ValueError("nonfinite complete derivative")
        return value, jacobian, parameters

    def noise_derivative(self, state, theta):
        state, theta = self.validate(state, theta)
        if state.ndim != 1 or theta.ndim != 1:
            raise ValueError("one state and one parameter vector required")
        detail = self.wire_details(state, theta)
        gain, eta, _, ratio = theta
        derivative = np.zeros((state.size, self.cells))
        derivative[0::4] = gain * ratio * self.graph * detail["received_noise"][None, :] / 2
        derivative[3::4] = np.diag(eta * ratio * detail["received_noise"])
        return derivative


def source_manifest():
    return {"smooth_receiver_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "clean_causal_sha256": CAUSAL_SHA, **causal_network.source_manifest()}
