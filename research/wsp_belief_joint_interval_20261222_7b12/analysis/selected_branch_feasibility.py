"""Recovered diagnostic only: chosen teacher branches, not allowed union."""
from fractions import Fraction as F
from pathlib import Path
import numpy as np,json,hashlib,time
from scipy.optimize import linprog
from scipy.sparse import csr_matrix,eye,hstack
e=Path('/home/qian-qi/hepta-belief-joint-7b12-v1.verified/full_scientific_evidence')
p=e/'development/fit_numeric_system.npz'
with np.load(p,allow_pickle=False) as z:a,b=z['a'],z['b']
m,d=a.shape;mat=hstack([csr_matrix(a),-eye(m,format='csr')],format='csr');rows=[]
for eps in (F(0),F(1,100000000)):
 start=time.process_time()
 r=linprog(np.r_[np.zeros(d),np.full(m,1/m)],A_ub=mat,b_ub=b+float(eps),bounds=[(-1/16,1/16)]*d+[(0,None)]*m,method='highs',options={'time_limit':60,'dual_feasibility_tolerance':1e-9,'primal_feasibility_tolerance':1e-9})
 assert r.success,r.message
 v=[min(max(F(float(-x)),F(0)),F(1,m)) for x in r.ineqlin.marginals]
 c=[sum(v[k]*F(float(a[k,j])) for k in range(m)) for j in range(d)]
 lb=-sum(v[k]*(F(float(b[k]))+eps) for k in range(m))-F(1,16)*sum(map(abs,c))
 rows.append({'logit_relaxation':str(eps),'solver_objective':float(r.fun),'exact_mean_hinge_lower_bound':str(max(F(0),lb)),'exact_mean_hinge_lower_bound_float':float(max(F(0),lb)),'chosen_branch_box_infeasible_proved':lb>0,'multipliers':[{'row':i,'value':str(x)} for i,x in enumerate(v) if x],'cpu_seconds':time.process_time()-start})
single=sum(-sum(abs(F(float(x))) for x in row)/16>F(float(rhs)) for row,rhs in zip(a,b))
out={'scope':'923 saved numerical affine inequalities for one teacher-selected branch per state; +/-1/16 box','allowed_union_infeasibility_claimed':False,'all_weight_or_float_decoder_infeasibility_claimed':False,'new_candidate_bodies':0,'new_Actor_forwards':0,'new_entropy':0,'auxiliary_diagnostic_LPs':2,'inequalities':m,'dimensions':d,'individually_infeasible_inequalities':single,'numeric_system_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'artifact_recovery':'original local scratch was removed; same saved matrix, unchanged scientific candidates and protocol','results':rows}
dest=Path('/home/qian-qi/hepta-belief-joint-7b12-analysis/results/SELECTED_BRANCH_EXACT_BOUND.json')
with dest.open('x') as f:json.dump(out,f,sort_keys=True,indent=2);f.write('\n')
print(json.dumps({'selected_branch_exact_bounds':[{k:v for k,v in x.items() if k!='multipliers'} for x in rows],'individually_infeasible_inequalities':single}))
