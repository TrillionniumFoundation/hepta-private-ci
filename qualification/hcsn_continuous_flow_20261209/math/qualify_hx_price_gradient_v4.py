#!/usr/bin/env python3
"""Fixed-roster independent exact-binary qualification and small scalar timing."""
from dataclasses import replace
import hashlib
import json
import math
from pathlib import Path
import platform
import statistics
import sys
import time

import mpmath as mp
import numpy as np
import scipy

from hx_exact_reference import Parameters
from hx_price_gradient_v3 import NAMES, equity_with_gradient as equity_v3
from hx_price_gradient_v4 import (
    boundary_cache_info, clear_boundary_cache, equity_with_gradient as equity_v4,
    high_precision_boundary,
)
from qualify_hx_price_gradient_v3_exact_binary import ExactBinaryCell, MAPPING, load, ratios

ROOT=Path(__file__).resolve().parent
mp.mp.dps=80
PAIRS=((.02,.01),(.2,.01),(1.,.01),(2.,.02),(10.,.01),(.02,.2))


def parameters(maturity,liquidity):
    return Parameters(r=.08,delta=.02,sigma=.23,coupon=6.39,principal=61.68,
                      recovery=.6,tax=.27,maturity=maturity,liquidity=liquidity)


def call(evaluator,p,descriptor):
    if descriptor["semantic"]=="fixed_log_margin":
        return evaluator(p,log_margin=descriptor["input"])
    return evaluator(p,physical_value=descriptor["input"])


def nonzero_relative_pass(error):
    return error["absolute"]<=1e-28 if error["relative"] is None else error["relative"]<=1e-8


def neighbor(value,steps):
    for _ in range(abs(steps)):
        value=math.nextafter(value,math.inf if steps>0 else -math.inf)
    return value


def run():
    output=ROOT/"hx_price_gradient_v4_results.json"
    if output.exists():
        raise FileExistsError("Create-only qualification output already exists")
    began=time.monotonic()
    frozen_path=ROOT/"hx_price_gradient_v3_results.json"
    frozen=json.loads(frozen_path.read_text())
    for name,digest in frozen["source_sha256"].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:
            raise ValueError("Frozen v3 dependency changed: "+name)
    original_path=(ROOT/"history/upstream_951e/qualification/"
                   "hcsn_reset_identification_20261204/hx_reset_bridge/native_source/"
                   "theory/he_xiong_reference.py")
    original=load("v4_independent_original",original_path)
    descriptors=[]
    for index,row in enumerate(frozen["rows"]):
        descriptors.append(dict(
            roster="original_v3_84",frozen_row_index=index,
            maturity=row["maturity"],liquidity=row["liquidity"],
            semantic=row["semantic"],input=row["input"],stress=row["stress"],
            baseline_margin=row["baseline_margin"],
        ))
    boundary_rows=[]
    for maturity,liquidity in PAIRS:
        p=parameters(maturity,liquidity)
        oldp=original.Parameters(**{MAPPING[name]:getattr(p,name) for name in NAMES})
        reference=ExactBinaryCell(oldp)
        audit=high_precision_boundary(p)
        derivatives=[]
        for name in NAMES:
            current=mp.mpf(getattr(oldp,MAPPING[name]))
            target=mp.diff(lambda value: ExactBinaryCell(
                replace(oldp,**{MAPPING[name]:value})).boundary,current)
            actual=mp.mpf(audit.gradient_96digits[NAMES.index(name)])
            derivatives.append(dict(
                parameter=name,forward_96digits=audit.gradient_96digits[NAMES.index(name)],
                reference_80digits=mp.nstr(target,75),error=ratios(actual,target),
            ))
        boundary_rows.append(dict(
            maturity=maturity,liquidity=liquidity,
            forward_96digits=audit.boundary_96digits,
            reference_80digits=mp.nstr(reference.boundary,75),
            error=ratios(mp.mpf(audit.boundary_96digits),reference.boundary),
            derivatives=derivatives,
        ))
        for x in (1e-12,1e-14,1e-18,1e-24):
            descriptors.append(dict(
                roster="additional_explicit_x",maturity=maturity,liquidity=liquidity,
                semantic="fixed_log_margin",input=x,stress=True,baseline_margin=x,
            ))
        rounded=float(audit.boundary)
        for step in (-2,-1,0,1,2):
            descriptors.append(dict(
                roster="additional_boundary_neighbors",maturity=maturity,liquidity=liquidity,
                semantic="fixed_physical_value",input=neighbor(rounded,step),stress=True,
                baseline_margin=None,steps_from_nearest_binary64_boundary=step,
            ))
    assert len(descriptors)==138
    rows=[]
    for descriptor in descriptors:
        p=parameters(descriptor["maturity"],descriptor["liquidity"])
        oldp=original.Parameters(**{MAPPING[name]:getattr(p,name) for name in NAMES})
        reference=ExactBinaryCell(oldp)
        value=mp.mpf(descriptor["input"])
        fixed_x=descriptor["semantic"]=="fixed_log_margin"
        x=value if fixed_x else mp.log(value/reference.boundary)
        price=reference.equity(x) if x>0 else mp.mpf(0)
        ex=reference.equity(x,True) if x>0 else mp.mpf(0)
        input_derivative=ex if fixed_x else ex/value
        actual=call(equity_v4,p,descriptor)
        old_actual=(frozen["rows"][descriptor["frozen_row_index"]]["actual"]
                    if "frozen_row_index" in descriptor else call(equity_v3,p,descriptor))
        errors=dict(
            price=ratios(actual["price"],price),
            log_margin_derivative=ratios(actual["log_margin_derivative"],ex),
            input_derivative=ratios(actual["input_derivative"],input_derivative),
        )
        derivatives=[]
        for name in NAMES:
            def oracle(v):
                current=ExactBinaryCell(replace(oldp,**{MAPPING[name]:v}))
                current_x=value if fixed_x else mp.log(value/current.boundary)
                return current.equity(current_x) if current_x>0 else mp.mpf(0)
            gradient=mp.diff(oracle,mp.mpf(getattr(oldp,MAPPING[name])))
            derivatives.append(dict(
                parameter=name,reference_80digits=mp.nstr(gradient,75),
                v4=actual["parameter_gradient"][name],
                v4_error=ratios(actual["parameter_gradient"][name],gradient),
                v3=old_actual["parameter_gradient"][name],
                v3_error=ratios(old_actual["parameter_gradient"][name],gradient),
            ))
        is_main=descriptor["roster"]=="original_v3_84" and not descriptor["stress"]
        if x<=0:
            passed=(actual["region"]=="stopping_extension" and actual["price"]==0
                    and actual["input_derivative"]==0
                    and all(d["v4"]==0 for d in derivatives))
            gate="exact_stopping_extension"
        elif is_main:
            passed=(errors["price"]["normalized"]<=2e-9
                    and errors["log_margin_derivative"]["normalized"]<=2e-7
                    and errors["input_derivative"]["normalized"]<=2e-7
                    and all(d["v4_error"]["normalized"]<=2e-7 for d in derivatives))
            gate="unchanged_v3_main_normalized"
        else:
            passed=(all(nonzero_relative_pass(error) for error in errors.values())
                    and all(nonzero_relative_pass(d["v4_error"]) for d in derivatives))
            gate="new_v4_relative_1e-8"
        rows.append(dict(
            **descriptor,reference_log_margin_80digits=mp.nstr(x,75),
            reference_price_80digits=mp.nstr(price,75),
            reference_x_derivative_80digits=mp.nstr(ex,75),
            reference_input_derivative_80digits=mp.nstr(input_derivative,75),
            v4=actual,v3=old_actual,errors=errors,derivatives=derivatives,
            v3_price_error=ratios(old_actual["price"],price),
            v3_x_derivative_error=ratios(old_actual["log_margin_derivative"],ex),
            gate=gate,passed=bool(passed),
        ))
    correctness_seconds=time.monotonic()-began
    # Timing is separate; the correctness oracle is not part of either timing.
    timing_descriptors=descriptors[:84]
    timing={"v3_warm_full84_seconds":[],"v4_warm_full84_seconds":[],
            "v4_cold_boundary_seconds":[]}
    for p in (parameters(*pair) for pair in PAIRS):
        high_precision_boundary(p)
    for repetition in range(3):
        order=(("v3",equity_v3),("v4",equity_v4))
        if repetition%2:
            order=tuple(reversed(order))
        for label,evaluator in order:
            started=time.perf_counter()
            for d in timing_descriptors:
                call(evaluator,parameters(d["maturity"],d["liquidity"]),d)
            timing[label+"_warm_full84_seconds"].append(time.perf_counter()-started)
    for maturity,liquidity in PAIRS:
        p=parameters(maturity,liquidity)
        for repetition in range(3):
            clear_boundary_cache()
            started=time.perf_counter()
            high_precision_boundary(p)
            timing["v4_cold_boundary_seconds"].append(dict(
                maturity=maturity,liquidity=liquidity,repetition=repetition,
                seconds=time.perf_counter()-started,
            ))
    for label in ("v3","v4"):
        samples=timing[label+"_warm_full84_seconds"]
        timing[label+"_warm_full84_median_seconds"]=statistics.median(samples)
        timing[label+"_warm_full84_min_seconds"]=min(samples)
    timing["v4_cold_boundary_median_seconds"]=statistics.median(
        v["seconds"] for v in timing["v4_cold_boundary_seconds"])
    timing["v4_cold_boundary_min_seconds"]=min(
        v["seconds"] for v in timing["v4_cold_boundary_seconds"])
    timing["cache_after_timing"]=boundary_cache_info()
    main=[r for r in rows if r["gate"]=="unchanged_v3_main_normalized"]
    positive_stress=[r for r in rows if r["gate"]=="new_v4_relative_1e-8"]
    original_stress=[r for r in positive_stress if r["roster"]=="original_v3_84"]
    stop=[r for r in rows if r["gate"]=="exact_stopping_extension"]
    boundary_error=max([r["error"]["normalized"] for r in boundary_rows]
                       +[d["error"]["normalized"] for r in boundary_rows for d in r["derivatives"]])
    summary=dict(
        total_cases=len(rows),parameter_comparisons=len(rows)*len(NAMES),
        main_cases=len(main),positive_stress_cases=len(positive_stress),stopping_cases=len(stop),
        passed_cases=sum(r["passed"] for r in rows),
        max_main_normalized_price_error=max(r["errors"]["price"]["normalized"] for r in main),
        max_main_normalized_parameter_error=max(
            d["v4_error"]["normalized"] for r in main for d in r["derivatives"]),
        max_positive_stress_price_relative_error=max(
            r["errors"]["price"]["relative"] for r in positive_stress),
        max_positive_stress_parameter_relative_error=max(
            d["v4_error"]["relative"] or 0 for r in positive_stress for d in r["derivatives"]),
        max_positive_stress_input_relative_error=max(
            r["errors"]["input_derivative"]["relative"] for r in positive_stress),
        original_stress_v3_max_price_relative_error=max(
            r["v3_price_error"]["relative"] for r in original_stress),
        original_stress_v4_max_price_relative_error=max(
            r["errors"]["price"]["relative"] for r in original_stress),
        original_stress_v3_max_parameter_relative_error=max(
            d["v3_error"]["relative"] or 0 for r in original_stress for d in r["derivatives"]),
        original_stress_v4_max_parameter_relative_error=max(
            d["v4_error"]["relative"] or 0 for r in original_stress for d in r["derivatives"]),
        boundary_and_nine_gradient_max_normalized_error=boundary_error,
        negative_continuation_cases=sum(mp.mpf(r["reference_price_80digits"])<0 for r in rows),
        true_negative_values_preserved=all(
            (r["v4"]["price"]<0)==(mp.mpf(r["reference_price_80digits"])<0) for r in rows),
        correctness_wall_seconds=correctness_seconds,
    )
    source_files=("HX_PRICE_GRADIENT_V4_PROTOCOL.md","hx_fixed_v_conditioning_v4.md",
                  "hx_price_gradient_v4.py","qualify_hx_price_gradient_v4.py",
                  "qualify_hx_price_gradient_v3_exact_binary.py")
    result=dict(
        protocol="create-only v4; unchanged original84 plus fixed54",
        oracle="80-digit original closed resolvent, exact binary64 input points, mpmath.diff",
        summary=summary,timing=timing,rows=rows,boundary_rows=boundary_rows,
        source_sha256={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
                       for name in source_files},
        frozen_v3_source_sha256=frozen["source_sha256"],
        frozen_v3_result_sha256=hashlib.sha256(frozen_path.read_bytes()).hexdigest(),
        frozen_v3_unchanged=True,
        environment=dict(python=sys.version,platform=platform.platform(),
                         numpy=np.__version__,scipy=scipy.__version__,mpmath=mp.__version__),
        total_wall_seconds=time.monotonic()-began,
    )
    result["passed"]=(summary["passed_cases"]==138 and boundary_error<=1e-45
                      and summary["true_negative_values_preserved"])
    with output.open("x") as handle:
        json.dump(result,handle,indent=2,allow_nan=False)
        handle.write("\n")
    print(json.dumps(dict(summary=summary,timing=timing,passed=result["passed"]),indent=2))
    return 0 if result["passed"] else 2


if __name__=="__main__":
    raise SystemExit(run())
