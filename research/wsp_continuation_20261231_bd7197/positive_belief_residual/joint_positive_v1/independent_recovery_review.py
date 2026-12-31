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
unit_root=p.parent/'joint_positive_v1'
result_file=Path(sys.argv[1]);expected_result_sha=sys.argv[2]
data=result_file.parent
def digest(raw):return hashlib.sha256(raw).hexdigest()
def flat(raw,key):
 with zipfile.ZipFile(io.BytesIO(raw)) as z:b=z.read(key+'.npy')
 if b[6:8]==b'\x01\x00':n=struct.unpack('<H',b[8:10])[0];o=10
 else:n=struct.unpack('<I',b[8:12])[0];o=12
 h=ast.literal_eval(b[o:o+n].decode('latin1'))
 assert not h['fortran_order']
 code={'<f4':'f','<f8':'d'}[h['descr']]
 sz=4 if code=='f' else 8
 return h['shape'],h['descr'],b[o+n:],struct.unpack('<'+str(len(b[o+n:])//sz)+code,b[o+n:])
def bits(x):return struct.pack('<d',x)
def f32bits(x):return struct.pack('<f',x)
def f32(x):return struct.unpack('<f',f32bits(x))[0]
def outward(v,direction):
 x=float(v)
 if (direction<0 and F(x)>v) or (direction>0 and F(x)<v):
  x=math.nextafter(x,-math.inf if direction<0 else math.inf)
 return x
result_raw=result_file.read_bytes();assert digest(result_raw)==expected_result_sha
result=json.loads(result_raw)
freeze_raw=(unit_root/'SOURCE_FREEZE.json').read_bytes()
assert digest(freeze_raw)=='51213c4efc30f1b6c186977646ebbba17405434fd32396014d46f8c7ffe96f3f'
freeze=json.loads(freeze_raw)
for filename,expected in freeze['source_sha256'].items():
 assert digest((unit_root/filename).read_bytes())==expected
index=json.loads((unit_root/'CONTRACT_INPUTS.json').read_text())
for filename,expected in index['original_archive_sha256'].items():
 assert digest((p/filename).read_bytes())==expected
for filename,meta in index['files'].items():
 b=readz(meta['original_archive'],meta['original_member'].split('!')[0])
 if '!' in meta['original_member']:
  assert digest(b)==meta['outer_npz_sha256']
  with zipfile.ZipFile(io.BytesIO(b)) as z:b=z.read(meta['original_member'].split('!')[1])
 assert digest(b)==meta['sha256']==freeze['input_member_sha256'][filename]
 assert b==(unit_root/'inputs'/filename).read_bytes()

assert expected_result_sha=='aea97c41cb8f4b85c9e19b280f388a50490b6d80c5684e795d9230ade20a5cbe'
owner=result;recovery=unit_root/'recovery_v1'
rfreeze_raw=(recovery/'SOURCE_FREEZE.json').read_bytes()
assert digest(rfreeze_raw)=='3b83c86f878f60e7b32ee8cba2bdeafae87652247970c578013034b54ab15bb8'
rfreeze=json.loads(rfreeze_raw)
for filename,expected in rfreeze['source_sha256'].items():
 assert digest((recovery/filename).read_bytes())==expected
protocol=json.loads((recovery/'PROTOCOL.json').read_text())
for rel,expected in protocol['original_pins'].items():
 assert digest((unit_root/rel).read_bytes())==expected
original_result=json.loads((unit_root/'science/RESULT.json').read_text())
assert original_result['lp_call_attempts']==1 and set(original_result['probes'])=={'hcsn'}
assert original_result['probes']['hcsn']['phase']=='solver_returned'
assert json.loads((unit_root/'ROG_EXECUTION.json').read_text())['child_exit_code']==1
assert owner['status']=='all_continuation_steps_terminal'
assert owner['original_family_lp_calls']==1 and owner['continuation_lp_calls']==1 and owner['family_lp_calls']==2
assert owner['hcsn_lp_repeated'] is False and owner['previously_completed_other_unit_lp_calls']==4 and owner['our_cumulative_lp_calls']==6
assert owner['upstream_unknown_lp_calls'] is None
assert owner['source_freeze_sha256']==digest(rfreeze_raw)
assert set(owner['steps'])=={'hcsn_consumer','ewma_solver','ewma_consumer'}
assert all(v['exit_code']==0 for v in owner['steps'].values())
assert owner['family_scientific_process_seconds']<=180
original_tree=ast.parse((unit_root/'joint_positive.py').read_text())
ops_tree=ast.parse((recovery/'frozen_stored_ops.py').read_text())
for name in ('need','materialize','additional_stored_check'):
 a=next(x for x in original_tree.body if isinstance(x,ast.FunctionDef) and x.name==name)
 b=next(x for x in ops_tree.body if isinstance(x,ast.FunctionDef) and x.name==name)
 assert ast.dump(a,include_attributes=False)==ast.dump(b,include_attributes=False)
assert digest((recovery/'posterior_guard.py').read_bytes())=='4ffbc05df2e4cce7a350ba621ca1617214dfad37a6978bac0944b8f11187f54f'
ewma_raw_bytes=(data/'ewma_solver/RAW_RESULT.json').read_bytes()
assert digest(ewma_raw_bytes)==owner['ewma_raw_result_sha256']=='c9ae42d0b24c100f2f96e0225f8d73e1feb1fe68dadd002d2680f58abc6709b8'
ewma_solver=json.loads(ewma_raw_bytes)
assert ewma_solver['status']=='solver_returned' and ewma_solver['lp_call_attempts']==1
assert json.loads((data/'ewma_solver/LP_ATTEMPT.json').read_text())['lp_call_attempts']==1
assert ewma_solver['hcsn_lp_repeated'] is False and ewma_solver['candidate_fields_generated']==0
report={'schema':'hepta.joint-positive.independent-recovery-review.v1',
 'owner_result_sha256':expected_result_sha,'source_freeze_sha256':digest(rfreeze_raw),
 'original_failed_result_sha256':protocol['original_pins']['science/RESULT.json'],
 'original_failure_preserved':True,'original_worker_exit_code':1,
 'all_three_continuation_child_exit_codes':{n:x['exit_code'] for n,x in owner['steps'].items()},
 'new_lp_calls':0,'new_candidate_materializations':0,'new_original_guard_calls':0,
 'new_state_replays':0,'new_filter_calls':0,'new_seeds':0,
 'family_hcsn_solver_calls':1,'family_ewma_solver_calls':1,'our_cumulative_scientific_lp_calls':6,
 'upstream_unknown_lp_calls':None,'frozen_materialize_and_extra_check_AST_unchanged':True,
 'original_guard_bytes_unchanged':True,
 'scope':'Actual frozen F32 words and original saved TRAIN contract only; no unseen task, population, original NDU global optimality or production adoption claim.',
 'probes':{}}
qualified=[]

for name in ('hcsn','ewma'):
 qual_raw=(data/(name+'_consumer')/'QUALIFICATION.json').read_bytes()
 assert digest(qual_raw)==owner['candidates'][name]['qualification_sha256']
 info=json.loads(qual_raw)
 assert info['representation']==name and info['status']=='completed'
 assert info['lp_calls']==info['new_state_calls']==info['core_forward_calls']==0
 assert info['guard_completed'] is True and info['head_readout_rows_completed']==354
 assert info['scipy_imported'] is False and info['source_freeze_sha256']==digest(rfreeze_raw)
 assert info['pre_guard_environment']['process_status']['Threads']=='1'
 assert info['post_guard_environment']['process_status']['Threads']=='1'
 raw=(original_result['probes']['hcsn']['raw_solver_result'] if name=='hcsn' else ewma_solver['raw_solver_result'])
 assert raw['status']==0 and raw['success'] is True
 values=raw['x'];assert len(values)==60 and all(math.isfinite(v) and v>=0 for v in values)
 source_sha=(protocol['original_pins']['science/RESULT.json'] if name=='hcsn' else digest(ewma_raw_bytes))
 assert info['solution_source_sha256']==source_sha
 plan=old['probes'][name]
 ids=plan['constraint_row_indices'];signs=plan['constraint_signs'];mu=plan['required_margins']
 assert len(ids)==len(set(ids))==354
 assert plan['constraint_row_ids']==[rows[i]['row_id'] for i in ids]
 assert all(v in plan['constraint_row_ids'] for v in (24220104,24220105))
 fieldraw=(data/(name+'_consumer')/'FIELDS.npz').read_bytes()
 assert digest(fieldraw)==info['fields_archive_sha256']==owner['candidates'][name]['fields_archive_sha256']
 with zipfile.ZipFile(io.BytesIO(fieldraw)) as z:
  assert set(z.namelist())=={name+'_prior.npy',name+'_joint_candidate.npy'}
 prior=arr(base,name+'_prior');stored_prior=arr(fieldraw,name+'_prior')
 for k in (0,1):
  assert struct.pack('<24f',*prior[k])==struct.pack('<24f',*stored_prior[k][:24])
  assert struct.pack('<24f',*stored_prior[k][24:])==bytes(96)
 rms=plan['rms']+fit['probes'][name]['rms'][24:]
 oldcost=[F(v) for v in rms[:24]]
 qcost=[F(rms[24+2*j])+F(rms[25+2*j]) for j in range(12)]
 assert min(oldcost+qcost)>0
 arrays_path=(unit_root/'science/hcsn_LP_ARRAYS.npz' if name=='hcsn' else data/'ewma_solver/LP_ARRAYS.npz')
 arrays=arrays_path.read_bytes()
 if name=='ewma':assert digest(arrays)==ewma_solver['arrays_sha256']
 shape,descr,_,av=flat(arrays,'A_ub');assert shape==(354,60) and descr=='<f8'
 shape,descr,_,bv=flat(arrays,'b_ub');assert shape==(354,) and descr=='<f8'
 shape,descr,_,cv=flat(arrays,'c');assert shape==(60,) and descr=='<f8'
 shape,descr,_,muv=flat(arrays,'required');assert shape==(354,) and descr=='<f8'
 shape,descr,_,sv=flat(arrays,'rms');assert shape==(48,) and descr=='<f8'
 assert list(map(bits,cv))==[bits(float(v)) for v in oldcost+oldcost+qcost]
 assert list(map(bits,muv))==list(map(bits,mu)) and list(map(bits,sv))==list(map(bits,rms))
 weights=[F(prior[1][j])-F(prior[0][j]) for j in range(24)]
 for k,(i,s,m) in enumerate(zip(ids,signs,mu)):
  h=rows[i]['features'][name]
  parent_score=sum(F(v)*w for v,w in zip(h,weights))
  ho=[int(s)*F(v) for v in h]
  mq=[int(s)*(F(q[i][2*j])-F(q[i][2*j+1])) for j in range(12)]
  rhs=F(float(1.1*m))-int(s)*parent_score
  assert bits(bv[k])==bits(-float(rhs))
  expected=[float(v) for v in ho]+[-float(v) for v in ho]+[-float(v) for v in mq]
  assert list(map(bits,av[k*60:(k+1)*60]))==list(map(bits,expected))
 key=name+'_joint_candidate'
 candidate=arr(fieldraw,key);shape,descr,payload,_=flat(fieldraw,key)
 assert shape==(2,48) and descr=='<f4'
 assert digest(payload)==info['candidate_array_sha256']==owner['candidates'][name]['candidate_array_sha256']
 assert payload==(data/(name+'_consumer')/'CANDIDATE.f32').read_bytes()
 assert all(math.isfinite(v) for row in candidate for v in row)
 if name=='hcsn':
  assert digest(payload)=='3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff'
  assert payload==(unit_root/'INDEPENDENT_HCSN_EXPECTED_FROM_SAVED_X.f32le').read_bytes()
 else:
  assert digest(payload)=='8bbe7ec9ea32734e398ac07b72245404aad479d8d9bb73e0c20f7aa3d4da8a2e'
 for j in range(24):
  delta=values[j]-values[24+j]
  assert bits(delta)==bits(info['proposal_delta'][j])
  assert f32bits(candidate[0][j])==f32bits(prior[0][j]+0.5*delta)
  assert f32bits(candidate[1][j])==f32bits(prior[1][j]-0.5*delta)
 assert list(map(bits,values[48:]))==list(map(bits,info['proposal_q_a']))
 for j in range(12):
  half=f32(0.5*values[48+j])
  assert f32bits(candidate[1][24+2*j])==f32bits(half)
  assert f32bits(candidate[1][25+2*j])==f32bits(-half)
  assert f32bits(candidate[0][24+2*j])==f32bits(-half)
  assert f32bits(candidate[0][25+2*j])==f32bits(half)
 assert all(candidate[0][j]==-candidate[1][j] for j in range(48))
 probe={'actual_fields_archive_sha256':digest(fieldraw),'qualification_sha256':digest(qual_raw),
  'solution_source_sha256':source_sha,'original_constraints_exactly_verified':354,
  'actual_float_arrays_bits_verified':True,'actual_lp_arrays_sha256':digest(arrays),
  'retained_wrong_parent_rows':[24220104,24220105],'original_parent_bytes_verified':True,
  'actual_original_guard_completed':True,'original_guard_reexecuted_by_independent_review':False,
  'exact_optimality_claimed':False,'new_data_quality_claimed':False}
 stored=[[F(v) for v in row] for row in candidate]
 original=[[F(v) for v in row] for row in stored_prior]
 changes=[stored[1][j]-stored[0][j]-original[1][j]+original[0][j] for j in range(48)]
 individual_costs=[F(rms[j])*(abs(stored[0][j]-original[0][j])+abs(stored[1][j]-original[1][j])) for j in range(48)]
 total_cost=sum(individual_costs)
 effective_cost=sum(F(rms[j])*abs(changes[j]) for j in range(48))
 assert total_cost==effective_cost
 ahat=[stored[1][24+2*j]-stored[0][24+2*j] for j in range(12)]
 assert min(ahat)>=0
 assert all(stored[1][25+2*j]-stored[0][25+2*j]==-ahat[j] for j in range(12))
 assert sum(individual_costs[24:])==sum(c*a for c,a in zip(qcost,ahat))

 lower=[];plain=[];errors=[];own_readout_enclosed=[]
 for i,s,m in zip(ids,signs,mu):
  features=rows[i]['features'][name]+q[i]
  hf=[F(v) for v in features]
  exact=sum(hf[j]*(stored[1][j]-stored[0][j]) for j in range(48))
  absprod=sum(abs(hf[j]*stored[k][j]) for k in (0,1) for j in range(48))
  error=gam*absprod+tiny
  signed=int(s)*exact
  lower.append(signed-error);plain.append(signed-F(m));errors.append(error)
  readout=sum(features[j]*candidate[1][j] for j in range(48))-sum(features[j]*candidate[0][j] for j in range(48))
  own_readout_enclosed.append(abs(F(readout)-exact)<=error)
 excess=[v-F(m) for v,m in zip(lower,mu)]
 failures=[i for i,v in enumerate(excess) if v<0]
 budget_ok=total_cost<=4;margin_ok=not failures
 assert all(own_readout_enclosed)
 guard=info['original_guard_check'];extra=info['stored_check']
 assert guard['protected_rows']==354
 assert guard['failed_margin_rows']==failures
 assert guard['exact_stored_margin_pass']==margin_ok
 assert guard['stored_metric_budget_pass']==budget_ok
 assert guard['observed_readout_values_inside_error_bounds'] is True
 assert guard['accepted']==extra['accepted']==(margin_ok and budget_ok)
 assert guard['stored_rms_coordinate_l1_update']==outward(total_cost,1)
 assert guard['minimum_certified_signed_margin']==outward(min(lower),-1)
 assert guard['minimum_certified_excess']==outward(min(excess),-1)
 assert guard['maximum_readout_evaluation_error_bound']==outward(max(errors),1)
 assert extra['actual_two_output_absolute_cost_exact']==str(total_cost)
 assert extra['actual_old24_cost_exact']==str(sum(individual_costs[:24]))
 assert extra['actual_q24_cost_exact']==str(sum(individual_costs[24:]))
 assert extra['effective_q_a_exact']==[str(v) for v in ahat]
 assert extra['actual_old_score_update_exact']==[str(v) for v in changes[:24]]
 assert extra['stored_budget_pass']==budget_ok
 qualified_now=budget_ok and margin_ok
 if qualified_now:qualified.append(name)
 probe.update(candidate_available=True,qualified=qualified_now,candidate_array_sha256=digest(payload),
  f32_materialization_all96_words_verified=True,all354_original_mu_rows_checked=True,
  gamma99_and196_min_subnormal_guard_recomputed=True,
  minimum_original_mu_excess_exact=str(min(plain)),
  minimum_guard_excess_exact=str(min(excess)),minimum_guard_excess_lower=outward(min(excess),-1),
  stored_exact_total_cost=str(total_cost),stored_exact_old_cost=str(sum(individual_costs[:24])),
  stored_exact_q_cost=str(sum(individual_costs[24:])),stored_cost_upper=outward(total_cost,1),
  remaining_budget_exact=str(F(4)-total_cost),
  actual_individual_two_row_cost_equals_effective_score_cost=True,
  q_nonnegative_and_antisymmetric=True,guard_failed_rows=failures,
  candidate_guard_is_only_saved_row_qualification=True)
 report['probes'][name]=probe
assert qualified==owner['accepted_candidates']
report.update(review_pass=True,qualified_fields=qualified,prior_infeasibility_scope_unchanged=True)
out=unit_root/'INDEPENDENT_RECOVERY_REVIEW.json'
b=(json.dumps(report,indent=2,allow_nan=False)+'\n').encode()
with out.open('xb') as f:f.write(b)
print(json.dumps({'path':str(out),'bytes':len(b),'sha256':digest(b),'review_pass':True,
 'qualified_fields':qualified,'new_lp_calls':0,'new_state_replays':0,
 'probes':{n:{k:v for k,v in x.items() if k in ('candidate_array_sha256','stored_cost_upper','minimum_guard_excess_lower','qualified')} for n,x in report['probes'].items()}}))
