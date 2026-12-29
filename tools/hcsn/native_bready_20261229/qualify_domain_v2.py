"""Requalify real HCSN coefficients under the unchanged native integer domain."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import torch

from .domain_v2 import advance_error_bound, quantize_coefficients
from .driver import DomainError, NativeWitness, NATIVE_SHA256, SCALE
from .qualify import coefficient_values, write
from research.cell_system_review_20261229.native_bready_integration.pinned_upstream import model as upstream
from research.cell_system_review_20261229.native_bready_integration.pinned_upstream.config import HCSNConfig

BOUNDS = {"default": (.05,1.), "wide": (.01,4.), "tiny": (1e-9,1e-6),
          "large": (1.,1000.)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--original-grid", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(1)
    start = time.perf_counter()
    original = json.loads(args.original_grid.read_text())
    report = dict(schema="hepta.hcsn.affine-witness.finite-domain.v2",
        native_sha256=NATIVE_SHA256, platform=platform.platform(), python=sys.version,
        torch_version=torch.__version__, device="cpu",
        original_grid_sha256=hashlib.sha256(args.original_grid.read_bytes()).hexdigest(),
        original_strict_grid_counts=original["profiles"],
        native_core_or_proof_changed=False, coefficients_clamped_or_rescaled=False,
        coefficient_generation_native=False, quotient_proposal_native=False,
        full_hcsn_learning_graph_native=False, production_owner_authority=False,
        uniform_long_horizon_contraction_claimed=False,
        bound_requires_same_coefficient_sequence=True,
        full_network_error_theorem_claimed=False, f32_rounding_formally_bounded=False)
    summaries, traces = [], []
    try:
        with NativeWitness(args.image) as native, torch.no_grad():
            for name, bounds in BOUNDS.items():
                cases = [r for r in original["rows"] if r["profile"] == name]
                drive = torch.tensor([r["drive"] for r in cases], dtype=torch.float32)
                elapsed = torch.tensor([r["time"] for r in cases], dtype=torch.float32)
                block = upstream.HCSNBlock(HCSNConfig(width=1,layers=1,
                    input_dim=1,dt_min=bounds[0],dt_max=bounds[1]))
                actual = block.one_step_from_preact(drive,elapsed,
                    torch.full_like(drive,.5),torch.full_like(drive,.5))
                rows, recovered, failures, maximum = [], [], [], 0.
                for i, source in enumerate(cases):
                    values = coefficient_values(actual,i)
                    if [v.hex() for v in values] != source["coefficients_hex"]:
                        raise AssertionError("recomputed coefficient bytes differ from original")
                    row = dict(drive=source["drive"],time=source["time"],
                        coefficients_hex=source["coefficients_hex"],
                        previously_admitted=source["admitted"])
                    try:
                        words = quantize_coefficients(values)
                        b,a = native.pair(SCALE//2,SCALE//2,words)
                        error = max(abs(b/SCALE-float(actual["b"][i])),
                                    abs(a/SCALE-float(actual["ready"][i])))
                        maximum = max(maximum,error)
                        row.update(admitted=True,quantized_coefficients=words,
                            native_words=[b,a],max_native_vs_f32=error)
                        if not source["admitted"]:
                            recovered.append((source,values,words))
                    except DomainError as exc:
                        row.update(admitted=False,rejection=str(exc))
                        failures.append(row)
                    rows.append(row)
                write(args.output/"grid"/(name+".json"),rows)
                for index,(source,values,words) in enumerate(recovered):
                    n=32
                    flow=block.flow_from_preact(
                        torch.full((1,n,1),float(source["drive"])),
                        torch.full((1,n,1),float(source["time"])))
                    b=a=SCALE//2
                    real_b=real_a=Fraction(1,2)
                    error_bound=(Fraction(0),Fraction(0))
                    trace=[];maximum_f32=0.;maximum_exact=0.;changed_coefficients=0
                    for t in range(n):
                        step_values=coefficient_values(flow,(0,t,0))
                        changed_coefficients += int(step_values != values)
                        step_words=quantize_coefficients(step_values)
                        db,g,rb,da,ra=map(Fraction,step_values)
                        real_b,real_a=db*real_b+g*real_a+rb,da*real_a+ra
                        b,a=native.pair(b,a,step_words)
                        errors=(real_b-Fraction(b,SCALE),real_a-Fraction(a,SCALE))
                        error_bound=advance_error_bound(step_values,error_bound)
                        if any(e<0 or e>bound for e,bound in zip(errors,error_bound)):
                            raise AssertionError("finite-horizon componentwise bound failed")
                        f32=[float(flow["b"][0,t,0]),float(flow["ready"][0,t,0])]
                        maximum_f32=max(maximum_f32,abs(b/SCALE-f32[0]),abs(a/SCALE-f32[1]))
                        maximum_exact=max(maximum_exact,float(max(errors)))
                        trace.append(dict(index=t,native_words=[b,a],reference_f32=f32,
                            coefficients_hex=list(map(float.hex,step_values)),
                            quantized_coefficients=step_words,
                            exact_reference=[str(real_b),str(real_a)],
                            exact_error=list(map(str,errors)),bound=list(map(str,error_bound))))
                    summary=dict(profile=name,drive=source["drive"],time=source["time"],
                        steps=n,coefficient_steps_differing_from_grid=changed_coefficients,
                        max_native_vs_f32=maximum_f32,
                        max_native_vs_exact=maximum_exact,full_trace_bound_passed=True,
                        coefficients_hex=list(map(float.hex,values)),
                        quantized_coefficients=words,
                        real_boundary_row_sum=str(sum(map(Fraction,values[:3]))),
                        real_ready_row_sum=str(sum(map(Fraction,values[3:]))))
                    write(args.output/"trajectories"/(name+"_"+str(index)+".json"),
                          dict(summary=summary,rows=trace))
                    traces.append(summary)
                summaries.append(dict(profile=name,cases=len(cases),recovered=len(recovered),
                    admitted=len(cases)-len(failures),rejected=len(failures),
                    max_native_vs_f32=maximum))
            report.update(passed=True,profiles=summaries,trace_count=len(traces),
                full_trace_steps=sum(t["steps"] for t in traces),
                all_recovered_trace_bounds_passed=all(t["full_trace_bound_passed"] for t in traces),
                max_recovered_native_vs_f32=max(t["max_native_vs_f32"] for t in traces),
                max_recovered_native_vs_exact=max(t["max_native_vs_exact"] for t in traces),
                native_calls=native.native_calls)
            write(args.output/"TRACE_SUMMARIES.json",traces)
    except Exception as exc:
        report.update(passed=False,error=dict(type=type(exc).__name__,message=str(exc)))
    report["wall_seconds"]=time.perf_counter()-start
    write(args.output/"RESULT.json",report)
    print(json.dumps(report,sort_keys=True,allow_nan=False))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
