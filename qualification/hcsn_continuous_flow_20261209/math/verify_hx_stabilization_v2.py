#!/usr/bin/env python3
"""Separate v2: smooth price splice and its complete log-margin derivative.

The original/v1 files and results remain untouched. Validates exact historical
finite-maturity sources against the original 80-digit resolvent, including
transition values, transition derivatives and cross-transition differences.
No full price derivative with respect to physical parameters is implemented.
"""
import difflib
import json
from pathlib import Path

import mpmath as mp
import numpy as np

from verify_hx_stabilization import MPCell, load

ROOT=Path(__file__).resolve().parent
mp.mp.dps=80

METHODS='''    def _passage_margin_derivative(self, margin, horizon, discount):
        """Derivative of the same finite-horizon discounted hitting transform."""
        width = self.params.volatility * sqrt(horizon)
        terms = []
        for power, center in self._terms(discount, horizon):
            point = (center - margin) / width
            value = exp(power * margin + log_ndtr(point))
            density = exp(power * margin - point * point / 2) / sqrt(2 * pi)
            terms.append(power * value - density / width)
        return fsum(terms)

    def _equity_local_quadrature(self, x, derivative):
        """Eight-node local Volterra rule; derivative of that numerical rule.

        Differentiating the mapped quadrature propagates its moving nodes,
        the integration scale, the kernel and the cash source. This keeps
        value and x-gradient on the same finite-dimensional numerical map.
        """
        nodes = (
            (-0.9602898564975363, 0.1012285362903763),
            (-0.7966664774136267, 0.2223810344533745),
            (-0.5255324099163290, 0.3137066458778873),
            (-0.1834346424956498, 0.3626837833783620),
            ( 0.1834346424956498, 0.3626837833783620),
            ( 0.5255324099163290, 0.3137066458778873),
            ( 0.7966664774136267, 0.2223810344533745),
            ( 0.9602898564975363, 0.1012285362903763),
        )
        boundary_cash = (
            self.params.dividend * self.boundary
            + self.recovery_value - self.overhead
        )
        terms = []
        for node, weight in nodes:
            fraction = 0.5 * (1.0 + node)
            y, distance = x * fraction, x * (1.0 - fraction)
            cash = (
                boundary_cash
                + self.params.dividend * self.boundary * expm1(y)
                + self.terminal * (1.0 - self.passage(y, self.params.maturity))
                + (self.recovery_value - self.amortized)
                * (self.passage(y, self.params.maturity, self.q) - 1.0)
            )
            kernel = -exp(self.neg * distance) * expm1((self.pos - self.neg) * distance)
            if derivative:
                kernel_x = (
                    self.neg * exp(self.neg * distance)
                    - self.pos * exp(self.pos * distance)
                )
                cash_x = (
                    self.params.dividend * self.boundary * exp(y)
                    - self.terminal * self._passage_margin_derivative(y, self.params.maturity, 0.0)
                    + (self.recovery_value - self.amortized)
                    * self._passage_margin_derivative(y, self.params.maturity, self.q)
                )
                terms.append(weight * (
                    (kernel + x * (1.0 - fraction) * kernel_x) * cash
                    + x * fraction * kernel * cash_x
                ))
            else:
                terms.append(weight * x * kernel * cash)
        return 0.5 * fsum(terms) / self.scale

    def _equity_resolvent(self, x, derivative):
        """Smooth splice; no negative-value clipping or parameter changes."""
        if x <= 0:
            return 0.0
        cutoff = 1.0 / (50.0 + 10.0 / self.width + 10.0 * (self.pos - self.neg))
        lower = 0.5 * cutoff
        if x <= lower:
            return self._equity_local_quadrature(x, derivative)
        if x >= cutoff:
            return self._equity_closed_resolvent(x, derivative)
        fraction = (x - lower) / (cutoff - lower)
        weight = fraction**3 * (10.0 + fraction * (-15.0 + 6.0 * fraction))
        local_value = self._equity_local_quadrature(x, False)
        closed_value = self._equity_closed_resolvent(x, False)
        if not derivative:
            return local_value + weight * (closed_value - local_value)
        local_gradient = self._equity_local_quadrature(x, True)
        closed_gradient = self._equity_closed_resolvent(x, True)
        weight_gradient = 30.0 * fraction**2 * (1.0 - fraction)**2 / (cutoff - lower)
        return (
            local_gradient + weight * (closed_gradient - local_gradient)
            + weight_gradient * (closed_value - local_value)
        )

'''


def patched_text_v2(original):
    marker="    def _equity_resolvent(self, x, derivative):\n"
    if original.count(marker)!=1:
        raise ValueError("Historical equity method must be unique")
    text=original.replace(marker,METHODS+"    def _equity_closed_resolvent(self, x, derivative):\n")
    imports="from math import exp, expm1, isfinite, pi, sqrt"
    if text.count(imports)!=1:
        raise ValueError("Historical math import must be unique")
    return text.replace(imports,imports+", fsum")


def qualify():
    sources={
        "he_xiong_reference":ROOT/"history/upstream_951e/qualification/hcsn_reset_identification_20261204/hx_reset_bridge/native_source/theory/he_xiong_reference.py",
        "native_contract":ROOT/"history/hcsn_boundary_mechanism_20261208/runtime/lineage/native_contract.py",
    }
    rows=[];transition=[];difference=[]
    pairs=((.02,0.),(.02,.2),(.2,.01),(1.,.01),(2.,.02),(10.,0.),(10.,.2))
    for label,path in sources.items():
        original=path.read_text()
        revised=patched_text_v2(original)
        target=ROOT/(label+"_stabilized_v2.py")
        target.write_text(revised)
        patch="".join(difflib.unified_diff(original.splitlines(True),revised.splitlines(True),
                                          fromfile="a/"+label+".py",tofile="b/"+label+".py"))
        (ROOT/(label+"_stabilization_v2.patch")).write_text(patch)
        baseline=load(label+"_v2_original",path)
        fixed=load(label+"_v2_fixed",target)
        for maturity,premium in pairs:
            p=baseline.Parameters(maturity=maturity,premium=premium)
            old=baseline.RolloverCell(p)
            new=fixed.RolloverCell(fixed.Parameters(**vars(p)))
            high=MPCell(p)
            cutoff=1/(50+10/new.width+10*(new.pos-new.neg))
            for x in (1e-14,1e-12,1e-10,1e-8,1e-6,1e-4,1e-3,1e-2):
                for derivative in (False,True):
                    ref=high.equity(x,derivative)
                    actual=new.equity_gradient(x) if derivative else new.equity(x)
                    rows.append({
                        "source":label,"maturity":maturity,"premium":premium,"x":x,
                        "derivative":derivative,"reference_80digit":mp.nstr(ref,70),
                        "value":actual,"relative_error":float(abs(mp.mpf(actual)-ref)/abs(ref)),
                        "absolute_error":float(abs(mp.mpf(actual)-ref)),
                    })
            for ratio in np.linspace(.45,1.05,25):
                x=cutoff*float(ratio)
                reference=high.equity(x)
                reference_d=high.equity(x,True)
                value,gradient=new.equity(x),new.equity_gradient(x)
                transition.append({
                    "source":label,"maturity":maturity,"premium":premium,
                    "cutoff":cutoff,"ratio":float(ratio),"x":x,
                    "value":value,"gradient":gradient,
                    "reference_80digit":mp.nstr(reference,70),
                    "reference_derivative_80digit":mp.nstr(reference_d,70),
                    "value_relative_error":float(abs(mp.mpf(value)-reference)/abs(reference)),
                    "gradient_relative_error":float(abs(mp.mpf(gradient)-reference_d)/abs(reference_d)),
                })
            for ratio in (.5,.75,1.0):
                x=cutoff*ratio
                gradient=new.equity_gradient(x)
                steps=[]
                for relative_step in (1e-3,1e-4,1e-5,1e-6,1e-7,1e-9):
                    step=cutoff*relative_step
                    fd=(new.equity(x+step)-new.equity(x-step))/(2*step)
                    steps.append({"step":step,"relative_step":relative_step,"finite_difference":fd,
                                  "gradient":gradient,"normalized_error":abs(fd-gradient)/(1+abs(gradient))})
                difference.append({
                    "source":label,"maturity":maturity,"premium":premium,
                    "cutoff":cutoff,"ratio":ratio,"steps":steps,
                })
    result={
        "version":"smooth-splice-v2",
        "precision_digits":80,
        "v1_untouched":True,
        "physical_parameter_price_derivatives_implemented":False,
        "local_derivative":"Exact derivative of the fixed mapped Gauss-Legendre numerical rule",
        "blend_derivative":"Includes w_prime*(closed-local)",
        "cutoff":"1/(50+10/width+10*(positive_root-negative_root))",
        "prices":rows,"transition":transition,"cross_blend_finite_differences":difference,
        "max_price_or_gradient_relative_error":max(v["relative_error"] for v in rows),
        "max_transition_price_relative_error":max(v["value_relative_error"] for v in transition),
        "max_transition_gradient_relative_error":max(v["gradient_relative_error"] for v in transition),
        "max_fixed_step_fd_normalized_error":max(
            step["normalized_error"] for row in difference for step in row["steps"] if step["relative_step"]==1e-4),
        "negative_reference_count":sum(mp.mpf(v["reference_80digit"])<0 for v in rows),
    }
    output=ROOT/"hx_stabilization_v2_results.json"
    output.write_text(json.dumps(result,indent=2)+"\n")
    assert result["max_price_or_gradient_relative_error"]<1e-8
    assert result["max_transition_price_relative_error"]<1e-8
    assert result["max_transition_gradient_relative_error"]<1e-8
    assert result["max_fixed_step_fd_normalized_error"]<1e-6
    assert all((row["value"]>0)==(mp.mpf(row["reference_80digit"])>0) for row in rows)
    print(json.dumps({k:v for k,v in result.items() if k not in ("prices","transition","cross_blend_finite_differences")},indent=2))


if __name__=="__main__":
    qualify()
