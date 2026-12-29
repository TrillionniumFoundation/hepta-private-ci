"""Deterministic exact-arithmetic review; no production code or cloud operation."""
from pathlib import Path
from fractions import Fraction
import hashlib
import json
import platform
import random
import time
import reference as r

ROOT = Path(__file__).resolve().parent
SEED = 2026122940
started = time.perf_counter()
digest = hashlib.sha256()
checks = []
witnesses = {}

def record_case(state, drive, tau, dt):
    actual, detail = r.step_q40(state, drive, tau, dt, details=True)
    oracle = r.fraction_reference_step(state, drive, tau, dt)
    assert actual == oracle, (state, drive, tau, dt, actual, oracle)
    exact = Fraction(tau*state+dt*drive*r.F, tau+dt)
    assert abs(Fraction(actual)-exact) <= Fraction(1,2)
    digest.update(json.dumps([state,drive,tau,dt,actual],separators=(",",":")).encode()+b"\n")
    return detail

states = [-r.STATE_LIMIT, -r.STATE_LIMIT+1, -r.F-1, -r.F, -r.F+1,
          -3, -1, 0, 1, 3, r.F-1, r.F, r.F+1, r.STATE_LIMIT-1, r.STATE_LIMIT]
drives = [-r.H,-r.H+1,-1,0,1,r.H-1,r.H]
count = 0
for tau in [1,2,3,65537,1<<36,r.TAU_MAX]:
    for dt in sorted({1,2,tau,tau+1,r.U64_MAX-tau,r.U64_MAX-1,r.U64_MAX}):
        for state in states:
            for drive in drives:
                record_case(state,drive,tau,dt);count += 1
checks.append(dict(name="boundary_full_fraction_oracle",cases=count,passed=True,
                   domain="arithmetic superset includes dt=u64max; owner with positive prior clock permits at most u64max-1"))
rng = random.Random(SEED)
for i in range(2048):
    state=rng.randrange(-r.STATE_LIMIT,r.STATE_LIMIT+1)
    drive=rng.randrange(-r.H,r.H+1)
    tau=rng.randrange(1,r.TAU_MAX+1)
    dt=rng.randrange(1,(2*r.TAU_MAX if i%2 else r.U64_MAX)+1)
    record_case(state,drive,tau,dt)
checks.append(dict(name="seeded_full_fraction_oracle",cases=2048,seed=SEED,passed=True))
invalid=[(r.STATE_LIMIT+1,0,1,1),(-r.STATE_LIMIT-1,0,1,1),(0,r.H+1,1,1),
         (0,0,0,1),(0,0,r.TAU_MAX+1,1),(0,0,1,0),(0,0,1,r.U64_MAX+1),(False,0,1,1)]
for values in invalid:
    try:r.step_q40(*values)
    except ValueError:pass
    else:raise AssertionError(("invalid input admitted",values))
checks.append(dict(name="domain_rejections",cases=len(invalid),passed=True))

# Exact negative midpoint and explicit distinction from shifting negatives.
x,detail=r.step_q40(-3,0,1,1,details=True)
assert x == -2 and r.trunc_zero(-3,2) == -1
witnesses["negative_midpoint"]={"state":-3,"drive_q24":0,"tau":1,"dt":1,
    "rne_after":x,"incorrect_truncation":-1,"intermediate":detail}
assert r.project_trunc_q24(-1)==0 and (-1 >> 40)==-1 and r.project_rne_q24(-1)==0
witnesses["negative_projection_shift"]={"internal_state":-1,"trunc_q24":0,"arithmetic_shift":-1,"rne_q24":0}
# This odd-base tie is a generic helper counterexample, outside D=d*2^40.
assert round(Fraction(3,2))==2 and 1+round(Fraction(1,2))==1
witnesses["whole_base_parity_generic_only"]={"base_translation":1,"fractional_term":"1/2",
    "round_whole":2,"translate_rounded_fraction":1,
    "not_a_legal_q40_drive":True,"reason":"every legal scaled drive is even"}
checks.append(dict(name="signed_floor_midpoint_and_projection_counterexamples",passed=True))

# The original complete numerator overflows i128 even though final state is legal.
safe,detail=r.step_q40(r.STATE_LIMIT,r.H,r.TAU_MAX,r.U64_MAX,details=True)
full_numerator=(r.TAU_MAX+r.U64_MAX)*r.STATE_LIMIT
assert full_numerator > r.I128_MAX and safe==r.STATE_LIMIT
assert r.STATE_LIMIT==1<<67
witnesses["wide_clock_and_endpoint"]={"state_limit":r.STATE_LIMIT,"state_is_exactly_2_pow_67":True,
    "tau":r.TAU_MAX,"dt":r.U64_MAX,"denominator":detail["denominator"],
    "denominator_exceeds_u64":detail["denominator"]>r.U64_MAX,
    "full_numerator_bits":full_numerator.bit_length(),"full_numerator_overflows_i128":True,
    "bounded_numerator":detail["numerator"],"after":safe}
checks.append(dict(name="inclusive_endpoint_and_rearranged_overflow_bound",passed=True))

# Finite legal histories generate two distinct fixed points under identical input.
initial=r.F
reached=r.step_q40(initial,0,2,2*r.F-2)
assert reached==1 and 1+2*r.F-2 < r.U64_MAX
assert r.step_q40(1,0,2,1)==1 and r.step_q40(0,0,2,1)==0
witnesses["reachable_noncontraction"]={"tau":2,"first_drive_q24":1,"initial_state":initial,
    "second_drive_q24":0,"second_dt":2*r.F-2,"second_state":1,
    "later_drive_q24":0,"later_dt":1,"fixed_states":[0,1],
    "both_reachable_from_legal_integer_drive_initialization":True}
fixed_count=0
for tau in [1,2,3,4,127,r.TAU_MAX]:
    for dt in [1,2,tau,tau+1]:
        gaps={-2,-1,0,1,2,-(tau+dt)//(2*dt), (tau+dt)//(2*dt)}
        center=(tau+dt)//(2*dt)
        gaps.update(range(center-2,center+3));gaps.update(range(-center-2,-center+3))
        for gap in gaps:
            observed=r.step_q40(gap,0,tau,dt)==gap
            assert observed==r.fixed_gap_condition(gap,0,tau,dt)
            fixed_count += 1
dead_gap=r.TAU_MAX//2
dead_state=r.F-dead_gap
assert r.step_q40(dead_state,1,r.TAU_MAX,1)==dead_state
assert r.project_trunc_q24(dead_state)==0 and r.project_rne_q24(dead_state)==1
witnesses["q24_truncation_still_hides_unit_drive"]={"drive_q24":1,"tau":r.TAU_MAX,"dt":1,
    "fixed_internal_state":dead_state,"internal_gap":dead_gap,"gap_q24_exact":str(Fraction(dead_gap,r.F)),
    "trunc_output_q24":0,"rne_output_q24":1}
checks.append(dict(name="fixed_point_condition_and_reachable_counterexample",cases=fixed_count,passed=True))

# Variable positive clock intervals: exact unquantized reference and exact bound.
trajectory_cases=0
for i in range(12):
    tau=rng.randrange(1,r.TAU_MAX+1)
    initial_drive=rng.randrange(-r.H,r.H+1)
    state=initial_drive*r.F
    exact=Fraction(initial_drive)
    bound=Fraction(0)
    clock=1
    for step in range(48):
        drive=rng.randrange(-r.H,r.H+1);dt=rng.randrange(1,1_000_001)
        clock+=dt;assert clock<=r.U64_MAX
        a=Fraction(tau,tau+dt)
        exact=a*exact+(1-a)*drive
        bound=a*bound+Fraction(1,2*r.F)
        state=r.step_q40(state,drive,tau,dt)
        assert abs(Fraction(state,r.F)-exact)<=bound<=r.uniform_error_bound()
        trajectory_cases+=1
checks.append(dict(name="exact_variable_step_error_recurrence",cases=trajectory_cases,passed=True))

# Original V1 macro-stall, with actual Q40 progression and first visible ticks.
state=0;v1=0;first_rne=None;first_trunc=None;retained={}
for n in range(1,10001):
    state=r.step_q40(state,1<<24,r.TAU_MAX,1)
    v1=r.step_v1(v1,1<<24,r.TAU_MAX,1)
    assert v1==0
    if first_rne is None and r.project_rne_q24(state)!=0:first_rne=n
    if first_trunc is None and r.project_trunc_q24(state)!=0:first_trunc=n
    if n in [1,2574,2575,5149,5150,10000]:
        retained[n]=state
assert first_rne is not None and first_trunc is not None
a=Fraction(r.TAU_MAX,r.TAU_MAX+1)
for n,value in retained.items():
    z=Fraction(1<<24)*(1-a**n)
    actual_error=abs(Fraction(value,r.F)-z)
    bound=r.constant_gap_bound(0,r.TAU_MAX,1,n) # E*(1-a**n)
    assert actual_error<=bound
    retained[n]={"state":value,"trunc_output":r.project_trunc_q24(value),
                 "rne_output":r.project_rne_q24(value),
                 "exact_error_within_bound":True,"reference_numerator_bits":z.numerator.bit_length(),
                 "reference_denominator_bits":z.denominator.bit_length()}
witnesses["macro_stall_progress"]={"tau":r.TAU_MAX,"dt":1,"drive_q24":1<<24,"initial_state":0,
    "simulated_ticks":10000,"v1_state_after":v1,"first_visible_rne_tick":first_rne,
    "first_visible_trunc_tick":first_trunc,"selected_exact_fraction_checks":retained}
checks.append(dict(name="v1_macro_stall_and_actual_q40_visible_progress",cases=10000,passed=True))

# Uniform target-output certificate using Bernoulli blocks, no huge exponentiation.
error=r.uniform_error_bound()
assert error<Fraction(1,25) and error<Fraction(1,2)
max_gap=2*r.H
blocks=30
upper_after_blocks=error+Fraction(max_gap,1<<blocks)
assert upper_after_blocks<Fraction(1,2)
witnesses["constant_drive_rne_output_certificate"]={"uniform_error_q24_exact":str(error),
    "uniform_error_q24_approx":float(error),"maximum_initial_gap_q24":max_gap,"blocks":blocks,
    "ticks_per_block":"ceil(tau/dt)","bernoulli_condition":"ceil(tau/dt)*dt >= tau",
    "gap_bound_q24_exact":str(upper_after_blocks),"strictly_below_half":True,
    "maximum_ticks_at_dt_1":blocks*r.TAU_MAX,
    "requires_sufficient_remaining_u64_clock_horizon":True,
    "bound_includes_quantization_not_continuous_time_discretization_error":True}
checks.append(dict(name="constant_drive_visible_rne_output_condition",passed=True))

out={"schema":"hepta.temporal-q40-rne.math-review.v1","python":platform.python_version(),
    "prototype_only":True,"production_or_v1_modified":False,"source_commit":"380dc7fabb66e6516cfb79bb6a2a55d2039009fe",
    "source_sha256":{p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in ["reference.py","verify.py"]},
    "checks":checks,"all_passed":all(c["passed"] for c in checks),"witnesses":witnesses,
    "scalar_oracle_transcript_sha256":digest.hexdigest(),"elapsed_seconds":time.perf_counter()-started}
(ROOT/"RESULTS.json").write_text(json.dumps(out,indent=2)+"\n")
print(json.dumps({"all_passed":out["all_passed"],"checks":checks,"macro_progress":witnesses["macro_stall_progress"],
                  "uniform_error":str(error),"elapsed_seconds":out["elapsed_seconds"]}))
