#!/usr/bin/env python3
"""Independent 80-digit qualification under the prewritten v3 protocol."""
from dataclasses import replace
import hashlib
import json
import math
from pathlib import Path
import time

import mpmath as mp

from hx_exact_reference import Parameters
from hx_price_gradient_v3 import NAMES, PriceProgram, equity_with_gradient
from verify_hx_stabilization import MPCell,load

ROOT=Path(__file__).resolve().parent
mp.mp.dps=80
MAPPING={"r":"rate","delta":"dividend","sigma":"volatility","coupon":"annual_coupon",
         "principal":"aggregate_face","maturity":"maturity","recovery":"recovery",
         "tax":"tax","liquidity":"premium"}


def qualify():
    began=time.monotonic()
    source=ROOT/"history/upstream_951e/qualification/hcsn_reset_identification_20261204/hx_reset_bridge/native_source/theory/he_xiong_reference.py"
    old=load("v3_original_high_precision_parameters",source)
    rows=[]
    chain=[]
    parameters=Parameters(r=.08,delta=.02,sigma=.23,coupon=6.39,principal=61.68,
                          maturity=1.,recovery=.6,tax=.27,liquidity=.01)
    pairs=((.02,.01),(.2,.01),(1.,.01),(2.,.02),(10.,.01),(.02,.2))
    for maturity,liquidity in pairs:
        params=replace(parameters,maturity=maturity,liquidity=liquidity)
        old_params=old.Parameters(**{MAPPING[k]:getattr(params,k) for k in NAMES})
        baseline=PriceProgram(params)
        cutoff=baseline.cutoff.value
        cases=[("fixed_log_margin",x,False) for x in (1e-8,1e-5,.75*cutoff,.02,.1,1.,2.)]
        cases += [("fixed_physical_value",x,False) for x in (1e-5,.75*cutoff,.1,1.)]
        cases += [("fixed_physical_value",x,True) for x in (1e-8,1e-12,1e-14)]
        for semantic,margin,stress in cases:
            if semantic=="fixed_log_margin":
                actual=equity_with_gradient(params,log_margin=margin)
                argument=margin
            else:
                argument=baseline.boundary.value*math.exp(margin)
                actual=equity_with_gradient(params,physical_value=argument)
            high=MPCell(old_params)
            fixed_input=mp.mpf(str(argument))
            high_margin=(fixed_input if semantic=="fixed_log_margin"
                         else mp.log(fixed_input/high.boundary))
            reference=high.equity(high_margin) if high_margin>0 else mp.mpf(0)
            reference_x=high.equity(high_margin,True) if high_margin>0 else mp.mpf(0)
            price_error=abs(mp.mpf(actual["price"])-reference)/(1+abs(reference))
            x_error=abs(mp.mpf(actual["log_margin_derivative"])-reference_x)/(1+abs(reference_x))
            derivatives=[]
            for name in NAMES:
                def oracle(value):
                    cell=MPCell(replace(old_params,**{MAPPING[name]:value}))
                    x=(fixed_input if semantic=="fixed_log_margin"
                       else mp.log(fixed_input/cell.boundary))
                    return cell.equity(x) if x>0 else mp.mpf(0)
                derivative=mp.diff(oracle,mp.mpf(str(getattr(params,name))))
                found=actual["parameter_gradient"][name]
                error=abs(mp.mpf(found)-derivative)
                derivatives.append({
                    "parameter":name,"forward_mode":found,
                    "reference_80digit":mp.nstr(derivative,70),
                    "absolute_error":float(error),
                    "normalized_error":float(error/(1+abs(derivative))),
                    "relative_error":None if derivative==0 else float(error/abs(derivative)),
                })
            if semantic=="fixed_physical_value":
                at_margin=equity_with_gradient(params,log_margin=actual["actual_log_margin"])
                errors={}
                for name in NAMES:
                    assembled=(at_margin["parameter_gradient"][name]
                               -at_margin["log_margin_derivative"]*at_margin["boundary_gradient"][name]/at_margin["boundary"])
                    errors[name]=actual["parameter_gradient"][name]-assembled
                chain.append({
                    "maturity":maturity,"liquidity":liquidity,"baseline_margin":margin,
                    "stress":stress,"component_differences":errors,
                    "max_normalized_difference":max(abs(errors[name])/(1+abs(actual["parameter_gradient"][name])) for name in NAMES),
                })
            row={
                "maturity":maturity,"liquidity":liquidity,"semantic":semantic,
                "baseline_margin":margin,"input":argument,"stress":stress,
                "actual":actual,
                "reference_log_margin_80digit":mp.nstr(high_margin,70),
                "reference_price_80digit":mp.nstr(reference,70),
                "reference_x_derivative_80digit":mp.nstr(reference_x,70),
                "normalized_price_error":float(price_error),
                "normalized_x_derivative_error":float(x_error),
                "derivatives":derivatives,
            }
            rows.append(row)
        print(json.dumps({"maturity":maturity,"liquidity":liquidity,"rows_complete":len(rows)}),flush=True)
    main=[row for row in rows if not row["stress"]]
    stress=[row for row in rows if row["stress"]]
    result={
        "version":"full-equity-parameter-gradient-v3",
        "precision_digits":80,
        "implementation":"Forward-mode chain differentiation; no parameter finite differences",
        "input_semantics":["fixed_log_margin","fixed_physical_value"],
        "parameters":list(NAMES),
        "main_cases":len(main),"stress_cases":len(stress),
        "main_parameter_comparisons":len(main)*len(NAMES),
        "stress_parameter_comparisons":len(stress)*len(NAMES),
        "max_main_normalized_price_error":max(row["normalized_price_error"] for row in main),
        "max_main_normalized_x_derivative_error":max(row["normalized_x_derivative_error"] for row in main),
        "max_main_normalized_parameter_error":max(d["normalized_error"] for row in main for d in row["derivatives"]),
        "max_stress_normalized_parameter_error":max(d["normalized_error"] for row in stress for d in row["derivatives"]),
        "max_fixed_V_chain_normalized_error":max(row["max_normalized_difference"] for row in chain),
        "rows":rows,"fixed_V_chain_checks":chain,
        "wall_seconds":time.monotonic()-began,
        "source_sha256":{name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
                         for name in ("HX_PRICE_GRADIENT_V3_PROTOCOL.md","hx_price_gradient_v3.py",
                                      "qualify_hx_price_gradient_v3.py","hx_exact_reference.py",
                                      "verify_hx_stabilization.py")},
    }
    result["all_main_gates_pass"]=(
        result["max_main_normalized_price_error"]<=2e-9
        and result["max_main_normalized_x_derivative_error"]<=2e-7
        and result["max_main_normalized_parameter_error"]<=2e-7
        and result["max_fixed_V_chain_normalized_error"]<=1e-10)
    target=ROOT/"hx_price_gradient_v3_results.json"
    target.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k not in ("rows","fixed_V_chain_checks","source_sha256")},indent=2))
    if not result["all_main_gates_pass"]:
        raise SystemExit(1)


if __name__=="__main__":
    qualify()
