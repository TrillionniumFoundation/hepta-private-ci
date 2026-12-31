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

assert expected_result_sha=='8b8f70257b239a9d1622873a4f6ad23b81eb4961ee08f07e936cd6fb2c7b504d'
assert result['status']=='preparing' and result['lp_call_attempts']==1
assert set(result['probes'])=={'hcsn'}
assert result['source_freeze_sha256']==digest(freeze_raw)
assert result['input_member_sha256']==freeze['input_member_sha256']
for key in ('state_generation_calls','filter_calls','core_forward_calls','backward_passes','gradient_steps','new_seeds','new_validation_rows_decoded','scientific_retries','production_adoptions'):
 assert result[key]==0
fieldraw=(data/'FIELDS.npz').read_bytes();assert digest(fieldraw)==result['fields_archive_sha256']
with zipfile.ZipFile(io.BytesIO(fieldraw)) as z:assert z.namelist()==['hcsn_prior.npy']
assert not (data/'ewma_LP_INPUT.json').exists() and not (data/'ewma_LP_ARRAYS.npz').exists()
record_raw=(unit_root/'ROG_EXECUTION.json').read_bytes();record=json.loads(record_raw)
assert digest(record_raw)=='f47c288f47c4cc25360ec6de4672b2db5ccca73a312182b45916052b8c17b45b'
assert record['child_exit_code']==1 and record['status']=='child_terminal'
assert record['result_sha256']==expected_result_sha
stderr=(unit_root/'science.stderr').read_bytes()
assert digest(stderr)=='3a62245e44692949bb3f5abbfb43b2340c8b07d6d88758937e45480622dcb256'
assert b'OpenBLAS error: Memory allocation still failed' in stderr
report={'schema':'hepta.joint-positive.independent-partial-review.v1',
 'result_sha256':expected_result_sha,'source_freeze_sha256':digest(freeze_raw),
 'execution_id':result['execution_id'],'worker_terminal_exit_code':1,'worker_success':False,
 'new_lp_calls':0,'new_field_materializations':0,'new_guard_calls':0,
 'new_state_replays':0,'new_filter_calls':0,'new_seeds':0,'probes':{}}

for name in ('hcsn',):
 info=result['probes'][name];plan=old['probes'][name]
 lpraw=(data/(name+'_LP_INPUT.json')).read_bytes();assert digest(lpraw)==info['lp_input_sha256']
 inp=json.loads(lpraw);arrays=(data/(name+'_LP_ARRAYS.npz')).read_bytes()
 ids=plan['constraint_row_indices'];signs=plan['constraint_signs'];mu=plan['required_margins']
 assert len(ids)==354 and len(set(ids))==354
 assert inp['constraint_row_ids']==plan['constraint_row_ids']==[rows[i]['row_id'] for i in ids]
 assert inp['constraint_row_indices']==ids and inp['roles']==plan['constraint_roles'] and inp['signs']==signs
 assert all(v in inp['constraint_row_ids'] for v in (24220104,24220105))
 assert inp['required_margins']==[str(F(v)) for v in mu]
 assert inp['internal_norm_cap'] is None and inp['admission_budget']==4
 assert inp['primal_matrix']=='[-signed_old,+signed_old,signed_q]'
 assert inp['scipy_A_ub']=='[+signed_old,-signed_old,-signed_q]'
 prior=arr(base,name+'_prior');stored_prior=arr(fieldraw,name+'_prior')
 for k in (0,1):
  assert struct.pack('<24f',*prior[k])==struct.pack('<24f',*stored_prior[k][:24])
  assert struct.pack('<24f',*stored_prior[k][24:])==bytes(96)
 rms=plan['rms']+fit['probes'][name]['rms'][24:]
 oldcost=[F(v) for v in rms[:24]]
 qcost=[F(rms[24+2*j])+F(rms[25+2*j]) for j in range(12)]
 assert inp['old_cost_exact']==[str(v) for v in oldcost]
 assert inp['q_cost_exact']==[str(v) for v in qcost]
 assert min(oldcost+qcost)>0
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
  parent=sum(F(v)*w for v,w in zip(h,weights))
  ho=[int(s)*F(v) for v in h]
  mq=[int(s)*(F(q[i][2*j])-F(q[i][2*j+1])) for j in range(12)]
  rhs=F(float(1.1*m))-int(s)*parent
  assert inp['fixed_parent_scores'][k]==str(parent)
  assert inp['signed_old_H_exact'][k]==[str(v) for v in ho]
  assert inp['signed_q_difference_exact'][k]==[str(v) for v in mq]
  assert inp['buffered_rhs_exact'][k]==str(rhs)
  assert bits(bv[k])==bits(-float(rhs))
  expected=[float(v) for v in ho]+[-float(v) for v in ho]+[-float(v) for v in mq]
  assert list(map(bits,av[k*60:(k+1)*60]))==list(map(bits,expected))
 raw=info.get('raw_solver_result',{})
 assert info['lp_call_attempts']==1 and info['margin_buffer']==1.1
 assert info['internal_norm_cap'] is None and info['admission_budget']==4
 probe={'original_constraints_exactly_verified':354,'float_arrays_bits_verified':True,
  'all_original_input_members_verified':True,'original_parent_bytes_verified':True,
  'retained_wrong_parent_rows':[24220104,24220105],
  'internal_norm_cap':None,'admission_budget':4,
  'solver_status':info.get('solver_status'),'solver_success':info.get('solver_success'),
  'solver_status_is_only_numerical_proposal':True,'exact_optimality_claimed':False,
  'unseen_quality_or_population_claimed':False}

 assert info['phase']=='solver_returned' and info['head_readout_rows_completed']==0
 assert raw['status']==0 and raw['success'] is True and info['solver_status']==0
 values=raw['x'];assert len(values)==60 and all(math.isfinite(v) and v>=0 for v in values)
 assert 'stored_check' not in info and 'candidate_array_sha256' not in info
 objective=sum(c*F(v) for c,v in zip(oldcost+oldcost+qcost,values))
 exact_rhs=[F(x) for x in inp['buffered_rhs_exact']]
 exact_ho=[[F(x) for x in r] for r in inp['signed_old_H_exact']]
 exact_q=[[F(x) for x in r] for r in inp['signed_q_difference_exact']]
 exact_slacks=[]
 for ho,mq,r in zip(exact_ho,exact_q,exact_rhs):
  lhs=sum(-v*F(x) for v,x in zip(ho,values[:24]))+sum(v*F(x) for v,x in zip(ho,values[24:48]))+sum(v*F(x) for v,x in zip(mq,values[48:]))
  exact_slacks.append(lhs-r)
 probe.update(raw_solution_finite_nonnegative=True,raw_solution_length=60,
  raw_solution_saved=True,raw_solution_json_sha256=digest(json.dumps(values,separators=(',',':')).encode()),
  declared_split_cost_at_saved_f64_solution_exact=str(objective),
  declared_split_cost_upper=outward(objective,1),
  minimum_exact_buffered_lp_slack=str(min(exact_slacks)),
  minimum_exact_buffered_lp_slack_lower=outward(min(exact_slacks),-1),
  candidate_created=False,guard_calls=0,guard_pass_claimed=False,
  runtime_failure_preserved=True,worker_exit_code=1)
 report['probes'][name]=probe
report.update(review_pass=True,original_hcsn_lp_calls=1,original_ewma_lp_calls=0,
 ewma_no_dispatch_evidence='Frozen source persists per-representation LP intent before call; terminal snapshot has only HCSN, no EWMA input/array, and worker exit1.',
 maximum_allowed_remaining_ewma_lp_calls=1,hcsn_solver_reexecution_allowed=False,
 allowed_continuation='Separately freeze saved-x materialization and original guard; at most the uncalled EWMA LP once. This review did not perform either.',
 no_exact_optimality_or_quality_claim=True)
out=unit_root/'INDEPENDENT_PARTIAL_REVIEW.json'
b=(json.dumps(report,indent=2,allow_nan=False)+'\n').encode()
with out.open('xb') as f:f.write(b)
print(json.dumps({'path':str(out),'bytes':len(b),'sha256':digest(b),'review_pass':True,
 'new_lp_calls':0,'new_materializations':0,'worker_exit_code':1,
 'hcsn_lp_calls':1,'ewma_lp_calls':0,'hcsn_saved_x_finite_nonnegative':True}))
