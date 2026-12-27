#!/usr/bin/env python3
"""Exact rational constructed trajectories for drifting asynchronous contractions.
Standard-library only. Writes a fresh directory and preserves all cases.
These are bounded mathematical checks, not model training or a speed benchmark.
"""
import argparse
from datetime import datetime, timezone
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path
import platform
import secrets
import sys
import time

def stamp():
    return datetime.now(timezone.utc).isoformat()

def serial(value):
    if isinstance(value, Q):
        return str(value.numerator) + "/" + str(value.denominator)
    if isinstance(value, dict):
        return {str(k): serial(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(v) for v in value]
    return value

def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(serial(value), stream, ensure_ascii=False, indent=2,
                  sort_keys=True, allow_nan=False)
        stream.write("\n")

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def norm(v, weights):
    return max(abs(a) / w for a, w in zip(v, weights))

def sub(a, b):
    return [x-y for x, y in zip(a, b)]

def mv(a, x):
    return [sum((u*v for u, v in zip(row, x)), Q(0)) for row in a]

def add(a, b):
    return [x+y for x, y in zip(a, b)]

def physical(normalized_matrix, weights):
    return [[Q(v)*weights[i]/weights[j] for j, v in enumerate(row)]
            for i, row in enumerate(normalized_matrix)]

def gain(a, weights):
    return max(sum((abs(v)*weights[j] for j, v in enumerate(row)), Q(0))
               / weights[i] for i, row in enumerate(a))

def triangle(k, half=8):
    r = k % (2*half)
    return r if r <= half else 2*half-r

def specs():
    half = Q(1, 2)
    b = [[Q(1,4), Q(1,8), Q(0)],
         [Q(1,8), Q(1,4), Q(1,8)],
         [Q(0), Q(1,4), Q(1,4)]]
    w = [Q(1), Q(2), Q(3)]
    return [
        dict(id="async_mixed_reads", kind="mixed", valid=True, steps=96,
             weights=w, upper=physical(b,w), alpha=half, H=3,D=2,
             delta=Q(1,64), epsilon=Q(1,256), radius=Q(8), period=16,
             initial=[Q(4),Q(-6),Q(6)],
             purpose="Changing affine weights and fixed points; round-robin updates, mixed stale reads, bounded signed perturbations."),
        dict(id="sharp_linear_drift",kind="linear",valid=True,steps=64,
             weights=[Q(1)],upper=[[half]],alpha=half,H=1,D=0,
             delta=Q(1,16),epsilon=Q(1,32),radius=None,period=None,
             initial=[Q(-3,16)],
             purpose="Exact equality in the synchronous tracking radius; domain is R and the fixed point drifts linearly."),
        dict(id="zero_gain",kind="zero",valid=True,steps=24,
             weights=[Q(1),Q(2)],upper=[[Q(0),Q(0)],[Q(0),Q(0)]],
             alpha=Q(0),H=2,D=3,delta=Q(1,8),epsilon=Q(1,64),
             radius=Q(4),period=8,initial=[Q(2),Q(-3)],
             purpose="alpha=0 edge, retained-coordinate drift, H>1 and startup reads clamped to time 0."),
        dict(id="static_delay_pointwise",kind="pointwise",valid=True,steps=6,
             weights=[Q(1)],upper=[[half]],alpha=half,H=1,D=2,
             delta=Q(0),epsilon=Q(0),radius=Q(1),period=1,initial=[Q(1)],
             purpose="Valid tracking theorem but e_(t+L)<=alpha*e_t is false; the contraction is a window-envelope statement."),
        dict(id="alternating_fixed_points",kind="alternating",valid=True,steps=8,
             weights=[Q(1)],upper=[[half]],alpha=half,H=1,D=0,
             delta=Q(2),epsilon=Q(0),radius=Q(2),period=2,initial=[Q(4,3)],
             purpose="F_even=x/2, F_odd=x/2+1: exact 4/3,2/3 cycle, no common fixed point."),
        dict(id="counterexample_unfair",kind="unfair",valid=False,steps=12,
             weights=[Q(1),Q(1)],upper=[[half,Q(0)],[Q(0),half]],
             alpha=half,H=2,D=0,delta=Q(0),epsilon=Q(0),
             radius=Q(1),period=1,initial=[Q(1),Q(1)],
             expected_failed_assumption="fairness",
             purpose="Only coordinate 0 ever updates. Coordinate 1 stays at 1 forever."),
        dict(id="counterexample_unbounded_delay",kind="old_read",valid=False,steps=12,
             weights=[Q(1)],upper=[[half]],alpha=half,H=1,D=1,
             delta=Q(0),epsilon=Q(0),radius=Q(1),period=1,initial=[Q(1)],
             expected_failed_assumption="read_delay",
             purpose="All updates keep reading x_0; actual delay is unbounded and state stays at 1/2."),
        dict(id="counterexample_unbounded_drift",kind="rapid",valid=False,steps=10,
             weights=[Q(1)],upper=[[half]],alpha=half,H=1,D=0,
             delta=Q(0),epsilon=Q(0),radius=None,period=None,initial=[Q(0)],
             expected_failed_assumption="fixed_point_drift",
             purpose="F_t=x/2+2^t, p_t=2^(t+1); no finite uniform drift bound. Tracking error diverges.")
    ]

def fixed_point(case, t):
    kind, w = case["kind"], case["weights"]
    if kind == "mixed":
        q = [Q(triangle(t),64), -Q(triangle(t+3),128),
             Q(triangle(t+7),256)]
        return [q[i]*w[i] for i in range(3)]
    if kind == "linear":
        return [Q(t,16)]
    if kind == "zero":
        return [Q(triangle(t,4),8), -Q(triangle(t+1,4),16)*w[1]]
    if kind == "alternating":
        return [Q(2*(t%2))]
    if kind == "rapid":
        return [Q(2**(t+1))]
    return [Q(0) for _ in w]

def affine_map(case, t):
    a = [row[:] for row in case["upper"]]
    if case["kind"] == "mixed" and t % 2:
        a = [[v/2 for v in row] for row in a]
    p = fixed_point(case,t)
    b = sub(p,mv(a,p))
    return dict(t=t, matrix=a, intercept=b, fixed_point=p)

def map_difference_bound(case, t):
    m0,m1=affine_map(case,t),affine_map(case,t+1)
    da=[[b-a for a,b in zip(r0,r1)] for r0,r1 in zip(m0["matrix"],m1["matrix"])]
    db=sub(m1["intercept"],m0["intercept"])
    w,radius=case["weights"],case["radius"]
    if radius is None:
        if any(v for row in da for v in row):
            return None
        return norm(db,w)
    return max((abs(db[i])+sum((abs(v)*radius*w[j]
                    for j,v in enumerate(row)),Q(0)))/w[i]
               for i,row in enumerate(da))

def uniform_nu(case):
    if case["period"] is not None:
        return max(map_difference_bound(case,t) for t in range(case["period"]))
    if case["kind"] == "linear":
        return map_difference_bound(case,0)
    return None

def updated(case,k):
    if case["kind"] in ("mixed","zero"):
        return [k%len(case["weights"])]
    if case["kind"] == "unfair":
        return [0]
    return list(range(len(case["weights"])))

def reads(case,k,i):
    d=len(case["weights"])
    if case["kind"] in ("mixed","zero"):
        return [max(0,k-((k+2*j+i)%(case["D"]+1))) for j in range(d)]
    if case["kind"] == "pointwise":
        return [[0,1,2,1,4,4][k]]
    if case["kind"] == "old_read":
        return [0]
    return [k for _ in range(d)]

def error_vector(case,k,active):
    w=case["weights"]
    result=[Q(0) for _ in w]
    for i in active:
        sign=-1 if case["kind"] == "linear" else (1 if (k+i)%2 == 0 else -1)
        result[i]=sign*case["epsilon"]*w[i]
    return result

def inside(case,x):
    r=case["radius"]
    return r is None or norm(x,case["weights"]) <= r

def map_invariant(case,m,include_error=False):
    r,w=case["radius"],case["weights"]
    if r is None:
        return True
    extra=case["epsilon"] if include_error else Q(0)
    return all(abs(m["intercept"][i])+
               sum((abs(v)*r*w[j] for j,v in enumerate(row)),Q(0))+
               extra*w[i] <= r*w[i] for i,row in enumerate(m["matrix"]))

def generate(case):
    n,d=case["steps"],len(case["weights"])
    maps=[affine_map(case,t) for t in range(n+1)]
    xs=[case["initial"][:]]
    transitions=[]
    for k in range(n):
        active=updated(case,k)
        eta=error_vector(case,k,active)
        row_reads={}
        current=xs[-1][:]
        m=maps[k]
        for i in active:
            times=reads(case,k,i)
            row_reads[str(i)]=times
            vector=[xs[s][j] for j,s in enumerate(times)]
            current[i]=sum((a*v for a,v in zip(m["matrix"][i],vector)),Q(0))+m["intercept"][i]+eta[i]
        transitions.append(dict(k=k,map_index=k,updated=active,
                                read_indices=row_reads,update_error=eta))
        xs.append(current)
    w,alpha=case["weights"],case["alpha"]
    delta,epsilon=case["delta"],case["epsilon"]
    L=case["H"]+case["D"]
    B=(case["H"]+alpha*case["D"])*delta+epsilon
    radius=B/(1-alpha)
    errors=[norm(sub(x,m["fixed_point"]),w) for x,m in zip(xs,maps)]
    excess=[max(Q(0),e-radius) for e in errors]
    initial_envelope=max(excess[:L])
    states=[]
    recurrence=[]
    for t,(x,m,e,z) in enumerate(zip(xs,maps,errors,excess)):
        state=dict(t=t,state=x,fixed_point=m["fixed_point"],
                   tracking_error=e,positive_excess=z,
                   transient_rhs=radius+(alpha**(t//L))*initial_envelope)
        if t>=L-1:
            state["rolling_excess_envelope"]=max(excess[t-L+1:t+1])
        states.append(state)
        if t>=L:
            window=max(errors[t-L:t])
            rhs=alpha*window+B
            recurrence.append(dict(t=t,window_start=t-L,window_end=t-1,
                                   window_error_max=window,lhs=e,rhs=rhs,
                                   slack=rhs-e,holds=e<=rhs))
    envelopes=[]
    for t in range(L-1,n-L+1):
        left=max(excess[t+1:t+L+1])
        right=alpha*max(excess[t-L+1:t+1])
        envelopes.append(dict(t=t,next_t=t+L,lhs=left,rhs=right,
                              slack=right-left,holds=left<=right))
    failures={name:[] for name in
              ("fairness","read_delay","fixed_point_drift","gain",
               "map_fixed_point","map_invariance","actual_domain",
               "update_error","current_map")}
    for start in range(n-case["H"]+1):
        covered=set()
        for tr in transitions[start:start+case["H"]]:
            covered.update(tr["updated"])
        if covered!=set(range(d)):
            failures["fairness"].append(start)
    for tr in transitions:
        k=tr["k"]
        if tr["map_index"]!=k:
            failures["current_map"].append(k)
        if norm(tr["update_error"],w)>epsilon:
            failures["update_error"].append(k)
        for i,times in tr["read_indices"].items():
            if any(s<0 or s>k or k-s>case["D"] for s in times):
                failures["read_delay"].append(dict(k=k,coordinate=i,times=times))
    for t,m in enumerate(maps):
        if gain(m["matrix"],w)>alpha or any(abs(v)>case["upper"][i][j]
                for i,row in enumerate(m["matrix"]) for j,v in enumerate(row)):
            failures["gain"].append(t)
        if add(mv(m["matrix"],m["fixed_point"]),m["intercept"])!=m["fixed_point"]:
            failures["map_fixed_point"].append(t)
        if not map_invariant(case,m):
            failures["map_invariance"].append(t)
        if not inside(case,xs[t]):
            failures["actual_domain"].append(t)
        if t<n and norm(sub(maps[t+1]["fixed_point"],m["fixed_point"]),w)>delta:
            failures["fixed_point_drift"].append(t)
    assumptions_hold=all(not v for v in failures.values())
    transient_holds=all(row["tracking_error"]<=row["transient_rhs"] for row in states)
    nuance={}
    if case["kind"] == "pointwise":
        nuance=dict(t=3,L=L,error_t=errors[3],error_t_plus_L=errors[6],
                    alpha_times_error_t=alpha*errors[3],
                    pointwise_contraction_is_false=errors[6]>alpha*errors[3],
                    window_statement_holds=all(x["holds"] for x in envelopes))
    if case["kind"] == "alternating":
        nuance=dict(two_cycle_exact=all(xs[t]==xs[t+2] for t in range(n-1)),
                    consecutive_states_differ=all(xs[t]!=xs[t+1] for t in range(n)),
                    no_common_fixed_point=maps[0]["fixed_point"]!=maps[1]["fixed_point"],
                    cycle_values=[xs[0][0],xs[1][0]])
    if case["kind"] == "linear":
        nuance=dict(radius_attained_at_every_time=all(e==radius for e in errors),
                    signed_error=sub(xs[-1],maps[-1]["fixed_point"]),
                    uniform_map_difference=uniform_nu(case),
                    no_static_limit_claim=True)
    if case["kind"] == "unfair":
        nuance=dict(second_coordinate_remains_one=all(x[1]==1 for x in xs))
    if case["kind"] == "old_read":
        nuance=dict(state_remains_half_after_first_update=all(x[0]==Q(1,2) for x in xs[1:]))
    if case["kind"] == "rapid":
        exact=[Q(4,3)*2**t+Q(2,3)/2**t for t in range(n+1)]
        nuance=dict(exact_divergent_error_formula="(4/3)*2^t+(2/3)*2^(-t)",
                    formula_matches_all_rows=exact==errors,
                    infinite_extension_has_no_uniform_finite_delta=True)
    nu=uniform_nu(case)
    result=dict(schema="hepta.circuit.drifting-map.exact-trajectory.v1",
        specification=case,
        theorem=dict(L=L,B=B,tracking_radius=radius,
                     initial_positive_excess_envelope=initial_envelope,
                     uniform_map_difference_nu=nu,
                     fixed_point_drift_from_nu=None if nu is None else nu/(1-alpha),
                     radius_from_nu=None if nu is None else
                        (case["H"]+alpha*case["D"])*nu/(1-alpha)**2+epsilon/(1-alpha),
                     nu_fixed_point_bound_holds=None if nu is None else all(norm(sub(maps[t+1]["fixed_point"],maps[t]["fixed_point"]),w)<=nu/(1-alpha) for t in range(n))),
        maps=maps,transitions=transitions,states=states,
        recurrence_checks=recurrence,rolling_envelope_checks=envelopes,
        assumption_failures=failures,
        checks=dict(assumptions_hold_on_recorded_horizon=assumptions_hold,
            recurrence_all_hold=all(x["holds"] for x in recurrence),
            rolling_envelope_all_hold=all(x["holds"] for x in envelopes),
            transient_all_hold=transient_holds,
            maps_preserve_box_even_with_any_bounded_error=all(map_invariant(case,m,True) for m in maps),
            valid_theorem_case=case["valid"]),
        constructive_observation=nuance)
    expected=assumptions_hold and result["checks"]["recurrence_all_hold"] and result["checks"]["rolling_envelope_all_hold"] and transient_holds
    if not case["valid"]:
        expected=not assumptions_hold and bool(failures[case["expected_failed_assumption"]])
    if case["kind"]=="pointwise":
        expected=expected and nuance["pointwise_contraction_is_false"]
    if case["kind"]=="alternating":
        expected=expected and nuance["two_cycle_exact"] and nuance["no_common_fixed_point"]
    if case["kind"]=="linear":
        expected=expected and nuance["radius_attained_at_every_time"]
    result["expected_behavior_passed"]=expected
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    root=Path(args.output).resolve()
    root.mkdir(parents=True,exist_ok=False)
    began=stamp()
    clock=time.perf_counter_ns()
    sources={name:dict(sha256=digest(Path(__file__).with_name(name)),
                      bytes=Path(__file__).with_name(name).stat().st_size)
             for name in ("experiment.py","verify_results.py")}
    cases=specs()
    run_id="f83-drift-tracking-mac-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")+"-"+secrets.token_hex(4)
    plan=dict(schema="hepta.circuit.drifting-map.plan.v1",run_id=run_id,
        start_utc=began,report_timezone="America/New_York",random_sampling=False,
        identities="All trajectories are new deterministic mathematical constructions; no data from the old seven gain tests.",
        exact_math="fractions.Fraction; every mathematical rational is stored numerator/positive-denominator",
        cases=cases,source_files=sources,
        schedule_scope="Periodic round robin or all-coordinate schedules continue forever. Finite special delay schedule is continued with current reads. Explicit invalid cases intentionally violate named hypotheses.",
        no_new_model=True,no_training=True,no_latency_benchmark=True)
    write(root/"PLAN.json",plan)
    summaries=[]
    for case in cases:
        result=generate(case)
        path=root/"trajectories"/(case["id"]+".json")
        write(path,result)
        summaries.append(dict(id=case["id"],valid_theorem_case=case["valid"],
            steps=case["steps"],states=len(result["states"]),L=result["theorem"]["L"],
            alpha=case["alpha"],delta=case["delta"],epsilon=case["epsilon"],
            radius=result["theorem"]["tracking_radius"],
            recurrence_checks=len(result["recurrence_checks"]),
            envelope_checks=len(result["rolling_envelope_checks"]),
            named_failed_assumptions=[k for k,v in result["assumption_failures"].items() if v],
            expected_behavior_passed=result["expected_behavior_passed"],
            constructive_observation=result["constructive_observation"],
            path=str(path.relative_to(root))))
    ok=all(s["expected_behavior_passed"] for s in summaries)
    summary=dict(schema="hepta.circuit.drifting-map.summary.v1",run_id=run_id,
        all_expected_behaviors_passed=ok,cases=summaries,
        valid_case_count=sum(c["valid"] for c in cases),
        intentionally_invalid_counterexample_count=sum(not c["valid"] for c in cases),
        total_transitions=sum(c["steps"] for c in cases),
        total_state_rows=sum(s["states"] for s in summaries),
        inference_limit="Finite exact trajectories check algebra and indexing for these declared constructions. The proof supplies the general theorem. Real Cell gains, drift, scheduling, domain invariance and usefulness were not certified.",
        new_training=False)
    write(root/"SUMMARY.json",summary)
    run=dict(schema="hepta.circuit.drifting-map.run.v1",run_id=run_id,
        started_utc=began,finished_utc=stamp(),elapsed_ns=time.perf_counter_ns()-clock,
        python=sys.version,executable=sys.executable,platform=platform.platform(),
        argv=[sys.executable]+sys.argv,source_files=sources,
        output_directory=str(root),expected_process_exit_code=0 if ok else 1,
        duration_scope="Generation, exact arithmetic checks and result serialization through SUMMARY; excludes service transport and final receipt/manifest writes.",
        new_training=False)
    write(root/"RUN.json",run)
    entries=[]
    for path in sorted(root.rglob("*")):
        if path.is_file():
            entries.append(dict(path=str(path.relative_to(root)),bytes=path.stat().st_size,sha256=digest(path)))
    write(root/"ARTIFACT_INVENTORY.json",
          dict(schema="hepta.circuit.drifting-map.inventory.v1",run_id=run_id,
               self_excluded=True,files=entries))
    print(json.dumps(serial(dict(run_id=run_id,all_expected_behaviors_passed=ok,
             valid_cases=summary["valid_case_count"],
             invalid_counterexamples=summary["intentionally_invalid_counterexample_count"],
             transitions=summary["total_transitions"],state_rows=summary["total_state_rows"],
             elapsed_ns=run["elapsed_ns"])),sort_keys=True),flush=True)
    return 0 if ok else 1

if __name__=="__main__":
    sys.exit(main())
