"""Local two-output control with native He-Xiong prices and an endogenous wall."""
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
from scipy.optimize import brentq, root
from scipy.special import ndtr

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "theory"))
from he_xiong_reference import Parameters, RolloverCell


def prices(cell, x):
    # An immediate liquidation below the wall returns alpha*V/m to the bond.
    debt = cell.bond(x) if x >= 0 else cell.recovery_value*np.exp(x)
    return np.array([cell.equity(x) / cell.boundary,
                     (cell.amortized + cell.terminal - debt) / cell.face])


def smooth_contract(alpha, premium=0.08):
    params = replace(Parameters(), premium=premium, recovery=alpha)
    base = RolloverCell(params)
    j0 = base._weighted_transform(0)
    jq = base._weighted_transform(base.q)
    denominator = params.dividend / (base.pos - 1) + alpha * jq / params.maturity
    k = np.exp(-base.q * params.maturity)

    def boundary_weight(coupon, principal):
        a = coupon / (params.maturity * base.q)
        h = (principal / params.maturity - a) * k
        overhead = (1 - params.tax) * coupon + principal / params.maturity
        return ((overhead - a - h) / base.pos + h*j0 + a*jq) / denominator

    def hitting_slope(rate):
        result = 0.0
        for exponent, center in base._terms(rate, params.maturity):
            z = center / base.width
            result += exponent * ndtr(z) - np.exp(-z*z/2) / (np.sqrt(2*np.pi)*base.width)
        return result

    f, g = hitting_slope(0), hitting_slope(base.q)
    matrix = [[boundary_weight(1, 0), boundary_weight(0, 1)],
              [(k*f-g)/base.q, -k*f]]
    coupon, principal = np.linalg.solve(matrix, [1, alpha*(1-g)])
    if min(coupon, principal) <= 0:
        raise ValueError("Strictly positive smooth contract unavailable")
    cell = RolloverCell(replace(params, annual_coupon=float(coupon), aggregate_face=float(principal)))
    if cell.recovery_value >= min(cell.face, cell.amortized):
        raise ValueError("The sufficient positive loss condition fails")
    slope = -cell.terminal*f + (cell.recovery_value-cell.amortized)*g
    errors = [abs(cell.boundary-1), abs(slope-cell.recovery_value), abs(cell.equity(0))]
    if max(errors)>1e-10:
        raise ArithmeticError("Wall conditions failed")
    return cell, max(errors)


def derivatives(fn, z, step):
    return np.column_stack([(fn(z + axis*step)-fn(z-axis*step))/(2*step) for axis in np.eye(2)])


def run():
    original = RolloverCell()
    starting = prices(original, .30)
    target = starting + [0.12, 0]
    jq = original._weighted_transform(original.q)
    div = original.params.dividend/(original.pos-1)
    numerator = original.boundary*div + jq*original.recovery_value

    def recover(x):
        m = original.params.maturity
        f, g = original.passage(x,m), original.passage(x,m,original.q)
        recovery_value = original.amortized + (original.terminal*f-target[1]*original.face)/g
        boundary = (numerator-jq*recovery_value)/div
        return RolloverCell(replace(original.params, recovery=m*recovery_value/boundary))

    x = brentq(lambda s: prices(recover(s), s)[0]-target[0], .3,.35,xtol=1e-14)
    cell = recover(x)
    result = dict(single_smooth=dict(start=starting.tolist(), target=target.tolist(), margin=x,
                  alpha=cell.params.recovery, wall=cell.boundary, old_wall=original.boundary,
                  observed=prices(cell,x).tolist(), linf_error=float(max(abs(prices(cell,x)-target)))))
    def native(z):
        margin, alpha = z
        return prices(smooth_contract(alpha)[0], margin)

    z0 = np.array([.30,.60])
    center = native(z0)
    jac = derivatives(native,z0,1e-5)
    svals = np.linalg.svd(jac,compute_uv=False)
    base_cell, smooth_err = smooth_contract(z0[1])
    if np.linalg.det(jac)==0:
        raise ArithmeticError("Singular local input-output map")
    local=[]
    for changes in ([.001,0],[0,.001],[.001,-.001],[-.001,-.001]):
        targets = center+changes
        fit = root(lambda z: native(z)-targets,z0,jac=lambda z:derivatives(native,z,1e-5),tol=1e-10)
        learned, err = smooth_contract(fit.x[1])
        residual = max(abs(prices(learned, fit.x[0])-targets))
        if not fit.success or residual>1e-10:
            raise ArithmeticError("Local inversion failed")
        local.append(dict(changes=changes,margin_alpha=fit.x.tolist(),coupon=learned.params.annual_coupon,
                          principal=learned.params.aggregate_face,pasting_error=err,linf_error=residual))
    scan=[]
    for alpha in np.linspace(.3,.85,23):
        for margin in np.linspace(.025,.9,36):
            try:
                matrix=derivatives(native,np.array([margin,alpha]),1e-5)
            except ValueError:
                continue
            sv=np.linalg.svd(matrix,compute_uv=False)
            scan.append([float(sv[-1]),float(sv[0]/sv[-1]),float(margin),float(alpha)])
    result['dual_smooth']=dict(center_margin_alpha=z0.tolist(),center_prices=center.tolist(),
         coupon=base_cell.params.annual_coupon,principal=base_cell.params.aggregate_face,
         jacobian=jac.tolist(),determinant=float(np.linalg.det(jac)),singular_values=svals.tolist(),
         determinant_steps={str(h):float(np.linalg.det(derivatives(native,z0,h))) for h in [1e-3,1e-4,1e-5,1e-6]},
         center_pasting_error=smooth_err,
         boundary_normalized_loss_right_slope=float((prices(base_cell,1e-6)[1]-prices(base_cell,0.)[1])/1e-6),
         boundary_normalized_loss_left_slope=float((prices(base_cell,0.)[1]-prices(base_cell,-1e-6)[1])/1e-6),
         boundary_normalized_loss_exact_slope=-base_cell.recovery_value/base_cell.face,
         local_edits=local,grid_n=len(scan),
         minimum_singular_example=min(scan),maximum_condition_example=max(scan,key=lambda item:item[1]))
    return result

if __name__=='__main__':
    print(json.dumps(run(), allow_nan=False, indent=2))

