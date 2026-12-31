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

root=p.parent
result_raw=(root/'science/RESULT.json').read_bytes()
result=json.loads(result_raw)
assert hashlib.sha256(result_raw).hexdigest()=='882251b6d2c76bfc2b9736a7618a50a93a26d72c9b769257eba822e11f91febe'
assert result['status']=='completed' and result['lp_call_attempts']==2 and result['all_two_lp_attempted']
assert result['accepted_stored_fields']==[] and result['production_adoptions']==0
freeze_raw=(root/'SOURCE_FREEZE.json').read_bytes()
assert hashlib.sha256(freeze_raw).hexdigest()==result['source_freeze_sha256']=='83fa642fc3b33f3952e68fee66ae06fb47d2633d67c0660fd14ff15f239c6e3f'
for name,expected in json.loads(freeze_raw)['source_sha256'].items():
 assert hashlib.sha256((root/name).read_bytes()).hexdigest()==expected
for name,expected in result['input_archive_sha256'].items():
 assert hashlib.sha256((p/name).read_bytes()).hexdigest()==expected
fieldraw=(root/'science/FIELDS.npz').read_bytes()
assert hashlib.sha256(fieldraw).hexdigest()==result['fields_archive_sha256']
with zipfile.ZipFile(io.BytesIO(fieldraw)) as z:
 assert set(z.namelist())=={'hcsn_prior.npy','ewma_prior.npy'}
def flat(raw,key):
 with zipfile.ZipFile(io.BytesIO(raw)) as z:b=z.read(key+'.npy')
 if b[6:8]==b'\x01\x00':n=struct.unpack('<H',b[8:10])[0];o=10
 else:n=struct.unpack('<I',b[8:12])[0];o=12
 h=ast.literal_eval(b[o:o+n].decode('latin1'))
 assert not h['fortran_order'] and h['descr']=='<f8'
 payload=b[o+n:]
 return h['shape'],struct.unpack('<'+str(len(payload)//8)+'d',payload)
def bits(x):return struct.pack('<d',x)
report={'schema':'hepta.positive-residual.independent-output-review.v1',
 'result_sha256':hashlib.sha256(result_raw).hexdigest(),'scientific_execution_id':result['execution_id'],
 'source_freeze_sha256':result['source_freeze_sha256'],'new_lp_calls':0,
 'new_state_replays':0,'new_filter_calls':0,'new_seeds':0,
 'scope':'Exact saved historical TRAIN contract and artifact review only; no new search or solve.',
 'probes':{}}

for name in ('hcsn','ewma'):
 info=result['probes'][name];plan=old['probes'][name]
 lp_raw=(root/'science'/ (name+'_LP_INPUT.json')).read_bytes()
 assert hashlib.sha256(lp_raw).hexdigest()==info['lp_input_sha256']
 inp=json.loads(lp_raw);arrays=(root/'science'/(name+'_LP_ARRAYS.npz')).read_bytes()
 ids=plan['constraint_row_indices'];sg=plan['constraint_signs'];mu=plan['required_margins']
 assert len(ids)==354 and len(set(ids))==354
 assert inp['constraint_row_ids']==plan['constraint_row_ids']==[rows[i]['row_id'] for i in ids]
 assert inp['constraint_row_indices']==ids and inp['roles']==plan['constraint_roles'] and inp['signs']==sg
 assert all(x in inp['constraint_row_ids'] for x in (24220104,24220105))
 assert inp['required_margins']==[str(F(x)) for x in mu]
 assert inp['internal_norm_cap'] is None and inp['admission_budget']==4
 prior=arr(base,name+'_prior');stored=arr(fieldraw,name+'_prior')
 for k in (0,1):
  assert struct.pack('<24f',*prior[k])==struct.pack('<24f',*stored[k][:24])
  assert struct.pack('<24f',*stored[k][24:])==bytes(96)
 rms=plan['rms']+fit['probes'][name]['rms'][24:]
 c=[F(rms[24+2*j])+F(rms[25+2*j]) for j in range(12)]
 assert inp['c_exact']==[str(x) for x in c] and min(c)>0
 shape,av=flat(arrays,'A_ub');assert shape==(354,12)
 shape,bv=flat(arrays,'b_ub');assert shape==(354,)
 shape,cv=flat(arrays,'c');assert shape==(12,)
 shape,muv=flat(arrays,'required');assert shape==(354,)
 shape,sv=flat(arrays,'rms');assert shape==(48,)
 assert [bits(x) for x in cv]==[bits(float(x)) for x in c]
 assert [bits(x) for x in muv]==[bits(x) for x in mu]
 assert [bits(x) for x in sv]==[bits(x) for x in rms]
 w=[F(prior[1][j])-F(prior[0][j]) for j in range(24)]
 for k,(i,s,m) in enumerate(zip(ids,sg,mu)):
  parent=sum(F(v)*u for v,u in zip(rows[i]['features'][name],w))
  mat=[int(s)*(F(q[i][2*j])-F(q[i][2*j+1])) for j in range(12)]
  rhs=F(float(1.1*m))-int(s)*parent
  assert inp['fixed_parent_scores'][k]==str(parent)
  assert inp['M_exact'][k]==[str(v) for v in mat]
  assert inp['buffered_rhs_exact'][k]==str(rhs)
  assert bits(bv[k])==bits(-float(rhs))
  assert [bits(v) for v in av[k*12:(k+1)*12]]==[bits(-float(v)) for v in mat]
 raw=info['raw_solver_result']
 assert info['solver_status']==raw['status']==2 and info['solver_success'] is False and raw['success'] is False
 assert raw['x'] is None and raw['fun'] is None
 assert all(raw[key]['marginals'] is None for key in ('ineqlin','eqlin','lower','upper'))
 assert info['exact_infeasibility_witness'] is None and info['mathematical_infeasibility_claimed'] is False
 assert 'stored_check' not in info and info['phase']=='solver_terminal_without_field'
 assert info['margin_buffer']==1.1 and info['acceptance_margin']=='original mu'
 assert info['internal_norm_cap'] is None and info['admission_budget']==4
 report['probes'][name]={'constraints_exactly_verified':354,'all_raw_q_coefficients_and_rhs_verified':True,
  'float_solver_arrays_match_exact_rounding':True,'original_mu_preserved':True,
  'wrong_parent_sign_rows_retained':True,'f32_parent_bytes_unchanged':True,
  'original_budget_parameter':4,'internal_norm_cap':None,
  'solver_status':2,'solver_success':False,'solver_iterations':raw['nit'],
  'candidate_created':False,'candidate_guard_and_budget_admission':'not applicable; no candidate',
  'returned_dual_or_ray':False,'exact_infeasibility_proved':False,
  'conclusion':'Only the frozen buffered floating LP was reported infeasible; original-mu exact feasibility remains unproved.'}
report['review_pass']=True
out=root/'INDEPENDENT_ORIGINAL_LP_REVIEW.json'
b=(json.dumps(report,indent=2)+'\n').encode()
with out.open('xb') as f:f.write(b)
print(json.dumps({'path':str(out),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'review_pass':True,'constraints_checked':708,'new_lp_calls':0,'exact_infeasibility_proved':False}))
