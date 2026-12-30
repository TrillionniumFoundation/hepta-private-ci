"""Independent analytic controls for the affine-in-time two-state flow."""
import argparse
from fractions import Fraction
from pathlib import Path
import importlib.util
import hashlib
import json
import sys
import mpmath as mp

HERE=Path(__file__).resolve().parent
REPOSITORY=HERE.parents[2]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,
                    default=REPOSITORY/'research/hcsn_free_boundary_flow_20261230/TIME_FLOW_INDEPENDENT_CONTROLS.json',
                    help='New result file; existing files are never overwritten')
args=parser.parse_args()
target=args.output
if target.exists():
    parser.error(f'output already exists; choose a new location with --output: {target}')
review_source=Path(__file__).resolve()
review_before=review_source.read_bytes()
source=HERE/'flow.py'
source_before=source.read_bytes()
spec=importlib.util.spec_from_file_location('independent_review_timeflow',source)
flow=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=flow
spec.loader.exec_module(flow)
mp.mp.dps=90

def high(x):
    if isinstance(x,Fraction):
        return mp.mpf(x.numerator)/x.denominator
    return mp.mpf(float(x))

def matrix(a,b):
    return [[-a,a],[b,-b]]

def exact_fixed_sum(a0,a1,k,t,p1):
    t,p1,a0,a1,k=map(high,(t,p1,a0,a1,k))
    decay=mp.exp(-k*t)
    return p1*decay+a0*(1-decay)/k+(a1-a0)/t*(t/k-(1-decay)/k**2)

records=[]
for bits in [16,24,52]:
    for n in [1,3,9]:
        p1=1-2**-20
        plan=flow.plan(matrix(.125,.875),matrix(.875,.125),1.5,1e-3,fixed_steps=n)
        result=flow.enclose(plan,[1-p1,p1],bits=bits)
        target1=exact_fixed_sum(.125,.875,1,1.5,p1)
        expected=[1-target1,target1]
        assert all(high(lo)<=truth<=high(hi) for lo,truth,hi in zip(
            result['exact_lower'],expected,result['exact_upper']))
        candidate=flow.propagate(plan,[1-p1,p1])
        error=sum(abs(high(value)-truth) for value,truth in zip(candidate,expected))
        assert error<=high(plan.bound)+mp.mpf('1e-13')
        records.append({'case':'noncommuting_fixed_total_rate','bits':bits,'steps':n,
                        'actual_l1_error':float(error),'freezing_l1_bound':float(plan.bound),
                        'certified_width':result['maximum_coordinate_width']})

for bits in [16,52]:
    for n in [1,4]:
        horizon=mp.mpf('1.5')
        a0,a1,k0,k1=map(mp.mpf,['.125','.75','.5','1.'])
        integrated=k0*horizon+(k1-k0)*horizon/2
        truth1=mp.mpf('.5')*mp.exp(-integrated)+mp.quad(
            lambda t:(a0+(a1-a0)*t/horizon)*mp.exp(
                -(k0*(horizon-t)+(k1-k0)*(horizon*horizon-t*t)/(2*horizon))),
            [0,horizon])
        varying=flow.plan(matrix(.125,.375),matrix(.75,.25),1.5,1e-3,fixed_steps=n)
        assert varying.delta_squared_norm>0 and varying.commutator_norm>0
        result=flow.enclose(varying,[.5,.5],bits=bits)
        assert all(high(lo)<=truth<=high(hi) for lo,truth,hi in zip(
            result['exact_lower'],[1-truth1,truth1],result['exact_upper']))
        candidate=flow.propagate(varying,[.5,.5])
        error=sum(abs(high(value)-truth) for value,truth in zip(candidate,[1-truth1,truth1]))
        assert error<=high(varying.bound)+mp.mpf('1e-13')
        records.append({'case':'varying_total_rate_integrating_factor','bits':bits,'steps':n,
                        'actual_l1_error':float(error),'freezing_l1_bound':float(varying.bound),
                        'certified_width':result['maximum_coordinate_width']})

auto=flow.plan(matrix(.125,.875),matrix(.875,.125),1.5,1e-3)
assert auto.bound<=auto.tolerance
if auto.steps>1:
    previous=flow.plan(matrix(.125,.875),matrix(.875,.125),1.5,1e-3,fixed_steps=auto.steps-1)
    assert previous.bound>previous.tolerance
enclosure=flow.enclose(auto,[.75,.25],bits=24)
truth1=exact_fixed_sum(.125,.875,1,1.5,.25)
assert all(high(lo)<=truth<=high(hi) for lo,truth,hi in zip(
    enclosure['exact_lower'],[1-truth1,truth1],enclosure['exact_upper']))
records.append({'case':'minimal_automatic_steps','steps':auto.steps,'bound':float(auto.bound)})

for bits in [16,52]:
    plan=flow.plan(matrix(.25,.5),matrix(.75,1.5),2.,1e-12)
    assert plan.bound==0 and plan.steps==1
    result=flow.enclose(plan,[.75,.25],bits=bits)
    p1=mp.mpf(1)/3+(mp.mpf(1)/4-mp.mpf(1)/3)*mp.exp(-3)
    assert all(high(lo)<=truth<=high(hi) for lo,truth,hi in zip(
        result['exact_lower'],[1-p1,p1],result['exact_upper']))
    records.append({'case':'commuting_unequal_rates','bits':bits,'bound':0,
                    'width':result['maximum_coordinate_width']})

zero=flow.plan([[0.,0.],[0.,0.]],[[0.,0.],[0.,0.]],.3,1e-12)
result=flow.enclose(zero,[.75,.25],bits=16)
assert all(high(lo)<=truth<=high(hi) for lo,truth,hi in zip(
    result['exact_lower'],[mp.mpf('.75'),mp.mpf('.25')],result['exact_upper']))
records.append({'case':'zero_generator','bound':float(zero.bound)})

rejections={}
for name,callback in [
    ('nonconservative_diagonal',lambda:flow.plan([[-.5,.25],[.5,-.5]],matrix(.5,.5),1.,.01)),
    ('tilted_original_diagonal',lambda:flow.plan([[-.25,.5],[.5,-.5]],matrix(.5,.5),1.,.01)),
    ('inexact_binary64_probability_sum',lambda:flow.enclose(auto,[.1,.9])),
]:
    try:
        callback()
    except ValueError as exc:
        rejections[name]=str(exc)
    else:
        raise AssertionError(name)
assert source.read_bytes()==source_before
assert review_source.read_bytes()==review_before
result={'scope':'Independent two-state affine-rate closed form; source review and directed enclosure controls, not task training',
        'source_sha256':hashlib.sha256(source_before).hexdigest(),
        'independent_review_sha256':hashlib.sha256(review_before).hexdigest(),
        'independent_review_path':str(review_source.relative_to(REPOSITORY)),
        'precision_digits':mp.mp.dps,'positive_controls':len(records),
        'negative_controls':len(rejections),'controls':records,'rejections':rejections,
        'all_passed':True}
target.parent.mkdir(parents=True,exist_ok=True)
with target.open('x',encoding='utf-8') as handle:
    handle.write(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))

