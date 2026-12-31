"""Exact finite-dimensional bound for a proposed HCSN preconditioner sparsification.
This is a mathematical candidate calculation. It does not evaluate the graph,
run a trajectory, change frozen files, or claim a speed measurement.
"""
from fractions import Fraction as F
from pathlib import Path
import json,hashlib

BASE=Path('/tmp/pft-debb7f791085/prior/PFT_HCSN_Async_Prepared_Source_V1')
design_path=BASE/'fixture_root/tools/hcsn/feature_window_inverse_20261230_r2/DESIGN.json'
guard_path=Path('/tmp/pft-debb7f791085/analysis/q_binary_recheck/result/BINARY_Q_RESULT.json')
design=json.loads(design_path.read_text())
guard=json.loads(guard_path.read_text())
A=[[F(v)for v in row]for row in design['preconditioner']]
N=len(A)
aug=[row[:]+[F(i==j)for j in range(N)]for i,row in enumerate(A)]
for j in range(N):
 pivot=next(i for i in range(j,N)if aug[i][j])
 aug[j],aug[pivot]=aug[pivot],aug[j]
 p=aug[j][j];aug[j]=[v/p for v in aug[j]]
 for i in range(N):
  if i!=j:
   p=aug[i][j];aug[i]=[a-p*b for a,b in zip(aug[i],aug[j])]
Ai=[row[N:]for row in aug]
assert all(sum(A[i][k]*Ai[k][j]for k in range(N))==F(i==j)for i in range(N)for j in range(N))
row,col=2,[2,3,4,5]
delta=[F(0)]*N
for j in col:delta[j]=-A[row][j]
pert=[sum(delta[k]*Ai[k][j]for k in range(N))for j in range(N)]
d=sum(abs(v)for v in pert)
q=F(*map(int,guard['q_exact_upper']))
q_new=q+(1+q)*d
assert q_new<F(3,10)
assert d<F(1,10**84)
# Conservative rational gate avoids printing enormous quotient representations.
d_coarse=F(1,10**84)
q_coarse=q+(1+q)*d_coarse
assert q_coarse<F(3,10)
result={
 'schema':'hepta.hcsn.sparse-preconditioner-binary-q.v1',
 'scope':'Exact preconditioner perturbation candidate; no graph calls or runtime speed measurement.',
 'source_design_sha256':hashlib.sha256(design_path.read_bytes()).hexdigest(),
 'source_binary_q_sha256':hashlib.sha256(guard_path.read_bytes()).hexdigest(),
 'zero_based_row':row,'columns_set_to_exact_zero':col,
 'retained_observations':[design['observations'][j]for j in range(N)if j not in col],
 'exact_relative_perturbation':[str(d.numerator),str(d.denominator)],
 'relative_perturbation_strict_upper':['1',str(10**84)],
 'q_uniform_candidate_strict_upper':['3','10'],
 'exact_q_bound_is_below_three_tenths':bool(q_new<F(3,10)),
 'coarse_q_bound_is_below_three_tenths':bool(q_coarse<F(3,10)),
 'proof':'For J=Df, Atilde=A+Delta, I-Atilde J=(I-AJ)-Delta A^{-1}(AJ). Thus norm<=q+norm(Delta A^{-1})(1+q).',
 'printed_bound_guard_used':False,
 'candidate_center_admission':'Must re-evaluate Atilde(y-f(0)); old target admission is not silently inherited.',
 'native_hia_run':False,'graph_evaluations':0,'trajectory_runs':0,'speedup_measured':False}
output=Path('/tmp/pft-debb7f791085/analysis/sparse_preconditioner_binary_q.json')
output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:result[k]for k in ('relative_perturbation_strict_upper','q_uniform_candidate_strict_upper','exact_q_bound_is_below_three_tenths','coarse_q_bound_is_below_three_tenths','graph_evaluations','speedup_measured')}))
