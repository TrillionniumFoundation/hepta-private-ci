"""Frozen periodic grids and wrong-clock controls; complete returned layer files."""
import math
import struct
import time
from clock_kernel import (GRIDS, STEPS, VARIANTS, coefficients, solve,
                          rhs_from_children, ROOT_TOL)
from clock_storage import REFERENCE
from manufactured_case import retained_formula, TERMINAL_BOUND, FORCING_BOUND


def reference(m, store):
    count=m*m
    values=[];forcing=[]
    name="reference_M"+str(m)+".bin"
    with store.open_binary(name) as stream:
        for n in range(count+1):
            store.deadline()
            rows=[]
            for j in range(m):
                value,r=retained_formula(n/count,j/m,store)
                values.append(value);forcing.append(r)
                rows.append(REFERENCE.pack(value,r))
            store.append(stream,b"".join(rows))
    store.write_json("reference_M"+str(m)+".json",{
        "M":m,"N":count,"h":1/count,"dx":1/m,"raw_file":name,
        "record":"little-endian <dd: analytic formula V, forcing r",
        "order":"n=0..N, j=0..M-1","records":(count+1)*m,
        "interpretation":"Host math evaluation of a symbolic manufactured solution; not an exact-real interval"})
    return values,forcing


def run_case(m, h, variant, reference_values, forcing, store, work):
    count=m*m;case=variant+"_M"+str(m)
    prior=reference_values[count*m:(count+1)*m]
    terminal_raw=struct.pack("<"+"d"*m,*prior)
    with store.open_binary(case+"_terminal.bin") as terminal:
        store.append(terminal,terminal_raw)
    before=work.snapshot();started=time.monotonic()
    store.event("before_grid_case",case=case,M=m,N=count,h=h,work_before=before)
    maximum_error=maximum_residual=maximum_absolute_value=0.
    worst_location=None;n=None;rows=[]
    try:
        with store.open_binary(case+"_layers.bin") as stream:
            for n in range(count-1,-1,-1):
                store.deadline();rows=[]
                for j in range(m):
                    rhs=rhs_from_children(float(prior[(j-1)%m]),
                                          float(prior[(j+1)%m]),h,variant)
                    store.pending={"case":case,"time_index":n,"space_index":j,
                                   "rhs":rhs,"root_entered_before":work.entered,
                                   "equation_evaluations_before":work.equation_evaluations}
                    root=solve(rhs,h,variant,work)
                    value=root.value+h*forcing[n*m+j]
                    rows.append((value,root.value,root.residual,
                                 root.iterations,root.evaluations))
                # Preserve this returned layer before derived errors, bounds or assertions.
                store.retain_layer(stream,case,n,rows)
                store.pending=None
                current=[row[0] for row in rows]
                for j,row in enumerate(rows):
                    err=abs(row[0]-reference_values[n*m+j])
                    if err>maximum_error:
                        maximum_error=err;worst_location={"n":n,"j":j,"t":n/count,"x":j/m}
                    maximum_residual=max(maximum_residual,abs(row[2]))
                    maximum_absolute_value=max(maximum_absolute_value,abs(row[0]))
                    if not all(math.isfinite(x) for x in row[:3]):
                        raise ArithmeticError("Nonfinite saved layer")
                    if abs(row[0])>TERMINAL_BOUND+FORCING_BOUND*(1-n/count)+1e-10:
                        raise AssertionError("Saved layer exceeds the declared stability envelope")
                prior=current
    except BaseException as error:
        try:
            store.write_json(case+"_PARTIAL_RETURN.json",{
                "case":case,"time_index":n,"current_returned_rows":rows,
                "last_durable_layer":store.last_layer,"pending":store.pending,
                "work":work.snapshot(),"failure_type":type(error).__name__,
                "message":str(error),"numerical_evidence":getattr(error,"evidence",None)})
        except BaseException:
            pass
        raise
    errors=[float(prior[j])-reference_values[j] for j in range(m)]
    after=work.snapshot();delta={k:after[k]-before[k] for k in before}
    result={"case":case,"variant":variant,"M":m,"N":count,"h":h,"dx":1/m,
        "nodes":m*count,"work":delta,"terminal_records":m,"layer_records":m*count,
        "raw_layout":"<dddHH: returned value, cubic root, signed cubic residual, updates, equation evaluations",
        "raw_order":"n=N-1..0, j=0..M-1","final_sup_error":max(abs(x) for x in errors),
        "final_rms_error":math.sqrt(math.fsum(x*x for x in errors)/m),
        "space_time_sup_error":maximum_error,"worst_location":worst_location,
        "maximum_cubic_residual":maximum_residual,"maximum_absolute_value":maximum_absolute_value,
        "wall_seconds":time.monotonic()-started}
    store.write_json(case+"_RESULT_BEFORE_ASSERT.json",result)
    if delta["entered"]!=m*count or delta["completed"]!=m*count:
        raise AssertionError("Grid root count differs")
    if maximum_residual>ROOT_TOL*8:
        raise AssertionError("Saved residual exceeds the declared RHS-scaled tolerance")
    store.event("grid_case_complete",case=case,work=delta)
    return result


def run_grids(store, work):
    results=[]
    for m,h in zip(GRIDS,STEPS):
        values,forcing=reference(m,store)
        for variant in VARIANTS:
            results.append(run_case(m,h,variant,values,forcing,store,work))
    byvariant={v:[r for r in results if r["variant"]==v] for v in VARIANTS}
    correct=[r["final_sup_error"] for r in byvariant["correct"]]
    rates=[math.log(correct[i]/correct[i+1],2) if correct[i+1]>0 and correct[i]>0 else None
           for i in range(3)]
    tests={
      "correct_final_error_strictly_decreases":all(correct[i]>correct[i+1] for i in range(3)),
      "correct_fine_final_error_below_0_01":correct[-1]<.01,
      "last_two_observed_orders_in_1_to_3":all(x is not None and 1<=x<=3 for x in rates[-2:]),
      "wrong_risk_fine_error_exceeds_four_times_correct":
          byvariant["risk_extra_h"][-1]["final_sup_error"]>4*correct[-1],
      "wrong_reaction_fine_error_exceeds_four_times_correct":
          byvariant["reaction_unscaled"][-1]["final_sup_error"]>4*correct[-1]}
    summary={"cases":results,"correct_final_sup_orders":rates,"preregistered_empirical_checks":tests,
        "empirical_checks_passed":all(tests.values()),
        "interpretation":"Finite host-F64 manufactured study, not a rigorous convergence/error enclosure"}
    store.write_json("GRID_STUDY_BEFORE_ASSERT.json",summary)
    if len(results)!=12 or sum(r["nodes"] for r in results)!=898560:
        raise AssertionError("Fixed grid matrix changed")
    return summary
