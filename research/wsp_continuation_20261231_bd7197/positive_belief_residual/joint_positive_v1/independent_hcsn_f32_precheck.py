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
assert result['lp_call_attempts']==1 and set(result['probes'])=={'hcsn'}
info=result['probes']['hcsn'];raw=info['raw_solver_result']
assert info['phase']=='solver_returned' and raw['status']==0 and raw['success'] is True
assert info['head_readout_rows_completed']==0 and 'stored_check' not in info
values=raw['x'];assert len(values)==60 and all(math.isfinite(v) and v>=0 for v in values)
assert f32(1+2**-24)==1 and f32(1+3*2**-24)==1+2**-22
assert f32(2**-150)==0 and f32(3*2**-150)==2**-148
name='hcsn';plan=old['probes'][name]
prior24=arr(base,name+'_prior');prior=[row+[0.0]*24 for row in prior24]
candidate=[row.copy() for row in prior]
for j in range(24):
 delta=values[j]-values[24+j]
 candidate[0][j]=f32(prior[0][j]+0.5*delta)
 candidate[1][j]=f32(prior[1][j]-0.5*delta)
for j in range(12):
 half=f32(0.5*values[48+j])
 candidate[1][24+2*j]=half;candidate[1][25+2*j]=-half
 candidate[0][24+2*j]=-half;candidate[0][25+2*j]=half
assert all(math.isfinite(v) for row in candidate for v in row)
assert all(candidate[0][j]==-candidate[1][j] for j in range(48))
payload=b''.join(f32bits(v) for row in candidate for v in row)
assert len(payload)==384
w=[[F(v) for v in row] for row in candidate];parent=[[F(v) for v in row] for row in prior]
rms=plan['rms']+fit['probes'][name]['rms'][24:]
individual=[F(rms[j])*(abs(w[0][j]-parent[0][j])+abs(w[1][j]-parent[1][j])) for j in range(48)]
metric=sum(individual)
effective=sum(F(rms[j])*abs(w[1][j]-w[0][j]-parent[1][j]+parent[0][j]) for j in range(48))
assert metric==effective
ahat=[w[1][24+2*j]-w[0][24+2*j] for j in range(12)]
assert min(ahat)>=0 and all(w[1][25+2*j]-w[0][25+2*j]==-ahat[j] for j in range(12))
assert sum(individual[24:])==sum((F(rms[24+2*j])+F(rms[25+2*j]))*ahat[j] for j in range(12))
ids=plan['constraint_row_indices'];signs=plan['constraint_signs'];mu=plan['required_margins']
assert len(ids)==len(set(ids))==354 and [rows[i]['row_id'] for i in ids]==plan['constraint_row_ids']
lower=[];plain=[];errors=[];failed=[]
for k,(i,s,m) in enumerate(zip(ids,signs,mu)):
 h=[F(v) for v in rows[i]['features'][name]+q[i]]
 score=sum(h[j]*(w[1][j]-w[0][j]) for j in range(48))
 magnitude=sum(abs(h[j]*w[r][j]) for j in range(48) for r in (0,1))
 error=gam*magnitude+tiny
 plain.append(int(s)*score-F(m));lower.append(int(s)*score-error-F(m));errors.append(error)
 if lower[-1]<0:failed.append(plan['constraint_row_ids'][k])
worst=min(range(354),key=lambda k:lower[k])
review={'schema':'hepta.joint-positive.independent-hcsn-f32-precheck.v1',
 'independent_verifier_sha256':digest((unit_root/'independent_hcsn_f32_precheck.py').read_bytes()),'python_version':sys.version.split()[0],
 'original_result_sha256':expected_result_sha,'source_freeze_sha256':digest(freeze_raw),
 'original_scientific_worker_exit_code':1,'original_failure_relabelled':False,
 'new_lp_calls':0,'new_states':0,'new_seeds':0,'new_model_forwards':0,'new_original_guard_calls':0,
 'new_expected_field_materializations':1,'production_adoptions':0,
 'role':'Independent expected-word and exact saved-row precheck; not formal candidate admission.',
 'rounding':'Python binary64 expressions followed by struct little-endian IEEE binary32 round-to-nearest/ties-even; future actual NumPy words must match.',
 'raw_solution_json_sha256':digest(json.dumps(values,separators=(',',':')).encode()),
 'expected_f32le_sha256':digest(payload),'expected_field_shape':[2,48],'expected_field_bytes':384,
 'expected_field_file':'INDEPENDENT_HCSN_EXPECTED_FROM_SAVED_X.f32le',
 'original_input_members_and_full_archives_verified':True,
 'original_constraints_checked':354,'original_mu_preserved':True,'budget':4,
 'expected_actual_two_row_cost_exact':str(metric),'expected_actual_cost_upper':outward(metric,1),
 'expected_old24_cost_exact':str(sum(individual[:24])),'expected_q24_cost_exact':str(sum(individual[24:])),
 'expected_remaining_budget_exact':str(F(4)-metric),
 'expected_budget_pass':metric<=4,'centering_and_q_nonnegative_pair_subspace_pass':True,
 'actual_two_row_and_effective_score_cost_equal':True,
 'expected_original_mu_exact_margin_pass':min(plain)>=0,
 'expected_gamma99_saved_row_margin_pass':not failed,'expected_failed_row_ids':failed,
 'expected_minimum_original_mu_excess_exact':str(min(plain)),
 'expected_minimum_gamma99_excess_exact':str(min(lower)),
 'expected_minimum_gamma99_excess_lower':outward(min(lower),-1),
 'expected_maximum_error_bound_upper':outward(max(errors),1),
 'worst_constraint':{'index':worst,'row_id':plan['constraint_row_ids'][worst],'role':plan['constraint_roles'][worst]},
 'expected_changed_old24_words':sum(f32bits(candidate[k][j])!=f32bits(prior[k][j]) for k in (0,1) for j in range(24)),
 'new_original_numpy_score_enclosed_execution':False,'formal_admission_granted':False,
 'required_next_evidence':'Formal continuation actual F32 bytes match this SHA and unchanged posterior_guard.score/certify completes with enclosure+354 original mu+budget4. Unseen quality remains separate.'}
assert review['raw_solution_json_sha256']=='8aaf1090cf8b1e0da193edc83eb56193e89eb1cf1627c2344735b78c61c7491d'
for filename,contents in [('INDEPENDENT_HCSN_EXPECTED_FROM_SAVED_X.f32le',payload),
 ('INDEPENDENT_HCSN_F32_PRECHECK.json',(json.dumps(review,indent=2,allow_nan=False)+'\n').encode())]:
 out=unit_root/filename
 with out.open('xb') as f:f.write(contents)
 print(json.dumps({'path':str(out),'bytes':len(contents),'sha256':digest(contents)}))
print(json.dumps({'expected_budget_pass':review['expected_budget_pass'],
 'expected_gamma99_saved_row_margin_pass':review['expected_gamma99_saved_row_margin_pass'],
 'actual_cost_upper':review['expected_actual_cost_upper'],
 'minimum_gamma99_excess_lower':review['expected_minimum_gamma99_excess_lower'],
 'formal_admission_granted':False,'new_lp_calls':0,'new_original_guard_calls':0}))
