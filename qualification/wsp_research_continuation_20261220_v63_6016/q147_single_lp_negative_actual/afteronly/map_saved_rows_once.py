"""Saved JSON/F64 decoding and eight scalar subtractions only, no dot or solver."""
from pathlib import Path
import hashlib,json,struct
from fractions import Fraction as F
R=Path('/tmp/wsp601614-six-root-Q147-single-lp-execution-20261221-v2')
S=R/'work/scientific';C=Path('/tmp/wsp601614-q147-lp-v2-closeout-20261221')
def pin(d):return {'bytes':len(d),'sha256':hashlib.sha256(d).hexdigest()}
def read(n):return json.loads((S/n).read_bytes())
def pages(n):
 meta=read(n);rows=[]
 for p in meta['parts']:
  raw=(S/p['name']).read_bytes()
  assert pin(raw)=={k:p[k] for k in ('bytes','sha256')} and p['first_row']==len(rows)
  one=[json.loads(x) for x in raw.splitlines()]
  assert len(one)==p['completed_row_writes'];rows.extend(one)
 assert len(rows)==meta['rows'];return rows
a=pages('NEW_COMPARISON_ROWS_INDEX.json');v=pages('NEW_STORED_COMPARISONS_INDEX.json')
assert len(a)==len(v)==5086
failed=[]
for i,(x,y) in enumerate(zip(a,v)):
 assert y[0]==i and y[2]==x['rhs_dyadic'] and y[3]==x['strict']
 if not y[4]:failed.append(i)
assert failed==read('NEW_STORED_COMPARISONS_RESULT.json')['failed_indices']
solver=read('SOLVER_RETURN_ORIGINAL.json')['fields']
def array(x):
 z=x['array'];raw=b''
 for p in z['parts']:
  d=(S/p['name']).read_bytes();assert pin(d)=={k:p[k] for k in ('bytes','sha256')};raw+=d
 assert len(raw)==z['bytes'];return raw
point=array(solver['x'])
assert point==(S/'SOLE_RETURNED_ENDPOINT_148.f64le').read_bytes()
assert point[:1176]==(S/'CANDIDATE_INPUT_Q147.f64le').read_bytes()
tau=struct.unpack('<d',point[-8:])[0]
assert struct.unpack('<d',bytes.fromhex(solver['fun']['F64_little_endian']))[0]==-tau
residual=array(solver['ineqlin']['residual']);rows=[]
for i in failed:
 x=a[i];y=v[i];lhs=F(int(y[1][0],16),1<<y[1][1]);rhs=F(int(y[2][0],16),1<<y[2][1]);slack=lhs-rhs
 assert slack<0 or(x['strict'] and slack==0)
 b=residual[i*8:i*8+8];reported=struct.unpack('<d',b)[0]
 rows.append({'row':i,'ordinal':x['state'][0],'world':x['state'][1],'state':x['state'][2],
 'target':x['target'],'opponent':x['opponent'],'strict':x['strict'],'terms':x['terms'],
 'lhs_exact_saved':str(lhs),'rhs_exact_saved':str(rhs),'stored_slack_exact':str(slack),
 'stored_slack_display':format(float(slack),'.17g'),'solver_residual_F64_LE':b.hex(),
 'solver_reported_residual':reported,'reported_active_boundary':reported==0.0,
 'exact_pre_RN_dot_recomputed':False,'RN_causal_decomposition_claimed':False})
old=read('EXACT_ORIGINAL46686_RESULT.json');geometry=read('CANDIDATE_GEOMETRY_RESULT.json')
process=json.loads((R/'PROCESS_RECEIPT.json').read_bytes());result=read('RESULT.json')
summary={'key':result['key'],'whole_scientific_completed':False,
 'reported_body_status':result['report']['status'],'ending_errors':result['errors'],
 'ending_denials':result['denied_events'],'candidate':read('CANDIDATE_STORAGE_RESULT.json'),
 'LP':{'status':solver['status'],'success_reported':solver['success'],'message':solver['message'],
 'iterations':solver['nit'],'tau':tau,'tau_exact_stored_F64':str(F.from_float(tau)),
 'tau_F64_LE':point[-8:].hex(),'exact_optimality_claimed':False},
 'new_rows':{'all':5086,'strict':sum(x['strict'] for x in a),'weak':sum(not x['strict'] for x in a),
 'eight_failed_rows':rows,'compiled_and_posterior_rows_joined':10172},
 'original46686':{'old_failed':len(old['old_failed_indices']),'new_failed':len(old['new_failed_indices']),
 'all_comparisons':46686,'old_min_exact':old['old_minimum_slack_exact'],
 'new_min_exact':old['new_minimum_slack_exact'],
 'old_min_display':format(float(F(old['old_minimum_slack_exact'])),'.17g'),
 'new_min_display':format(float(F(old['new_minimum_slack_exact'])),'.17g'),
 'not_present_in_LP_hard_constraints':True},
 'geometry':geometry,'norm_squared_display':format(float(F(geometry['full196_norm_squared'])),'.17g'),
 'costs_original':read('COST_AND_COUNTS.json'),
 'wait4_original':process['child_wait4'],'parent_CPU_after_archive_ns':process['parent_cpu_increment_ns_after_archive'],
 'parent_wall_after_archive_ns':process['parent_wall_ns_after_archive'],
 'afteronly_operations':{'saved_JSON_records_joined':10172,'saved_scalar_slack_subtractions':8,
 'new_dot_or_solver_or_forward_or_DP':0,'new_candidate_or_parameter_selection':0}}
p=C/'SAVED_RESULT_AND_EIGHT_FAILED_ROWS.json'
with p.open('x') as f:f.write(json.dumps(summary,sort_keys=True,indent=2)+'\n')
print(json.dumps({'path':str(p),**pin(p.read_bytes()),'LP':summary['LP'],
 'failed_rows':rows,'old':summary['original46686'],'norm2':summary['norm_squared_display']}))

