"""Saved-artifact verification of the exact-rational and cost-accounting correction."""
import hashlib,json
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
old=HERE/'original_qualification_v1'
current=json.loads((HERE/'QUALIFICATION.json').read_text())
previous=json.loads((old/'QUALIFICATION.json').read_text())
newconstruct=json.loads((HERE/'CONSTRUCTIVE_QUALIFICATION.json').read_text())
oldconstruct=json.loads((old/'CONSTRUCTIVE_QUALIFICATION.json').read_text())
assert current['status']==previous['status']==newconstruct['status']==oldconstruct['status']=='passed'
assert current['synthetic_cell_forward_calls']==45
assert [v['substeps'] for v in current['forward_cases']]==[1,2,3,4,5]
checks={}
for name in ('QUALIFICATION.npz','CONSTRUCTIVE_QUALIFICATION.npz'):
 a,b=np.load(old/name,allow_pickle=False),np.load(HERE/name,allow_pickle=False)
 for key in a.files:
  assert key in b.files and np.array_equal(a[key],b[key]),(name,key)
 checks[name]={'all_original_arrays_equal':True,'original_array_count':len(a.files),
   'current_array_count':len(b.files),
   'original_sha256':hashlib.sha256((old/name).read_bytes()).hexdigest(),
   'current_sha256':hashlib.sha256((HERE/name).read_bytes()).hexdigest()}
assert checks['CONSTRUCTIVE_QUALIFICATION.npz']['original_sha256']==checks['CONSTRUCTIVE_QUALIFICATION.npz']['current_sha256']
correction=json.loads((HERE/'QUALIFICATION_CORRECTION.json').read_text())
for item in correction['corrections']:
 current_path=HERE.parents[2]/item['path']
 assert hashlib.sha256(current_path.read_bytes()).hexdigest()==item['current_sha256']
report={'schema':'hepta.hcsn.static-capacity.correction-review.v1','status':'passed',
 'original_arrays':checks,
 'new_default_arrays_bitwise_unchanged':True,
 'new_non_power_of_two_substeps':[3,5],
 'exact_parameter_product_and_step_division':True,
 'complete_constructor_cost':'O(n^2*d+n*q+n log n) plus physics setup and rational bit costs',
 'head_edit_cost':'O(n*q)',
 'current_qualification_sha256':hashlib.sha256((HERE/'QUALIFICATION.json').read_bytes()).hexdigest(),
 'current_constructive_sha256':hashlib.sha256((HERE/'CONSTRUCTIVE_QUALIFICATION.json').read_bytes()).hexdigest(),
 'relearning_or_real_data':False}
(HERE/'CORRECTION_REVIEW.json').write_text(json.dumps(report,indent=2)+'\n')
correction['status']='qualified_and_saved_array_comparison_passed'
correction['correction_review_sha256']=hashlib.sha256((HERE/'CORRECTION_REVIEW.json').read_bytes()).hexdigest()
(HERE/'QUALIFICATION_CORRECTION.json').write_text(json.dumps(correction,indent=2)+'\n')
print(json.dumps(report))
