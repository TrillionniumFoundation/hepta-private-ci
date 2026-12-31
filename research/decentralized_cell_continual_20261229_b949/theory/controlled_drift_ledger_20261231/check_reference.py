"""Finite semantic controls: actual distances between supplied binary laws."""
from dataclasses import replace
from fractions import Fraction
import json
import sys
import time
import drift_reference as D

calls = {"advance":0,"radius":0}
def advance(rows,steps):
    calls["advance"] += 1
    return D.advance(rows,steps)
def radius(row,comparison):
    calls["radius"] += 1
    return D.radius(row,comparison)
def comparison(row):
    return D.Comparison(row.row_id,row.outcomes,row.samples,row.radius_bits,0,0,0)
def update(row):
    return D.Update(row.row_id,row.samples,row.radius_bits,0)
def refuse(call):
    try: call()
    except ValueError: return
    raise AssertionError("invalid input accepted")

started=time.perf_counter()
if not __debug__ or sys.flags.optimize != 0:
    raise RuntimeError("control assertions must be enabled")
base=D.Row(7,2,10,3,16)
out=advance((base,),(D.Update(7,11,3,1),))[0]
assert out==D.Row(7,2,11,3,27)
assert radius(out,comparison(out))==(3,8,True)
anchors={"new_sample_units":out.drift_units,"exact_drift":str(Fraction(27,88)),
         "outward_radius":[3,8]}
other=D.Row(9,2,4,3,2)
before=(base,other)
assert advance(before,(D.Update(7,10,3,1),D.Update(9,5,3,2)))==(
    replace(base,drift_units=26),replace(other,samples=5,drift_units=12))
assert before==(base,other)
sat=replace(base,drift_units=80)
for n in (11,12):sat=advance((sat,),(replace(update(sat),next_samples=n),))[0]
assert sat==D.Row(7,2,12,3,80) and radius(sat,comparison(sat))==(7,8,True)
empty=replace(base,samples=0,drift_units=0)
assert radius(empty,comparison(empty))==(8,8,False)
single=replace(empty,outcomes=1)
assert radius(single,comparison(single))==(0,8,True)
q=1<<20
large=D.Row(7,16,10**9-1,20,(10**9-1)*q)
large=advance((large,),(D.Update(7,10**9,20,q),))[0]
assert large.drift_units==10**9*q and radius(large,comparison(large))==(q,q,False)
refusals=0
badrows=[replace(base,outcomes=0),replace(base,outcomes=17),
         replace(base,radius_bits=21),replace(base,samples=10**9+1),
         replace(base,drift_units=81),replace(base,row_id=True)]
for bad in badrows:refuse(lambda:advance((bad,),(update(bad),)));refusals+=1
badsteps=[D.Update(8,10,3,0),D.Update(7,10,4,0),D.Update(7,9,3,0),
          D.Update(7,12,3,0),D.Update(7,10**9+1,3,0),D.Update(7,10,3,9)]
for bad in badsteps:refuse(lambda:advance((base,),(bad,)));refusals+=1
for rows,steps in [((),()),((base,),()),((base,base),(update(base),update(base))),
                   (before,(D.Update(7,11,3,0),D.Update(9,5,3,0))),
                   (before,(D.Update(7,11,3,0),D.Update(9,4,3,9)))]:
    refuse(lambda:advance(rows,steps));refusals+=1
for row,comp in [(single,replace(comparison(single),samples=1)),
                 (single,replace(comparison(single),candidate_numerator=9)),
                 (base,replace(comparison(base),proxy_numerator=9)),
                 (base,replace(comparison(base),statistical_numerator=True))]:
    refuse(lambda:radius(row,comp));refusals+=1
assert before==(base,other)
comp=replace(comparison(base),statistical_numerator=1,candidate_numerator=1,proxy_numerator=2)
assert radius(base,comp)==(6,8,True)
assert radius(base,replace(comp,proxy_numerator=8))==(8,8,False)
assert base==D.Row(7,2,10,3,16)
def visit(row,law,history,depth):
    if depth==0:return (0,1)
    prefixes=leaves=0
    for sampled in (0,1):
        for nextlaw in range(5):
            h=history+(law,) if sampled else history
            new=advance((row,),(D.Update(7,row.samples+sampled,2,abs(nextlaw-law)),))[0]
            actual_distance_sum=sum(abs(nextlaw-old) for old in h)
            assert actual_distance_sum<=new.drift_units<=4*new.samples
            if new.samples:
                num,den,_=radius(new,comparison(new))
                assert den==4 and num*new.samples>=abs(nextlaw*new.samples-sum(h))
            a,b=visit(new,nextlaw,h,depth-1)
            prefixes+=1+a;leaves+=b
    return prefixes,leaves
prefixes=leaves=0
for law in range(5):
    a,b=visit(D.Row(7,2,0,2,0),law,(),4);prefixes+=a;leaves+=b
assert (prefixes,leaves)==(55550,50000)
# Omitting an unsampled law change is an explicit false bound.
naive_old_units=0
true_distance_after_unsampled_flip=4
assert naive_old_units<true_distance_after_unsampled_flip
proper=advance((D.Row(7,2,1,2,0),),(D.Update(7,1,2,4),))[0]
assert proper.drift_units==4
print(json.dumps({"status":"passed","anchors":anchors,"refusal_cases":refusals,
    "binary_law_prefixes":prefixes,"complete_law_paths":leaves,"calls":calls,
    "negative_unsampled_control_detected":True,"max_update_sum_below_2_power_51":
       (10**9-1)*q+10**9*q<2**51,"rust_tests_executed":0,"model_calls":0,
    "sampling_experiments":0,"elapsed_seconds":time.perf_counter()-started,
    "scope":"Exact arithmetic and finite path invariant only; no true-law drift estimate or statistical data."}))

