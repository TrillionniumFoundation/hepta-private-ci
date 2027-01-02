"""Resolve reference cancellation and a candidate tiny-dual arithmetic defect."""
from pathlib import Path
from fractions import Fraction
import copy, hashlib, importlib.util, json, sys
from mpmath import mp
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'source'))
import forest_budget_feedback as candidate
path=HERE.parent/'independent_reference.py'
spec=importlib.util.spec_from_file_location('reference_extreme',path)
reference=importlib.util.module_from_spec(spec);spec.loader.exec_module(reference)
# Explicit sensitivity escalation; frozen 90-digit source is not modified.
reference.PRECISION=240
initial=json.loads((HERE/'RESULT.json').read_text())
resolved=[]
for name in ('zero_fee_dual_1e-100','four_cell_tiny_coupling'):
 row=next(r for r in initial['cases'] if r['name']==name)
 p=row['inputs']['problem']; dual=row['inputs']['dual']
 state=candidate.initial_forest_state(p)
 a=candidate.evaluate_forest_feedback(p,state,dual)
 e=reference.enumerate_reference(p,state,dual)
 c={}
 for key,old in row['comparisons'].items():
  if key.startswith('cell_'):
   left,field=key.split('.');i=int(left.split('_')[1]);x,y=a['cells'][i][field],e['cells'][i][field]
  else: x,y=a[key],e[key]
  c[key]=dict(actual=x,expected_240=y,absolute_error=abs(x-y),relative_error=None if y==0 else abs(x-y)/abs(y))
 resolved.append(dict(name=name,comparisons=c))
variations=[]
original=next(r for r in initial['cases'] if r['name']=='fee_1e-20_dual_1e-80')['inputs']['problem']
for dual in (1e-90,1e-100):
 p=copy.deepcopy(original)
 a=candidate.evaluate_forest_feedback(p,candidate.initial_forest_state(p),dual)
 with mp.workdps(100):
  B=lambda z: mp.mpf(Fraction(z).numerator)/Fraction(z).denominator
  cell=p['cells'][0]; temp=B(p['temperature'])
  F=reference._first_passage(B(cell['beta']),B(cell['diffusion']),B(cell['coordinate']),B(p['duration']))[0]
  factor=mp.exp(-B(p['hit_costs'][0])/temp)
  q=F*factor/(1-F+F*factor);t=B(dual)/temp
  integral=mp.quad(lambda s:s*q*(1-q)*mp.exp(-t*s)/(1-q+q*mp.exp(-t*s))**2,[0,1])
  expected=float(temp*t*t*integral)
 observed=a['constraint_extra_cost']
 variations.append(dict(dual=dual,fee=1e-20,precision=a['counters']['partition_precision_digits'],actual=observed,expected_variance_integral=expected,relative_error=abs(observed-expected)/expected))
result=dict(schema='hcsn-targeted-tiny-fee-review-resolution-v1',formal_panel=False,candidate_mutated=False,reference_source_mutated=False,reference_precision_for_resolved_cases=240,reference_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),resolved=resolved,extra_cost_variations=variations)
(HERE/'RESULT_RESOLVED.json').write_text(json.dumps(result,indent=2))
print(json.dumps({'resolved':[{ 'name':r['name'],'max_relative_error':max((v['relative_error'] or 0) for v in r['comparisons'].values())} for r in resolved],'extra_cost_variations':variations},indent=2))
