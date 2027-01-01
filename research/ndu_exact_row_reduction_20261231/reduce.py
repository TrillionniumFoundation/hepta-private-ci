"""Exact, same-action scoring views. Complete model/head archives are untouched."""
from fractions import Fraction as F
import hashlib
import json
import struct
import numpy as np
Q24=1<<24
Q30=1<<30
BIAS=8*Q24

def sha(data):return hashlib.sha256(data).hexdigest()
def build(matrix,rounding,policy):
 if (type(matrix) is not np.ndarray or matrix.dtype.str!='<f4' or matrix.ndim!=2
   or not 1<=len(matrix)<=2047 or not 2<=matrix.shape[1]<=128 or matrix.shape[1]%2
   or not np.isfinite(matrix).all() or np.any(np.abs(matrix)>8)):
  raise ValueError('bounded exact-Q24 F32 coefficient table required')
 n,d=matrix.shape
 if (type(rounding) is not np.ndarray or rounding.dtype.str!='<f8' or rounding.shape!=(n,)
   or not np.isfinite(rounding).all() or np.any(rounding<0)
   or type(policy) is not np.ndarray or policy.dtype.str!='<i4' or policy.shape!=(n,3)):
  raise ValueError('matching F64 errors and I32 descriptors required')
 coefficients=[]
 for row in matrix:
  scaled=[float(v)*Q24 for v in row]
  if any(int(x)!=x for x in scaled):raise ValueError('no new coefficient quantization allowed')
  coefficients.append([int(x) for x in scaled])
 delta=[F(float(v)) for v in rounding]
 span=[F(max(r)-min(r),Q24) for r in coefficients]
 half_epsilon=F(d,Q30)
 parent=list(range(n));edges=[]
 for i in range(n):
  for j in range(n):
   if j==i or int(policy[j,0])!=int(policy[i,0]):continue
   minimum=F(min(b-a for a,b in zip(coefficients[i],coefficients[j])),Q24)
   if minimum<0 or (j>i and minimum==0):continue
   change=delta[j]-delta[i]
   bound=max(abs(change),abs(change+(span[j]-span[i])*half_epsilon))
   if minimum>=bound:
    parent[i]=j;edges.append(dict(removed=i,dominator=j,minimum_margin=str(minimum),radius_difference_bound=str(bound)));break
 keep=[i for i in range(n) if parent[i]==i]
 cover=[]
 for i in range(n):
  seen=set();j=i
  while parent[j]!=j:
   if j in seen:raise AssertionError('componentwise dominance graph cannot cycle')
   seen.add(j);j=parent[j]
  cover.append(j)
 # Independently check each final retained witness directly, without relying
 # on the intermediate graph. Endpoint inequalities cover the entire interval.
 for i,j in enumerate(cover):
  assert j in keep and int(policy[j,0])==int(policy[i,0])
  diff=[F(b-a,Q24) for a,b in zip(coefficients[i],coefficients[j])]
  assert min(diff)>=0 and (i==j or j<i or min(diff)>0)
  for epsilon_half in (F(0),half_epsilon):
   radius_delta=delta[j]-delta[i]+(span[j]-span[i])*epsilon_half
   assert all(value>=radius_delta and value>=-radius_delta for value in diff)
 return dict(schema='hepta.ndu-exact-row-reduction.v1',original_rows=n,dimension=d,
  kept_original_rows=keep,covering_retained_original_row=cover,edges=edges,
  max_projection_l1=str(2*half_epsilon),action_preserving=True,original_policy_indices_preserved=True,
  coefficients_q24=coefficients,rounding_fraction=[str(v) for v in delta],
  original_matrix_sha256=sha(matrix.tobytes()),original_rounding_sha256=sha(rounding.tobytes()),
  original_policy_sha256=sha(policy.tobytes()),compiler_parameter_searches=0)

def config(plan,phase):
 if type(phase) is not int or phase not in (0,1):raise ValueError('binary phase required')
 rows=[plan['coefficients_q24'][i] for i in plan['kept_original_rows']]
 return b'NAC1'+struct.pack('<III',plan['dimension'],len(rows),phase)+b''.join(struct.pack('<I',x+BIAS) for row in rows for x in row)
