"""First-order CPU float64 BP through a stationary HX boundary controller."""
from functools import lru_cache
import math

import numpy as np
from scipy.optimize import brentq
from scipy.special import expit
import torch
from torch import nn
from torch.autograd.function import once_differentiable

from hx_exact_reference import Parameters
from hx_cost_boundary.cost_boundary import FrozenCostCell


class BoundaryNetworkDomainError(ValueError):
    """The declared stationary/numerical/autograd domain was not met."""


class FeedbackBlock:
    def __init__(self, name, cell, *, observation, window_fraction, gain_budget, initial_raw):
        self.name = name
        self.cell = cell
        self.x = float(observation)
        self.c_min = -float(window_fraction)*cell.span
        self.c_max = float(window_fraction)*cell.span
        self.gain_budget = float(gain_budget)
        if not (0 < window_fraction < 1 and 0 < gain_budget < 1
                and math.isfinite(self.x) and self.c_max < self.x <= 1):
            raise BoundaryNetworkDomainError("Require a strict local window and active fixed observation")
        self.k_low = cell.curve(self.c_max)["stationary_cost"]
        self.k_high = cell.curve(self.c_min)["stationary_cost"]
        self.delta_k = self.k_high-self.k_low
        self.kappa_lip = self.delta_k/4
        self.q_min = cell.boundary*(cell.gamma+1)*math.exp(self.c_min)
        self.rho_min = -math.expm1(-cell.r*cell.tau-cell.gamma*(cell.a-self.c_max))
        self.n_max = math.exp(-cell.gamma*(self.x-self.c_max))/self.rho_min
        self.m_n = cell.gamma**2*self.n_max/(self.rho_min**2*self.q_min)
        self.e_x = cell.extension(self.x)[0]
        bound_values = (self.k_low, self.k_high, self.delta_k, self.kappa_lip,
                        self.q_min, self.rho_min, self.n_max, self.m_n)
        if not all(math.isfinite(v) for v in bound_values) or min(bound_values) <= 0:
            raise BoundaryNetworkDomainError("Positive finite bound constants required")
        weights = np.exp(np.array([0., *initial_raw], dtype=float))
        weights /= weights.sum()
        self.initial_g_e = self.gain_budget*weights[1]/(self.kappa_lip*self.n_max)
        self.initial_g_n = self.gain_budget*weights[2]/(self.kappa_lip*self.m_n)
        at_zero = self.family(0.0)
        p = (at_zero["cost"]-self.k_low)/self.delta_k
        self.center = (math.log(p)-math.log1p(-p)-self.initial_g_e*at_zero["value"]
                       +self.initial_g_n*at_zero["risk"])
        if not all(math.isfinite(v) for v in
                   (self.initial_g_e, self.initial_g_n, self.center)):
            raise BoundaryNetworkDomainError("Finite initial gains and centering logit required")
        self.traces = []
        self.failed_solve_attempts = []

    def family(self, c):
        row = self.cell.curve(c)
        hit = math.exp(-self.cell.gamma*(self.x-c))
        risk = hit/row["rho"]
        value = math.fsum((self.e_x, row["equity_x"]*hit/self.cell.gamma))
        dc_dk = -self.cell.gamma/(row["rho"]*row["q_derivative"])
        risk_k = -self.cell.gamma**2*risk/(row["rho"]**2*row["q_derivative"])
        return {
            "threshold": c, "cost": row["stationary_cost"],
            "value": value, "risk": risk, "risk_cost_derivative": risk_k,
            "dc_dcost": dc_dk, "q_derivative": row["q_derivative"], "rho": row["rho"],
        }

    def bounds(self):
        return {
            "name": self.name, "observation": self.x,
            "c_min": self.c_min, "c_max": self.c_max,
            "minimum_active_gap": self.x-self.c_max,
            "k_low": self.k_low, "k_high": self.k_high, "delta_k": self.delta_k,
            "kappa_lip": self.kappa_lip, "q_min": self.q_min,
            "rho_min": self.rho_min, "n_max": self.n_max, "m_n": self.m_n,
            "gain_budget": self.gain_budget, "center": self.center,
            "initial_g_e": self.initial_g_e, "initial_g_n": self.initial_g_n,
            "financial_boundary": self.cell.boundary,
        }

    def solve(self, z, g_e, g_n, *, disable_feedback=False):
        return dict(self._cached_solve(float(z), float(g_e), float(g_n),
                                       bool(disable_feedback)))

    @lru_cache(maxsize=8192)
    def _cached_solve(self, z, g_e, g_n, disable_feedback):
        if not all(math.isfinite(v) for v in (z, g_e, g_n)) or min(g_e, g_n) < 0:
            raise BoundaryNetworkDomainError("Finite logit and nonnegative gains required")
        q_bound = self.kappa_lip*(g_e*self.n_max+g_n*self.m_n)
        if q_bound > self.gain_budget+1e-12:
            raise BoundaryNetworkDomainError("Feedback gains exceed the contraction budget")

        def evaluate(c):
            row = self.family(c)
            argument = z if disable_feedback else z+g_e*row["value"]-g_n*row["risk"]
            if not math.isfinite(argument) or abs(argument) > 30:
                raise BoundaryNetworkDomainError("Sigmoid argument outside numerical non-saturation domain")
            probability = float(expit(argument))
            mapped = self.k_low+self.delta_k*probability
            derivative = self.delta_k*probability*(1-probability)
            return row, argument, mapped, derivative

        def residual_at(c):
            point = evaluate(c)
            return point[0]["cost"]-point[2]

        try:
            root, info = brentq(residual_at,
                               self.c_min, self.c_max, xtol=5e-15,
                               rtol=4*np.finfo(float).eps, maxiter=100,
                               full_output=True, disp=False)
        except BoundaryNetworkDomainError:
            # Declared numerical-domain refusals are recorded by the caller.
            raise
        except Exception as exc:
            self.failed_solve_attempts.append({
                "block": self.name, "stage": "root_solver",
                "z": z, "g_e": g_e, "g_n": g_n,
                "disable_feedback": disable_feedback,
                "exception_type": type(exc).__name__, "message": str(exc),
            })
            raise
        row, argument, mapped, kappa_prime = evaluate(root)
        g_k = (0.0 if disable_feedback else
               kappa_prime*(-g_e*row["risk"]-g_n*row["risk_cost_derivative"]))
        denominator = 1-g_k
        residual = abs(row["cost"]-mapped)/(1+abs(row["cost"]))
        if not (info.converged and self.c_min < root < self.c_max
                and self.k_low < row["cost"] < self.k_high
                and self.x-root >= self.x-self.c_max
                and row["q_derivative"] >= self.q_min*(1-1e-10)
                and abs(g_k) <= q_bound+1e-10
                and denominator >= 1-q_bound-1e-10
                and residual <= 1e-10):
            self.failed_solve_attempts.append({
                **row, "block": self.name, "stage": "post_root_invariants",
                "z": z, "g_e": g_e, "g_n": g_n,
                "argument": argument, "mapped_cost": mapped, "g_k": g_k,
                "q_bound": q_bound, "implicit_denominator": denominator,
                "feedback_residual_normalized": residual,
                "disable_feedback": disable_feedback,
                "converged": info.converged, "iterations": info.iterations,
            })
            raise BoundaryNetworkDomainError("Feedback solve or bound/residual check failed")
        message_k = math.exp(root)/self.cell.span*row["dc_dcost"]
        no_denominator = message_k*kappa_prime
        message_z = no_denominator/denominator
        message_ge = 0.0 if disable_feedback else message_z*row["value"]
        message_gn = 0.0 if disable_feedback else -message_z*row["risk"]
        result = {
            **row, "block": self.name, "z": z, "g_e": g_e, "g_n": g_n,
            "argument": argument, "mapped_cost": mapped, "kappa_prime": kappa_prime,
            "g_k": g_k, "implicit_denominator": denominator,
            "q_bound": q_bound, "feedback_residual_normalized": residual,
            "active_gap": self.x-root, "disable_feedback": disable_feedback,
            "physical_boundary": self.cell.boundary*math.exp(root),
            "message": math.expm1(root)/self.cell.span,
            "message_z": message_z, "message_ge": message_ge, "message_gn": message_gn,
            "wrong_message_z_omitting_denominator": no_denominator,
            "iterations": info.iterations, "function_calls": info.function_calls,
        }
        self.traces.append(dict(result))
        return result


class BoundaryFunction(torch.autograd.Function):
    @staticmethod
    def forward(ctx, z, g_e, g_n, block, omit_denominator, disable_feedback):
        for name, value in (("z", z), ("g_E", g_e), ("g_N", g_n)):
            if value.device.type != "cpu" or value.dtype != torch.float64:
                raise BoundaryNetworkDomainError(name+" must be a CPU float64 tensor")
            if not bool(torch.isfinite(value).all()):
                raise BoundaryNetworkDomainError(name+" must be finite")
        if g_e.ndim != 0 or g_n.ndim != 0:
            raise BoundaryNetworkDomainError("Each gain is a scalar shared across the batch")
        ge, gn = float(g_e.detach()), float(g_n.detach())
        rows = [block.solve(v, ge, gn, disable_feedback=disable_feedback)
                for v in z.detach().numpy().reshape(-1)]
        values = np.array([r["message"] for r in rows]).reshape(tuple(z.shape))
        if omit_denominator:
            dz = np.array([r["wrong_message_z_omitting_denominator"] for r in rows])
            de = np.array([0. if disable_feedback else
                           r["wrong_message_z_omitting_denominator"]*r["value"] for r in rows])
            dn = np.array([0. if disable_feedback else
                           -r["wrong_message_z_omitting_denominator"]*r["risk"] for r in rows])
        else:
            dz = np.array([r["message_z"] for r in rows])
            de = np.array([r["message_ge"] for r in rows])
            dn = np.array([r["message_gn"] for r in rows])
        derivatives = [torch.tensor(v.reshape(tuple(z.shape)), dtype=torch.float64)
                       for v in (dz, de, dn)]
        ctx.save_for_backward(*derivatives)
        return torch.tensor(values, dtype=torch.float64)

    @staticmethod
    @once_differentiable
    def backward(ctx, grad_output):
        dz, de, dn = ctx.saved_tensors
        return grad_output*dz, (grad_output*de).sum(), (grad_output*dn).sum(), None, None, None


def boundary_message(z, g_e, g_n, block, *, omit_denominator=False, disable_feedback=False):
    return BoundaryFunction.apply(z, g_e, g_n, block, omit_denominator, disable_feedback)


def build_blocks(roster):
    blocks = []
    for specification in roster["cells"]:
        p = Parameters(**roster["base_parameters"], maturity=specification["maturity"],
                       liquidity=specification["liquidity"])
        cell = FrozenCostCell(p, reset_gap=specification["reset_gap"],
                              delay=specification["delay"], span=specification["span"])
        blocks.append(FeedbackBlock(
            specification["name"], cell, observation=specification["x"],
            window_fraction=roster["window_span_fraction"],
            gain_budget=roster["gain_budget"], initial_raw=roster["initial_raw_gains"],
        ))
    return blocks


class BoundaryNetwork(nn.Module):
    def __init__(self, blocks, roster):
        super().__init__()
        if len(blocks) != 4:
            raise ValueError("Exactly four cells form the registered two-layer network")
        self.blocks = blocks
        self.input_layer = nn.Linear(2, 2, dtype=torch.float64, device="cpu")
        self.hidden_layer = nn.Linear(2, 2, dtype=torch.float64, device="cpu")
        self.readout = nn.Linear(2, 2, dtype=torch.float64, device="cpu")
        self.gain_logits = nn.Parameter(torch.tensor(
            [roster["initial_raw_gains"] for _ in range(4)], dtype=torch.float64))
        affine = roster["affine"]
        with torch.no_grad():
            for layer, key in ((self.input_layer, "input_weight"),
                               (self.hidden_layer, "hidden_weight"),
                               (self.readout, "readout_weight")):
                layer.weight.copy_(torch.tensor(affine[key], dtype=torch.float64))
            self.input_layer.bias.copy_(torch.tensor(
                [blocks[i].center+affine["input_bias_offsets"][i] for i in range(2)],
                dtype=torch.float64))
            self.hidden_layer.bias.copy_(torch.tensor(
                [blocks[i+2].center+affine["hidden_bias_offsets"][i] for i in range(2)],
                dtype=torch.float64))
            self.readout.bias.copy_(torch.tensor(affine["readout_bias"], dtype=torch.float64))

    def gains(self, index):
        raw = self.gain_logits[index]
        probabilities = torch.softmax(torch.cat((raw.new_zeros(1), raw)), dim=0)
        block = self.blocks[index]
        g_e = block.gain_budget*probabilities[1]/(block.kappa_lip*block.n_max)
        g_n = block.gain_budget*probabilities[2]/(block.kappa_lip*block.m_n)
        return g_e, g_n

    def layer_messages(self, logits, first, omit_denominator, disable_feedback):
        values = []
        for offset in range(2):
            index = first+offset
            g_e, g_n = self.gains(index)
            values.append(boundary_message(
                logits[..., offset], g_e, g_n, self.blocks[index],
                omit_denominator=omit_denominator, disable_feedback=disable_feedback))
        return torch.stack(values, dim=-1)

    def forward(self, inputs, *, omit_denominator=False, disable_feedback=False):
        if inputs.device.type != "cpu" or inputs.dtype != torch.float64:
            raise BoundaryNetworkDomainError("Network inputs must be CPU float64")
        if inputs.ndim != 2 or inputs.shape[-1] != 2 or not bool(torch.isfinite(inputs).all()):
            raise BoundaryNetworkDomainError("Finite batch-by-two input required")
        first = self.layer_messages(self.input_layer(inputs), 0, omit_denominator, disable_feedback)
        second = self.layer_messages(self.hidden_layer(first), 2, omit_denominator, disable_feedback)
        return self.readout(second)

