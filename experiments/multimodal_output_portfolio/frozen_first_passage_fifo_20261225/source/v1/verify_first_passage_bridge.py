"""First fixed qualification; no model, dataset, network, HIA or old replay."""
import argparse
from decimal import Decimal, localcontext, ROUND_HALF_EVEN
from fractions import Fraction
import json
from pathlib import Path
import time
from common import (B_VALUES, B_INTERIOR, NU_VALUES, S_VALUES, R_LEVELS, PHASES,
                    D, L, RESET, TAU, Work, dec, scaled)
from fixed_operator import (build_operator, make_operator, exact_column_sums,
                            backward_system, full_transition, fifo_impulse)
from b3_exact import weights_phase, deposit_at_x
from continuous_reference import continuous, leading_coefficient
from mode_reference import mode_solution
from tridiagonal_reference import tridiagonal, dense_solve
from retention import Recorder
from source_admission import admit

TOL=Decimal("1e-50")
FD_TOL=Decimal("1e-24")
EPS=Fraction(1,10**16)

def slug(x):
    x=Fraction(x)
    return ("m" if x<0 else "p")+str(abs(x.numerator))+"_"+str(x.denominator)

def deposit_values(dep,nodes):
    value=sum((dec(w)*nodes[j] for j,w in zip(dep["indices"],dep["weights"],strict=True)),dec(0))
    derivative=-sum((dec(w)*nodes[j] for j,w in zip(dep["indices"],dep["dx"],strict=True)),dec(0))
    return value,derivative

def inspect_deposition(rec,work):
    rows=[]
    for r in R_LEVELS:
        delta,J=Fraction(1,20*r),40*r
        base=J//4
        for t in PHASES:
            work.hit("exact_B3_phase_cases")
            dep=weights_phase(base,t,delta)
            x=(base+t+Fraction(1,2))*delta
            offsets=[(j+Fraction(1,2))*delta-x for j in dep["indices"]]
            moments=[sum(w*z**k for w,z in zip(dep["weights"],offsets,strict=True)) for k in range(4)]
            derivatives=[sum(w*z**k for w,z in zip(dep["dx"],offsets,strict=True)) for k in range(4)]
            row={"r":r,"phase":t,"deposition":dep,"moments":moments,"derivative_moments":derivatives}
            rec.write(f"b3/r{r}_{slug(t)}.json",row)
            rec.require(moments==[1,0,delta**2/3,0],"B3 value moment mismatch")
            rec.require(derivatives==[0,1,0,delta**2],"B3 derivative moment mismatch")
            rows.append(row)
        left,right=weights_phase(base-1,Fraction(1),delta),weights_phase(base,Fraction(0),delta)
        keys=sorted(set(left["indices"])|set(right["indices"]))
        pairs={}
        for field in ("weights","dx"):
            a=dict(zip(left["indices"],left[field],strict=True))
            b=dict(zip(right["indices"],right[field],strict=True))
            pairs[field]={"left":[a.get(j,0) for j in keys],"right":[b.get(j,0) for j in keys]}
        rec.write(f"b3/r{r}_knot.json",{"indices":keys,"pairs":pairs})
        rec.require(all(v["left"]==v["right"] for v in pairs.values()),"B3 knot mismatch")
    delta=Fraction(1,20)
    dep=weights_phase(10,Fraction(1,4),delta)
    actual=sum(w*delta**2*((-1)**j) for j,w in zip(dep["indices"],dep["dx"],strict=True))
    rec.write("negative/nodal_error_derivative.json",{"actual":actual,"expected":-3*delta/4,"deposition":dep})
    rec.require(actual==-3*delta/4,"nodal error counterexample mismatch")
    work.hit("negative_algebra_checks")
    return len(rows)

def inspect_operators(rec,work):
    result={}
    for r in R_LEVELS:
        for nu in NU_VALUES:
            work.snapshot("operator_construction",{"r":r,"nu":nu})
            work.hit("exact_active_operator_constructions")
            op=make_operator(r,nu)
            sums=exact_column_sums(op)
            rec.write(f"operators/r{r}_{slug(nu)}.json",{
                "r":r,"nu":nu,"J":op.J,"delta":op.delta,"h":op.h,
                "a_plus":op.a_plus,"a_minus":op.a_minus,"kill":op.kill,
                "right":op.right,"left":op.left,"loss":op.loss,"stay":op.stay,
                "column_sums_with_losses":sums})
            rec.require(all(v==1 for v in sums),"active mass accounting mismatch")
            rec.require(op.a_plus>0 and op.a_minus>0 and min(op.stay)>=0,"active CFL mismatch")
            result[r,nu]=op
    return result

def inspect_fifo(rec,work):
    for r in R_LEVELS:
        N=8*r*r
        work.hit("FIFO_unit_pulse_cases")
        rows,releases=fifo_impulse(N,3)
        rec.write(f"fifo/r{r}.json",{"N":N,"event_index":3,"trace":rows,"releases":releases,
                                  "next_possible_event_index":3+N+1})
        rec.require(releases==[{"time_index":3+N,"mass":1}],"FIFO off by one")
        rec.require(sum(row["released"] for row in rows)==1,"FIFO pulse not unique")

def grid_pair(op,s,rec,work,key):
    q=work.exp(-dec(s)*dec(op.h))
    lower,diagonal,upper,rhs0,rhsL=backward_system(op,q)
    sol0=tridiagonal(lower,diagonal,upper,rhs0,work)
    solL=tridiagonal(lower,diagonal,upper,rhsL,work)
    mode=mode_solution(op,s,work)
    comparisons0=[scaled(a,b) for a,b in zip(sol0["values"],mode["u0"],strict=True)]
    comparisonsL=[scaled(a,b) for a,b in zip(solL["values"],mode["uL"],strict=True)]
    record=rec.write("grids/"+key+".json",{
        "q":q,"s_h":(1/q-1)/dec(op.h),"lower":lower,"diagonal":diagonal,
        "upper":upper,"rhs0":rhs0,"rhsL":rhsL,"Thomas_H0":sol0,"Thomas_HL":solL,
        "mode":mode,"scaled_node_errors_H0":comparisons0,
        "scaled_node_errors_HL":comparisonsL,
        "computed_residual_amplification":1/(1-q),
        "residual_is_not_a_certified_interval":True})
    rec.require(max(comparisons0+comparisonsL)<=TOL,"mode versus Thomas node mismatch")
    rec.require(max(abs(v) for v in mode["boundary_residuals"].values())<=TOL,"endpoint residual")
    rec.require(max(abs(v) for v in mode["root_residuals"].values())<=TOL,"characteristic residual")
    if op.nu==0 and op.J==40 and s==Fraction(1,2):
        lam,delta=mode["lambda_plus"],dec(op.delta)
        wrong_left,wrong_right=work.exp(-lam*delta/2),work.exp(lam*delta/2)
        rec.write("negative/wrong_boundary_kill_factor.json",{
            "scope":"Modal factors for kill=D/delta^2, not a new physical rollout",
            "wrong_left":wrong_left,"wrong_right":wrong_right,"correct":mode["gamma_plus"]})
        rec.require(wrong_left!=mode["gamma_plus"] and wrong_right!=mode["gamma_plus"],
                    "wrong boundary kill not distinguished")
        work.hit("negative_algebra_checks")
    return {"q":q,"u0":sol0["values"],"uL":solL["values"],"mode":mode,"artifact":record}

def inspect_case(r,nu,s,b,op,grid,rec,work):
    work.snapshot("main_case",{"r":r,"nu":nu,"s":s,"b":b,"grid":grid["artifact"]})
    work.hit("main_case_rows")
    dep=deposit_at_x(RESET-b,op.delta,op.J)
    work.hit("exact_reset_depositions")
    H,Hb=deposit_values(dep,grid["u0"])
    HL,HLb=deposit_values(dep,grid["uL"])
    HM,HMb=deposit_values(dep,grid["mode"]["u0"])
    HLM,HLMb=deposit_values(dep,grid["mode"]["uL"])
    reference=continuous(b,nu,s,work)
    leading=leading_coefficient(b,nu,s,work)
    q,N=grid["q"],8*r*r
    alpha=q**N
    S,Sb=H/(1-alpha*H),Hb/(1-alpha*H)**2
    badS=H/(1-q**8*H)
    errorH,errorHb=H-reference["H0"],Hb-reference["H0_b"]
    row={"id":f"r{r}_{slug(nu)}_{slug(s)}_{slug(b)}",
         "r":r,"nu":nu,"s":s,"b":b,"J":op.J,"delta":op.delta,"h":op.h,"N":N,
         "actual_wait":N*op.h,"bad_wait":8*op.h,"q":q,"q_to_N":alpha,
         "deposition":dep,"grid_artifact":grid["artifact"],
         "H0_h":H,"HL_h":HL,"H0_h_b":Hb,"HL_h_b":HLb,
         "mode_H0_h":HM,"mode_HL_h":HLM,"mode_H0_h_b":HMb,"mode_HL_h_b":HLMb,
         "S_h":S,"S_h_b":Sb,"bad_N8_S":badS,"continuous":reference,
         "H_error":errorH,"H_b_error":errorHb,
         "HL_error":HL-reference["HL"],"HL_b_error":HLb-reference["HL_b"],
         "S_error":S-reference["S"],"S_b_error":Sb-reference["S_b"],
         "bad_S_error_to_correct":badS-reference["S"],
         "bad_S_error_to_zero_wait":badS-reference["S0"],
         "r_squared_H_error":r*r*errorH,"r_squared_H_b_error":r*r*errorHb,
         "r_squared_S_error":r*r*(S-reference["S"]),
         "r_squared_S_b_error":r*r*(Sb-reference["S_b"]),
         "leading":leading,"H_leading_residual":errorH/dec(op.delta)**2-leading["G"],
         "H_b_leading_residual":errorHb/dec(op.delta)**2+leading["G_x"]}
    rec.write("cases/"+row["id"]+".json",row)
    rec.require(N*op.h==TAU,"refinement changed physical waiting")
    rec.require(scaled(alpha,reference["alpha"])<=TOL,"q^N waiting identity")
    rec.require(max(scaled(H,HM),scaled(Hb,HMb),scaled(HL,HLM),scaled(HLb,HLMb))<=TOL,
                "deposited mode versus Thomas mismatch")
    rec.require(H>0 and HL>0 and H+HL<1,"unconditioned hit probability range")
    rec.require(reference["strict_bias"]>0,"fixed AGE negative control bias")
    rec.require(scaled(reference["S0"]-reference["S"],reference["strict_bias"])<=TOL,
                "strict bias algebra")
    if b in B_INTERIOR:
        work.hit("finite_difference_cases")
        plus=deposit_at_x(RESET-(b+EPS),op.delta,op.J)
        minus=deposit_at_x(RESET-(b-EPS),op.delta,op.J)
        work.hit("exact_finite_difference_depositions",2)
        hp,_=deposit_values(plus,grid["u0"])
        hm,_=deposit_values(minus,grid["u0"])
        sp,sm=hp/(1-alpha*hp),hm/(1-alpha*hm)
        fdH,fdS=(hp-hm)/(2*dec(EPS)),(sp-sm)/(2*dec(EPS))
        fd={"case":row["id"],"epsilon":EPS,"plus_deposition":plus,"minus_deposition":minus,
            "H_plus":hp,"H_minus":hm,"S_plus":sp,"S_minus":sm,"fd_H_b":fdH,"H_b":Hb,
            "fd_S_b":fdS,"S_b":Sb,"scaled_H_error":scaled(fdH,Hb),"scaled_S_error":scaled(fdS,Sb)}
        rec.write("derivatives/"+row["id"]+".json",fd)
        rec.require(fd["scaled_H_error"]<=FD_TOL and fd["scaled_S_error"]<=FD_TOL,
                    "b finite difference diagnostic")
    if r==1 and nu==Fraction(-1,2) and s==Fraction(1,2) and b==Fraction(-1,4):
        early,late=H/(1-q**(N-1)*H),H/(1-q**(N+1)*H)
        rec.write("negative/time_index_errors.json",{"H":H,"without_leading_q":H/q,
                  "correct_S":S,"N_minus_one_S":early,"N_plus_one_S":late})
        rec.require(H/q>H and early>S>late,"event/waiting off-by-one not distinguished")
        work.hit("negative_algebra_checks",3)
    return row

def inspect_dense_blocks(operators,grids,cases,rec,work):
    r,nu,b=1,Fraction(-1,2),Fraction(-1,4)
    op=operators[r,nu]
    dep=deposit_at_x(RESET-b,op.delta,op.J)
    for s in S_VALUES:
        work.hit("independent_block_cases")
        T,initial=full_transition(op,8,dep)
        q=grids[r,nu,s]["q"]
        size=len(T)
        matrix=[[(dec(1) if i==j else dec(0))-q*dec(T[i][j])
                 for j in range(size)] for i in range(size)]
        solution=dense_solve(matrix,initial,work)
        observed=q*dec(op.loss)*solution["values"][0]
        expected=cases[r,nu,s,b]["S_h"]
        rec.write(f"blocks/s{slug(s)}.json",{
            "state_size":size,"mass_transition":T,"initial":initial,"q":q,
            "matrix":matrix,"solution":solution,"observed_S":observed,
            "expected_renewal_S":expected,"scaled_error":scaled(observed,expected),
            "computed_l1_residual_amplified":sum(abs(v) for v in solution["residuals"])/(1-q),
            "residual_is_not_a_certified_interval":True})
        rec.require(scaled(observed,expected)<=TOL,"full FIFO block versus renewal mismatch")

def inspect_rejections(rec,work,operators):
    zero=Fraction(0)
    intents=[
        ("refinement_zero",lambda:make_operator(0,zero),{"r":0}),
        ("grid_one",lambda:build_operator(1,Fraction(1,80),zero),{"J":1}),
        ("step_zero",lambda:build_operator(40,zero,zero),{"h":zero}),
        ("step_negative",lambda:build_operator(40,Fraction(-1,80),zero),{"h":Fraction(-1,80)}),
        ("negative_rate",lambda:make_operator(1,Fraction(2)),{"nu":Fraction(2)}),
        ("negative_stay",lambda:build_operator(40,Fraction(1),zero),{"h":Fraction(1)}),
        ("left_support_contact",lambda:deposit_at_x(Fraction(1,10),Fraction(1,20),40),{"x":Fraction(1,10)}),
        ("right_support_contact",lambda:deposit_at_x(Fraction(19,10),Fraction(1,20),40),{"x":Fraction(19,10)}),
        ("laplace_zero",lambda:continuous(Fraction(-1,4),zero,zero,work),{"s":zero}),
        ("laplace_negative",lambda:mode_solution(operators[1,zero],Fraction(-1),work),{"s":Fraction(-1)}),
        ("age_zero",lambda:fifo_impulse(0),{"N":0}),
    ]
    for name,function,parameters in intents:
        work.hit("domain_rejection_attempts")
        rec.write(f"rejections/{name}.intent.json",{"name":name,"parameters":parameters})
        rejected=False
        try:
            result=function()
            row={"name":name,"rejected":False,"unexpected_return_repr":repr(result)}
        except ValueError as error:
            rejected=True
            row={"name":name,"rejected":True,"error_type":type(error).__name__,"message":str(error)}
        rec.write(f"rejections/{name}.result.json",row)
        rec.require(rejected,"admitted invalid parameter: "+name)
        work.hit("domain_rejections_passed")

def convergence_tables(cases):
    result=[]
    fields=("H_error","H_b_error","S_error","S_b_error","bad_S_error_to_correct","bad_S_error_to_zero_wait")
    for nu in NU_VALUES:
        for s in S_VALUES:
            for b in B_VALUES:
                rows=[cases[r,nu,s,b] for r in R_LEVELS]
                groups={}
                for field in fields:
                    values=[row[field] for row in rows]
                    ratios=[None if values[i]==0 else abs(values[i-1]/values[i])
                            for i in range(1,len(values))]
                    groups[field]={"errors":values,"absolute_previous_over_current":ratios}
                result.append({"nu":nu,"s":s,"b":b,"r":R_LEVELS,"fields":groups})
    return result

def science(rec,work):
    rec.journal("exact_deposition",{})
    inspect_deposition(rec,work)
    rec.journal("exact_active_operators",{})
    operators=inspect_operators(rec,work)
    inspect_fifo(rec,work)
    inspect_rejections(rec,work,operators)
    grids,cases={},{}
    for r in R_LEVELS:
        for nu in NU_VALUES:
            for s in S_VALUES:
                key=f"r{r}_{slug(nu)}_{slug(s)}"
                rec.journal("grid_started",{"key":key})
                grid=grid_pair(operators[r,nu],s,rec,work,key)
                grids[r,nu,s]=grid
                for b in B_VALUES:
                    rec.journal("case_started",{"key":key,"b":b})
                    cases[r,nu,s,b]=inspect_case(r,nu,s,b,operators[r,nu],grid,rec,work)
    inspect_dense_blocks(operators,grids,cases,rec,work)
    tables=convergence_tables(cases)
    rec.write("CONVERGENCE_DIAGNOSTICS.json",{
        "scope":"All fixed grids, not a fitted order proof and not a fourfold-ratio pass gate",
        "tables":tables})
    expected={"exact_B3_phase_cases":24,"exact_active_operator_constructions":16,
              "FIFO_unit_pulse_cases":4,"tridiagonal_rhs_solves":96,"mode_root_pair_calls":48,
              "main_case_rows":240,"finite_difference_cases":144,"independent_block_cases":3,
              "dense_block_rhs_solves":3,"domain_rejections_passed":11,"negative_algebra_checks":5}
    rec.write("COVERAGE.json",{"expected":expected,"actual_named_call_counts":work.counts,
                              "grid_pairs":len(grids),"main_rows":len(cases)})
    rec.require(all(work.counts.get(k,0)==v for k,v in expected.items()),"fixed coverage mismatch")
    return {"status":"passed","main_case_rows":len(cases),"grid_pairs":len(grids),
            "node_pair_count":sum(len(v["u0"]) for v in grids.values()),
            "actual_named_call_counts":dict(work.counts),
            "numerical_profile":"Decimal90 reference consistency, not an interval certificate",
            "scope":"Frozen active coefficients and exact queue indexing; not full-model convergence",
            "new_model_or_HIA_or_native_calls":0}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--publication",required=True)
    parser.add_argument("--source-manifest-sha256",required=True)
    parser.add_argument("--output",required=True)
    parser.add_argument("--deadline-ns",required=True,type=int)
    args=parser.parse_args()
    rec=Recorder(args.output)
    work=Work(args.deadline_ns)
    result=None
    try:
        admission=admit(Path(__file__).resolve().parent,Path(args.publication),
                        args.source_manifest_sha256,require_affinity=True)
        remaining=args.deadline_ns-time.monotonic_ns()
        if remaining<=0 or remaining>admission["protocol"]["resources"]["soft_seconds"]*10**9:
            raise ValueError("deadline outside frozen child soft limit")
        rec.write("ADMISSION.json",admission)
        with localcontext() as ctx:
            ctx.prec=90
            ctx.rounding=ROUND_HALF_EVEN
            result=science(rec,work)
    except Exception as error:
        rec.failure(error,dict(work.counts),getattr(work,"current",None))
        result={"status":"failed","error_type":type(error).__name__,"message":str(error),
                "actual_named_call_counts":dict(work.counts),"no_automatic_retry":True}
    result["elapsed_ns"]=time.monotonic_ns()-rec.started_ns
    rec.write("RESULT.json",result)
    rec.seal()
    print(json.dumps(result,sort_keys=True))
    return 0 if result["status"]=="passed" else 2

if __name__=="__main__":
    raise SystemExit(main())
