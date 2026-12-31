from pathlib import Path
from fractions import Fraction as F
import zipfile,hashlib,json,gzip,io,struct,ast
p=Path('/home/qian-qi/work/wsp-positive-belief-residual-bd719729-20261231/inputs')
def readz(name,member):
 with zipfile.ZipFile(p/name) as z:return z.read(member)
def arr(raw,key):
 with zipfile.ZipFile(io.BytesIO(raw)) as z:b=z.read(key+'.npy')
 if b[6:8]==b'\x01\x00':n=struct.unpack('<H',b[8:10])[0];o=10
 else:n=struct.unpack('<I',b[8:12])[0];o=12
 h=ast.literal_eval(b[o:o+n].decode('latin1'));assert not h['fortran_order']
 shape=h['shape'];assert len(shape)==2
 code={'<f4':'f','<f8':'d'}[h['descr']]
 v=struct.unpack('<'+str(shape[0]*shape[1])+code,b[o+n:])
 return [list(v[i*shape[1]:(i+1)*shape[1]]) for i in range(shape[0])]
trainraw=readz('TASK_EDIT_RESULTS.zip','results/TRAIN_EPISODES.jsonl.gz')
assert hashlib.sha256(trainraw).hexdigest()=='4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea'
rows=[json.loads(l) for l in gzip.decompress(trainraw).splitlines()]
oldraw=readz('REACHABILITY_V1.zip','results/RESULTS.json');assert hashlib.sha256(oldraw).hexdigest()=='9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4'
old=json.loads(oldraw)
fitraw=readz('POSTERIOR_REACHABILITY_V1.zip','results/science/RESULTS.json');assert hashlib.sha256(fitraw).hexdigest()=='2294fa3cbd23cae51cb60d1e656257a19daff9b738d0ab6b1902273482501718'
fit=json.loads(fitraw)
qraw=readz('POSTERIOR_REACHABILITY_V1.zip','results/science/POSTERIOR.npz');assert hashlib.sha256(qraw).hexdigest()=='de08b356a69275fcdfd826074d8443a94271e984e71dc70033dd1d88c8be945e'
q=arr(qraw,'joint');base=readz('TASK_EDIT_RESULTS.zip','results/FIELDS.npz')
unit=F(1,2**53);gam=99*unit/(1-99*unit);tiny=F(196,2**1074)

import sys,math
result_file=Path(sys.argv[1]);result_raw=result_file.read_bytes()
assert hashlib.sha256(result_raw).hexdigest()==sys.argv[2]
result=json.loads(result_raw)
collected=result_file.parent.parent
frozen_raw=(collected/'SOURCE_FREEZE.json').read_bytes()
assert hashlib.sha256(frozen_raw).hexdigest()=='67fd8fa4b865293189594f19e08172d711c1f098d6f9b399bac3e48d3bc7f9af'
frozen=json.loads(frozen_raw)
for name,digest in frozen['source_sha256'].items():
 assert hashlib.sha256((collected/name).read_bytes()).hexdigest()==digest
for name,digest in frozen['input_sha256'].items():
 assert hashlib.sha256((collected/'inputs'/name).read_bytes()).hexdigest()==digest
assert result['status']=='completed' and result['lp_call_attempts']==2
assert result['source_freeze_sha256']=='67fd8fa4b865293189594f19e08172d711c1f098d6f9b399bac3e48d3bc7f9af'
for k in ('new_seeds','filter_calls','core_forward_calls','backward_passes','gradient_steps','new_validation_rows_decoded','state_generation_calls','candidate_fields_generated'):
 assert result[k]==0
assert result['prior_primal_lp_calls']==2 and result['cumulative_primal_plus_dual_lp_calls']==4
report={'schema':'hepta.positive-residual.independent-farkas-review.v1',
 'result_sha256':sys.argv[2],'scientific_execution_id':result['execution_id'],
 'source_freeze_sha256':result['source_freeze_sha256'],
 'scope':'Original saved IEEE TRAIN features, q, F32 parent, original mu, original RMS budget4; no wider impossibility claim.',
 'new_lp_calls':0,'new_state_replays':0,'new_filter_calls':0,'new_seeds':0,'probes':{}}
for name in ('hcsn','ewma'):
 info=result['probes'][name];plan=old['probes'][name]
 if not info['solver_success'] or info['solver_status']!=0:
  assert not info.get('exact_infeasibility_claimed',False)
  report['probes'][name]={'certificate_available':False,'exact_infeasibility_proved':False}
  continue
 raw=info['raw_solver_result'];values=raw['x'];cert=info['exact_certificate']
 assert len(values)==355 and all(math.isfinite(v) and v>=0 for v in values)
 lam=[F(v) for v in values[:354]]
 assert [F(v) for v in cert['lambda_exact']]==lam
 prior=arr(base,name+'_prior');w=[F(prior[1][j])-F(prior[0][j]) for j in range(24)]
 scales=fit['probes'][name]['rms'][24:]
 cost=[F(scales[2*j])+F(scales[2*j+1]) for j in range(12)]
 assert len(cost)==12 and min(cost)>0
 projection=[F(0)]*12;rhs=[];support=[]

 for k,(i,s,mu) in enumerate(zip(plan['constraint_row_indices'],plan['constraint_signs'],plan['required_margins'])):
  parent=sum(F(v)*u for v,u in zip(rows[i]['features'][name],w))
  r=F(mu)-int(s)*parent;rhs.append(r)
  for j in range(12):projection[j]+=lam[k]*int(s)*(F(q[i][2*j])-F(q[i][2*j+1]))
  if lam[k]:support.append({'constraint_index':k,'row_id':rows[i]['row_id'],'role':plan['constraint_roles'][k],'sign':int(s),'lambda_exact':str(lam[k]),'original_rhs_exact':str(r)})
 nu=max([F(0)]+[v/c for v,c in zip(projection,cost)])
 value=sum(l*r for l,r in zip(lam,rhs));gap=value-4*nu
 assert all(v<=nu*c for v,c in zip(projection,cost))
 assert F(cert['corrected_nu_exact'])==nu and F(cert['returned_nu_exact'])==F(values[-1])
 assert [F(x) for x in cert['projection_exact']]==projection
 assert [F(x) for x in cert['c_exact']]==cost
 assert cert['projection_inequalities_verified']==[True]*12
 assert F(cert['lambda_rhs_exact'])==value and F(cert['gap_exact'])==gap
 assert F(cert['normalization_before_correction_exact'])==sum(lam)+F(values[-1])
 assert F(cert['normalization_after_correction_exact'])==sum(lam)+nu
 assert cert['support']==support and cert['certificate_valid'] is True
 assert cert['original_mu_budget_four_infeasible_proved']==(gap>0)==info['exact_infeasibility_claimed']
 assert cert['unbounded_budget_cone_infeasible_proved']==(gap>0 and nu==0)
 lower=float(gap)
 if F(lower)>gap:lower=math.nextafter(lower,-math.inf)
 assert cert['gap_lower']==lower
 required_budget=value/nu if nu>0 else None
 budget_lower=float(required_budget) if required_budget is not None else None
 if required_budget is not None and F(budget_lower)>required_budget:budget_lower=math.nextafter(budget_lower,-math.inf)
 report['probes'][name]={'certificate_available':True,'all_354_inputs_reconstructed_from_original_IEEE':True,
  'lambda_matches_returned_F64_exactly':True,'all_costs_strictly_positive':True,
  'all_12_inequalities_exactly_verified':True,'corrected_nu_exact':str(nu),
  'lambda_rhs_exact':str(value),'gap_exact':str(gap),'gap_lower':lower,
  'exact_infeasibility_proved':gap>0,'unbounded_budget_cone_infeasible_proved':gap>0 and nu==0,
  'support':support,'support_original_labels':[{'row_id':e['row_id'],'true_label':rows[plan['constraint_row_indices'][e['constraint_index']]]['label'],'required_sign_matches_truth':e['sign']==rows[plan['constraint_row_indices'][e['constraint_index']]]['label']} for e in support],'minimum_required_budget_bound_exact':str(required_budget) if required_budget is not None else None,'minimum_required_budget_bound_lower':budget_lower,'f32_guarded_family_excluded':gap>0}
report['review_pass']=True
report['certified_original_mu_infeasible']=[k for k,v in report['probes'].items() if v['exact_infeasibility_proved']]
assert report['certified_original_mu_infeasible']==result['certified_original_mu_infeasible']
out=p.parent/'farkas_v1/INDEPENDENT_FARKAS_REVIEW.json'
b=(json.dumps(report,indent=2)+'\n').encode()
with out.open('xb') as f:f.write(b)
print(json.dumps({'path':str(out),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),
 'review_pass':True,'new_lp_calls':0,'probes':{k:{z:v[z] for z in ('exact_infeasibility_proved','gap_lower','corrected_nu_exact','minimum_required_budget_bound_exact','minimum_required_budget_bound_lower','support_original_labels') if z in v} for k,v in report['probes'].items()}}))
