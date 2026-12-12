"""Simultaneous boundary-only coupling of same-generator QVI value contracts.

This module holds current physical active/age laws fixed. It solves a vector
algebraic control equation and its adjoint. It does not advance a moving-wall
population law or claim globally optimal policies for a coupled network.
"""
from dataclasses import dataclass, replace
from pathlib import Path
import hashlib
import importlib.util
import json
import sys

import numpy as np
from scipy.special import expit


HERE = Path(__file__).resolve().parent


def _load(name, local):
    spec = importlib.util.spec_from_file_location(name, HERE/local)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


for item in json.loads((HERE/"UPSTREAM_MANIFEST.json").read_text())["files"]:
    if hashlib.sha256((HERE/item["local_path"]).read_bytes()).hexdigest() != item["sha256"]:
        raise RuntimeError("Changed pinned upstream: "+item["local_path"])
QVI = _load("_coupled_boundary_qvi", "upstream/qvi.py")
RISK = _load("_coupled_boundary_risk", "upstream/risk.py")


@dataclass(frozen=True)
class Cell:
    contract: object
    active_positions: np.ndarray
    refractory_remaining: np.ndarray
    control_limit: float = 5.
    minimum_cost: float = .05


class Layer:
    def __init__(self, cells):
        self.cells = tuple(cells)
        if not self.cells:
            raise ValueError("At least one cell is required")
        bounds, boundary_bounds, limits, sizes = [], [], [], []
        for cell in self.cells:
            p = cell.contract
            positions = np.asarray(cell.active_positions, dtype=float)
            ages = np.asarray(cell.refractory_remaining, dtype=float)
            if (p.delay <= 0 or not np.isfinite([cell.control_limit,cell.minimum_cost]).all()
                    or min(cell.control_limit,cell.minimum_cost) <= 0):
                raise ValueError("This layer requires positive refractory delay, cost floor and limit")
            if (positions.ndim != 1 or ages.ndim != 1 or len(positions) == 0
                    or not np.isfinite(positions).all() or not np.isfinite(ages).all()
                    or np.any(ages < 0) or np.any(ages > p.delay)):
                raise ValueError("Invalid fixed physical active/age support")
            base = QVI.Solution(p)
            missing = -np.expm1(-p.discount*p.delay)
            slope = expit(cell.control_limit)
            h_c = 1/missing
            h_r = base.kappa*p.discount/(2*p.reward_slope*missing**3)
            bounds.append(slope*np.array([h_c,h_r]))
            boundary_bounds.append(slope*p.discount/(p.reward_slope*missing))
            limits.append(cell.control_limit)
            sizes.append(len(positions)+len(ages))
        self.value_control_bounds = np.asarray(bounds)
        self.boundary_control_bounds = np.asarray(boundary_bounds)
        self.limits = np.asarray(limits)
        self.state_sizes = tuple(sizes)
        self.count = len(cells)

    def laws(self, laws):
        if len(laws) != self.count:
            raise ValueError("One complete current law is required per cell")
        out = []
        for size, law in zip(self.state_sizes, laws):
            law = np.asarray(law, dtype=float)
            if (law.shape != (size,) or not np.isfinite(law).all()
                    or np.min(law) < 0 or abs(law.sum()-1) > 2e-13):
                raise ValueError("Each active/age law must be finite, nonnegative and unit mass")
            out.append(law)
        return tuple(out)

    def domain(self, gains, links):
        gains, links = np.asarray(gains,dtype=float), np.asarray(links,dtype=float)
        if (gains.shape != (self.count,2) or links.shape != (self.count,self.count)
                or not np.isfinite(gains).all() or not np.isfinite(links).all()):
            raise ValueError("Invalid gain or boundary-link matrix")
        local = np.sum(np.abs(gains)*self.value_control_bounds, axis=1)
        A = np.diag(local)+np.abs(links)*self.boundary_control_bounds[None,:]
        try:
            weight = np.linalg.solve(np.eye(self.count)-A, np.ones(self.count))
        except np.linalg.LinAlgError as error:
            raise ValueError("No resolved positive weighted contraction domain") from error
        if not np.isfinite(weight).all() or np.min(weight) <= 0:
            raise ValueError("No positive weights for the supplied Lipschitz matrix")
        contraction = float(np.max((A@weight)/weight))
        if not contraction < 1-1e-10:
            raise ValueError("Global weighted contraction margin is not resolved")
        return {"gains": gains, "links": links, "lipschitz_matrix": A,
                "weight": weight, "contraction": contraction,
                "unweighted_row_bound": float(np.max(A.sum(axis=1))),
                "spectral_radius_diagnostic": float(np.max(np.abs(np.linalg.eigvals(A))))}

    def local(self, index, control, minimum_cost=None):
        cell = self.cells[index]
        floor = cell.minimum_cost if minimum_cost is None else float(minimum_cost)
        if not np.isfinite([control,floor]).all() or abs(control) > cell.control_limit or floor <= 0:
            raise ValueError("Invalid local control/cost domain")
        cost = floor+float(np.logaddexp(0.,control))
        solution = QVI.Solution(replace(cell.contract,reset_cost=cost))
        p = solution.contract
        risk = RISK.SmoothRisk(RISK.Contract(drift=p.drift,volatility=p.volatility,
                                           discount=p.discount,boundary=solution.boundary,
                                           reset_level=p.reset_level,delay=p.delay))
        x = np.asarray(cell.active_positions)
        remaining = np.asarray(cell.refractory_remaining)
        q_active, r_active = solution.evaluate(x), risk.evaluate(x)
        q_reset, r_reset = solution.evaluate(p.reset_level), risk.evaluate(p.reset_level)
        wait = np.exp(-p.discount*remaining)
        jb = 1/solution.renewal_denominator
        call = np.r_[q_active["continuation_advantage"], wait*q_reset["value"]-solution.intervention_value]
        smooth_risk = np.r_[r_active["risk_plus_events"], wait*r_reset["risk_plus_events"]]
        call_c = np.r_[jb-q_active["discounted_events"], jb-wait*q_reset["discounted_events"]]
        risk_c = np.r_[r_active["derivatives"]["boundary"], wait*r_reset["derivatives"]["boundary"]]*solution.boundary_cost_derivative
        fields = np.column_stack((call,smooth_risk))
        field_c = np.column_stack((call_c,risk_c))
        cost_u = float(expit(control))
        if not np.isfinite(fields).all() or not np.isfinite(field_c).all() or fields.min() < -1e-11:
            raise ArithmeticError("Local QVI fields left the declared nonnegative finite domain")
        return {"fields": fields, "field_cost_derivatives": field_c,
                "field_control_derivatives": cost_u*field_c,
                "boundary": solution.boundary,
                "boundary_cost_derivative": solution.boundary_cost_derivative,
                "boundary_control_derivative": cost_u*solution.boundary_cost_derivative,
                "cost": cost, "regime": solution.regime}

    def solve(self, drive, laws, gains, links, minimum_costs=None):
        drive = np.asarray(drive,dtype=float)
        if drive.shape != (self.count,) or not np.isfinite(drive).all():
            raise ValueError("One finite external drive is required per cell")
        laws = self.laws(laws)
        domain = self.domain(gains,links)
        gains, links = domain["gains"], domain["links"]
        floors = (np.array([c.minimum_cost for c in self.cells]) if minimum_costs is None
                  else np.asarray(minimum_costs,dtype=float))
        if floors.shape != (self.count,) or not np.isfinite(floors).all() or np.min(floors) <= 0:
            raise ValueError("Positive finite cost floors are required")
        control = self.limits*np.tanh(drive/self.limits)
        evaluations = 0

        def compute(u):
            nonlocal evaluations
            evaluations += 1
            local = [self.local(i,float(u[i]),floors[i]) for i in range(self.count)]
            values = np.stack([law@v["fields"] for law,v in zip(laws,local)])
            boundary = np.array([v["boundary"] for v in local])
            argument = drive+np.sum(gains*values,axis=1)+links@boundary
            phi = self.limits*np.tanh(argument/self.limits)
            return local,values,boundary,phi

        for _ in range(1000):
            local,values,boundary,phi = compute(control)
            residual = control-phi
            bound = float(np.max(np.abs(residual)/domain["weight"])/(1-domain["contraction"]))
            if bound <= 2e-13:
                break
            control = phi
        else:
            raise ArithmeticError("Contraction iteration exhausted its numerical budget")
        s = 1-(phi/self.limits)**2
        value_u = np.stack([law@v["field_control_derivatives"] for law,v in zip(laws,local)])
        value_c = np.stack([law@v["field_cost_derivatives"] for law,v in zip(laws,local)])
        boundary_u = np.array([v["boundary_control_derivative"] for v in local])
        boundary_c = np.array([v["boundary_cost_derivative"] for v in local])
        J = s[:,None]*(np.diag(np.sum(gains*value_u,axis=1))+links*boundary_u[None,:])
        weighted_jacobian = float(np.max(np.abs(J)@domain["weight"]/domain["weight"]))
        if weighted_jacobian > domain["contraction"]+1e-11:
            raise ArithmeticError("Computed Jacobian exceeds the analytic global bound")
        return {"control": control, "boundary": boundary, "observables": values,
                "local": local, "value_control_derivatives": value_u,
                "value_cost_derivatives": value_c,
                "boundary_control_derivative": boundary_u,
                "boundary_cost_derivative": boundary_c,
                "saturation_derivative": s, "fixed_point_jacobian": J,
                "implicit_matrix": np.eye(self.count)-J,
                "weighted_control_error_bound": bound, "residual": residual,
                "iterations": evaluations, "laws": laws, "domain": domain}

    def adjoint(self, result, control_cotangent=None, boundary_cotangent=None, value_cotangent=None):
        n = self.count
        cu = np.zeros(n) if control_cotangent is None else np.asarray(control_cotangent,dtype=float)
        cb = np.zeros(n) if boundary_cotangent is None else np.asarray(boundary_cotangent,dtype=float)
        cv = np.zeros((n,2)) if value_cotangent is None else np.asarray(value_cotangent,dtype=float)
        if cu.shape != (n,) or cb.shape != (n,) or cv.shape != (n,2) or not all(np.isfinite(v).all() for v in (cu,cb,cv)):
            raise ValueError("Invalid output cotangents")
        seed = cu+cb*result["boundary_control_derivative"]+np.sum(cv*result["value_control_derivatives"],axis=1)
        lam = np.linalg.solve(result["implicit_matrix"].T,seed)
        p = lam*result["saturation_derivative"]
        gains, links = result["domain"]["gains"], result["domain"]["links"]
        gain_bar = p[:,None]*result["observables"]
        link_bar = p[:,None]*result["boundary"][None,:]
        law_bar = [local["fields"]@(p[i]*gains[i]+cv[i]) for i,local in enumerate(result["local"])]
        floor_bar = (p*np.sum(gains*result["value_cost_derivatives"],axis=1)
                     +result["boundary_cost_derivative"]*(links.T@p+cb)
                     +np.sum(cv*result["value_cost_derivatives"],axis=1))
        return {"drive": p, "gains": gain_bar, "links": link_bar,
                "laws": law_bar, "minimum_costs": floor_bar,
                "implicit_adjoint": lam}
