from fractions import Fraction
import numpy as np
from posterior_guard import outward
F=lambda x:Fraction.from_float(float(x))

def need(ok,message):
 if not ok:raise ValueError(message)

def materialize(values,prior):
 need(values.shape==(60,)and np.isfinite(values).all()and np.all(values>=0),"Finite nonnegative u,v,a required; no clipping")
 delta=values[:24]-values[24:48];a=values[48:]
 candidate=prior.copy()
 with np.errstate(over="ignore",invalid="ignore"):
  candidate[0,:24]=np.asarray(prior[0,:24].astype(np.float64)+.5*delta,dtype="<f4")
  candidate[1,:24]=np.asarray(prior[1,:24].astype(np.float64)-.5*delta,dtype="<f4")
  half=np.asarray(.5*a,dtype="<f4")
  candidate[1,24::2]=half;candidate[1,25::2]=-half
  candidate[0,24::2]=-half;candidate[0,25::2]=half
 need(np.isfinite(candidate).all(),"F32 materialization overflow")
 return candidate,delta,a

def additional_stored_check(field,prior,rms,original_check):
 need(field.dtype==np.dtype("<f4")and field.shape==(2,48),"Actual F32 two-output field")
 need(np.array_equal(field[0],-field[1])and np.array_equal(prior[0],-prior[1]),"New/original centering")
 w=[[F(x)for x in row]for row in field];p=[[F(x)for x in row]for row in prior]
 two=[F(rms[j])*sum(abs(w[k][j]-p[k][j])for k in (0,1))for j in range(48)]
 metric=sum(two);effective=sum(F(rms[j])*abs(w[1][j]-w[0][j]-p[1][j]+p[0][j])for j in range(48))
 need(metric==effective,"Actual two-row absolute metric differs from original guard metric")
 a=[w[1][24+2*j]-w[0][24+2*j]for j in range(12)]
 need(all(x>=0 for x in a),"Stored q residual became negative")
 need(all(w[1][25+2*j]-w[0][25+2*j]==-a[j]for j in range(12)),"Stored q-pair antisymmetry")
 need(sum(two[24:])==sum((F(rms[24+2*j])+F(rms[25+2*j]))*a[j]for j in range(12)),"q raw-column cost")
 need(original_check["stored_rms_coordinate_l1_update"]==outward(metric,1),"Original guard metric agreement")
 return dict(accepted=original_check["accepted"]and metric<=4,
  actual_two_output_absolute_cost_exact=str(metric),actual_cost_upper=outward(metric,1),
  actual_old24_cost_exact=str(sum(two[:24])),actual_q24_cost_exact=str(sum(two[24:])),
  original_guard_metric_matches_two_row_cost=True,stored_budget_pass=metric<=4,
  new_and_parent_rows_centered=True,effective_q_a_nonnegative=True,q_pair_antisymmetric=True,
  effective_q_a_exact=list(map(str,a)),
  actual_old_score_update_exact=[str(w[1][j]-w[0][j]-p[1][j]+p[0][j])for j in range(24)],
  old24_changed_word_count=int(np.count_nonzero(field[:,:24].view("<u4")!=prior[:,:24].view("<u4"))),
  ideal_q_admission_claimed=False)
