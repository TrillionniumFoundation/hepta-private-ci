#!/usr/bin/env python3
"""Appendix only: exact binary64 inputs versus the frozen nominal oracle."""
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import time

import mpmath as mp

from verify_hx_stabilization import MPCell,load

ROOT=Path(__file__).resolve().parent
mp.mp.dps=80
MAPPING={"r":"rate","delta":"dividend","sigma":"volatility","coupon":"annual_coupon",
         "principal":"aggregate_face","maturity":"maturity","recovery":"recovery",
         "tax":"tax","liquidity":"premium"}


class ExactBinaryCell(MPCell):
    """Same original closed resolvent, without decimal-string input conversion."""
    def __init__(self,p):
        self.p={k:mp.mpf(v) for k,v in vars(p).items()}
        a=self.p
        self.q=a["rate"]+a["premium"]
        self.var=a["volatility"]**2
        self.mu=a["rate"]-a["dividend"]-self.var/2
        self.pos,self.neg=self.roots(a["rate"])
        self.scale=(self.pos-self.neg)*self.var/2
        self.width=a["volatility"]*mp.sqrt(a["maturity"])
        self.coupon=a["annual_coupon"]/a["maturity"]
        self.face=a["aggregate_face"]/a["maturity"]
        self.amortized=self.coupon/self.q
        self.terminal=(self.face-self.amortized)*mp.exp(-self.q*a["maturity"])
        self.overhead=(1-a["tax"])*a["annual_coupon"]+self.face
        self.fixed=self.amortized+self.terminal-self.overhead
        f=sum(self.j(self.pos-power,center,self.width) for power,center in self.terms(mp.mpf(0)))
        g=sum(self.j(self.pos-power,center,self.width) for power,center in self.terms(self.q))
        self.boundary=(-self.fixed/self.pos+self.terminal*f+self.amortized*g)/(
            a["dividend"]/(self.pos-1)+a["recovery"]/a["maturity"]*g)
        self.recovery=a["recovery"]*self.boundary/a["maturity"]

    def equity(self,x,derivative=False):
        x=mp.mpf(x)
        return (self.p["dividend"]*self.boundary*self.power(x,mp.mpf(1),derivative)
                +self.fixed*self.power(x,mp.mpf(0),derivative)
                -self.terminal*self.passage_resolvent(x,mp.mpf(0),derivative)
                +(self.recovery-self.amortized)*self.passage_resolvent(x,self.q,derivative))/self.scale


def ratios(actual,reference):
    error=abs(mp.mpf(actual)-reference)
    return {"absolute":float(error),"normalized":float(error/(1+abs(reference))),
            "relative":None if reference==0 else float(error/abs(reference))}


def run():
    began=time.monotonic()
    frozen_path=ROOT/"hx_price_gradient_v3_results.json"
    frozen=json.loads(frozen_path.read_text())
    for name,digest in frozen["source_sha256"].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:
            raise ValueError("Frozen v3 dependency changed: "+name)
    source=ROOT/"history/upstream_951e/qualification/hcsn_reset_identification_20261204/hx_reset_bridge/native_source/theory/he_xiong_reference.py"
    old=load("exact_binary_appendix_original",source)
    rows=[]
    for index,row in enumerate(frozen["rows"]):
        params=old.Parameters(rate=.08,dividend=.02,volatility=.23,
                              annual_coupon=6.39,aggregate_face=61.68,recovery=.6,tax=.27,
                              maturity=row["maturity"],premium=row["liquidity"])
        cell=ExactBinaryCell(params)
        input_exact=mp.mpf(row["input"])
        fixed_x=row["semantic"]=="fixed_log_margin"
        x=input_exact if fixed_x else mp.log(input_exact/cell.boundary)
        value=cell.equity(x) if x>0 else mp.mpf(0)
        ex=cell.equity(x,True) if x>0 else mp.mpf(0)
        actual=row["actual"]
        nominal_x=mp.mpf(row["reference_log_margin_80digit"])
        numerical_x=mp.mpf(actual["actual_log_margin"])
        if fixed_x:
            coordinate=mp.mpf(0)
            boundary=mp.mpf(0)
            semantics=x-nominal_x
        else:
            at_float_boundary=mp.log(input_exact/mp.mpf(actual["boundary"]))
            coordinate=numerical_x-at_float_boundary
            boundary=at_float_boundary-x
            semantics=x-nominal_x
        residual=(numerical_x-nominal_x)-(coordinate+boundary+semantics)
        derivatives=[]
        for d in row["derivatives"]:
            name=d["parameter"]
            def oracle(v):
                current=ExactBinaryCell(replace(params,**{MAPPING[name]:v}))
                xx=input_exact if fixed_x else mp.log(input_exact/current.boundary)
                return current.equity(xx) if xx>0 else mp.mpf(0)
            reference=mp.diff(oracle,mp.mpf(getattr(params,MAPPING[name])))
            nominal=mp.mpf(d["reference_80digit"])
            evaluator=mp.mpf(d["forward_mode"])
            derivatives.append({
                "parameter":name,"forward_mode_frozen":d["forward_mode"],
                "nominal_reference_80digit":d["reference_80digit"],
                "exact_binary_reference_80digit":mp.nstr(reference,75),
                "against_nominal":ratios(evaluator,nominal),
                "against_exact_binary":ratios(evaluator,reference),
                "reference_semantics_delta":mp.nstr(reference-nominal,75),
                "evaluator_minus_exact_binary":mp.nstr(evaluator-reference,75),
            })
        rows.append({
            "frozen_row_index":index,"maturity":row["maturity"],"liquidity":row["liquidity"],
            "semantic":row["semantic"],"stress":row["stress"],"baseline_margin":row["baseline_margin"],
            "input_binary64":row["input"],"input_exact_80digit":mp.nstr(input_exact,75),
            "nominal_margin_80digit":row["reference_log_margin_80digit"],
            "exact_binary_margin_80digit":mp.nstr(x,75),
            "evaluator_margin_binary64":actual["actual_log_margin"],
            "margin_decomposition":{
                "coordinate_arithmetic":mp.nstr(coordinate,75),
                "boundary_evaluation":mp.nstr(boundary,75),
                "input_semantics":mp.nstr(semantics,75),
                "signed_total":mp.nstr(numerical_x-nominal_x,75),
                "identity_residual":mp.nstr(residual,10),
            },
            "nominal_price_80digit":row["reference_price_80digit"],
            "exact_binary_price_80digit":mp.nstr(value,75),
            "price_against_nominal":ratios(actual["price"],mp.mpf(row["reference_price_80digit"])),
            "price_against_exact_binary":ratios(actual["price"],value),
            "x_derivative_against_nominal":ratios(actual["log_margin_derivative"],mp.mpf(row["reference_x_derivative_80digit"])),
            "x_derivative_against_exact_binary":ratios(actual["log_margin_derivative"],ex),
            "derivatives":derivatives,
        })
        assert abs(residual)<mp.mpf("1e-65")
    summaries=[]
    for margin in (1e-8,1e-12,1e-14):
        relevant=[r for r in rows if r["stress"] and r["baseline_margin"]==margin]
        summaries.append({
            "baseline_margin":margin,
            "max_nominal_parameter_relative_error":max(d["against_nominal"]["relative"] or 0 for r in relevant for d in r["derivatives"]),
            "max_binary_parameter_relative_error":max(d["against_exact_binary"]["relative"] or 0 for r in relevant for d in r["derivatives"]),
            "max_nominal_price_relative_error":max(r["price_against_nominal"]["relative"] or 0 for r in relevant),
            "max_binary_price_relative_error":max(r["price_against_exact_binary"]["relative"] or 0 for r in relevant),
        })
    main=[r for r in rows if not r["stress"]]
    result={
        "appendix":"v3 exact-binary-input oracle","precision_digits":80,
        "frozen_v3_result_sha256":hashlib.sha256(frozen_path.read_bytes()).hexdigest(),
        "frozen_sources_verified_unchanged":True,
        "original_main_gates_unchanged":True,
        "input_rule":"mp.mpf(float) for every financial parameter and supplied x/V; mp perturbations retained without float casts",
        "rows":rows,"stress_summaries":summaries,
        "max_main_exact_binary_normalized_price_error":max(r["price_against_exact_binary"]["normalized"] for r in main),
        "max_main_exact_binary_normalized_parameter_error":max(d["against_exact_binary"]["normalized"] for r in main for d in r["derivatives"]),
        "wall_seconds":time.monotonic()-began,
    }
    (ROOT/"hx_price_gradient_v3_exact_binary_results.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k!="rows"},indent=2))


if __name__=="__main__":
    run()
