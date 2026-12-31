"""Exact rational replay from exported intervals; no graph or mpmath import."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,time,resource
HERE=Path(__file__).resolve().parent
RESULT=HERE/'result/BINARY_Q_RESULT.json'
DESIGN=Path('/tmp/pft-debb7f791085/prior/PFT_HCSN_Async_Prepared_Source_V1/fixture_root/tools/hcsn/feature_window_inverse_20261230_r2/DESIGN.json')
started,cpu=time.perf_counter(),time.process_time()
x=json.loads(RESULT.read_text());a=json.loads(DESIGN.read_text())
A=[[F(v)for v in row]for row in a['preconditioner']]
def I(v):return tuple(F(*map(int,w))for w in v['rational_endpoints'])
def mul(a,p):return(a*p[0],a*p[1])if a>=0 else(a*p[1],a*p[0])
def linear(row,entries):
 t=[mul(c,v)for c,v in zip(row,entries)]
 return sum((a[0]for a in t),F()),sum((a[1]for a in t),F())
def absup(v):return max(abs(v[0]),abs(v[1]))
J=[[I(v)for v in o['derivatives']]for o in x['center_observations']]
H=[[I(v)for v in o['hessian']]for o in x['box_observations']]
pairs=[(j,k)for j in range(7)for k in range(j,7)]
base=[];curvature=[];rows=[];contained=[]
for i in range(7):
 residual=[]
 for j in range(7):
  lo,hi=linear(A[i],[J[l][j]for l in range(7)])
  residual.append((F(i==j)-hi,F(i==j)-lo))
 base.append(sum(map(absup,residual),F()))
 terms=[]
 for p,(j,k)in enumerate(pairs):
  h=linear(A[i],[H[l][p]for l in range(7)])
  stored=I(x['bound']['preconditioned_hessian'][i][p])
  contained.append(stored[0]<=h[0]<=h[1]<=stored[1])
  terms.append((1 if j==k else 2)*absup(h))
 curvature.append(sum(terms,F()))
 rows.append(base[-1]+F(1,100000)*curvature[-1])
q=max(rows);stored_q=F(*map(int,x['q_exact_upper']))
assert all(contained)and q<=stored_q<F(3,10)
def enc(v):return[str(v.numerator),str(v.denominator)]
r={'schema':'hepta.hcsn.binary-q-rational-replay.v1','status':'passed',
 'scope':'Algebraic replay of exported derivative intervals; not verification of the interval library.',
 'q_recomputed_exact':enc(q),'q_recomputed_le_stored_q':bool(q<=stored_q),
 'q_recomputed_below_three_tenths':bool(q<F(3,10)),
 'preconditioned_hessian_intervals_compared':len(contained),
 'all_stored_hessians_enclose_exact_rational_replay':all(contained),
 'rows':list(map(enc,rows)),'center_residual_row_sums':list(map(enc,base)),
 'hessian_row_sums':list(map(enc,curvature)),
 'source_result_sha256':hashlib.sha256(RESULT.read_bytes()).hexdigest(),
 'source_design_sha256':hashlib.sha256(DESIGN.read_bytes()).hexdigest(),
 'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
 'prefix_cost':{'wall_seconds':time.perf_counter()-started,'cpu_seconds':time.process_time()-cpu,
 'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
 'scope':'after imports, before final result serialization; not complete-child cost'},
 'graph_evaluations':0,'mpmath_imports':0}
(HERE/'result/RATIONAL_REPLAY.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps({k:r[k]for k in ('status','q_recomputed_le_stored_q','q_recomputed_below_three_tenths','preconditioned_hessian_intervals_compared','all_stored_hessians_enclose_exact_rational_replay','graph_evaluations')}))
