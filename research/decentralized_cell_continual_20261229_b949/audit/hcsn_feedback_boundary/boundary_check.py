"""Two independently constructed rational boundary checks; no upstream script is run."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,platform
base=Path(__file__).resolve().parent
upstream=json.loads((base/'source/RESULTS.local.v1.json').read_text())
source_hashes={name:hashlib.sha256((base/'source'/name).read_bytes()).hexdigest()
               for name in ('PROTOCOL.json','gate.py','qualify.py')}
assert source_hashes==upstream['source_sha256']
rho,base_h,edge,small=F(1,2),F(1,10),F(9,20),F(1,40)
center_h=base_h+2*small
unweighted_drift=-(rho+center_h)+2*edge
weighted_drift=-2*(rho+center_h)+2*edge
correct_column_gamma=rho+base_h-2*edge
wrong_row_gamma=rho+base_h-edge
weighted_gamma=rho+base_h-edge
assert unweighted_drift==F(1,4) and weighted_drift==F(-2,5)
assert correct_column_gamma==F(-3,10) and wrong_row_gamma==F(3,20)
assert unweighted_drift+wrong_row_gamma==F(2,5)
assert weighted_drift+weighted_gamma*2==F(-1,10)
count_difference=center_h+2*edge
count_gain=base_h+edge+small
assert count_difference==F(21,20) and count_gain==F(23,40)
assert count_difference<=count_gain*2
rho,h,edited=F(1),F(1,2),F(3,4)
ready=rho/(rho+h)
edited_ready=rho/(rho+edited)
rate=rho*h/(rho+h)
edited_rate=rho*edited/(rho+edited)
gamma,epsilon=rho+h,edited-h
assert abs(ready-edited_ready)==F(2,21)<=epsilon/gamma==F(1,6)
assert edited_rate-rate==F(2,21)
report={'schema':'hepta.r2.readonly-boundary-review.v1',
'commit':'62a978739b5d64685309c4c3f2dfed6d117d64a9',
'runtime':platform.python_version(),
'check_source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
'upstream_source_sha256_verified':source_hashes,
'upstream_receipt_only':{k:upstream[k] for k in ('checks','failed','paired_states','perturbation_paired_states','elapsed_seconds')},
'upstream_qualify_was_executed_by_this_review':False,
'independent_boundary_groups':2,
'asymmetric_star':{'unweighted_drift':str(unweighted_drift),'correct_column_gamma':str(correct_column_gamma),'incorrect_row_gamma':str(wrong_row_gamma),'incorrect_row_violation':str(unweighted_drift+wrong_row_gamma),'weighted_drift':str(weighted_drift),'weighted_gamma':str(weighted_gamma),'pointwise_count_difference':str(count_difference),'weighted_count_bound':str(count_gain*2)},
'edited_single_cell':{'stationary_readiness_distance':str(abs(ready-edited_ready)),'stationary_readiness_bound':str(epsilon/gamma),'expected_count_gap_per_unit_time':str(edited_rate-rate),'interpretation':'Stationary readiness perturbation is bounded, but mean cumulative firing-count difference grows as 2T/21. This does not contradict the documented same-parameters count bound.'},
'scope':'Fixed-commit source review and two rational boundary examples; not training, upstream full-suite replication or native execution'}
(base/'READ_ONLY_REVIEW.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
