import ast,hashlib,json
from pathlib import Path
ROOT=Path('/workspace/scratch/601614ff46a5')
HERE=ROOT/'root_wsp_v72/protected_trust_region_v80'
OLD=ROOT/'root_wsp_v72/rank4_norm_bound_v75'
def pin(p):
 b=p.read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(name,x):
 p=HERE/name
 raw=(json.dumps(x,sort_keys=True,indent=2)+'\n').encode() if not isinstance(x,str) else x.encode()
 with p.open('xb') as h:h.write(raw)
 return pin(p)
text=(OLD/'local_entry.py').read_text()
text=text.replace('norm_worker','trust_region_worker').replace('rank4-norm','protected-trust-region-v80').replace('norm_science','protected_trust_region_science')
text=text.replace('COMPLETED_NORM_DIAGNOSTIC','COMPLETED_PROTECTED_RESPONSE_DIAGNOSTIC')
text=text.replace("('COMPLETED_PROTECTED_RESPONSE_DIAGNOSTIC', 'UNRESOLVED_RESOURCE_CAP')","('COMPLETED_PROTECTED_RESPONSE_DIAGNOSTIC', 'BLOCKED_FIXED_OTHER_BUDGET', 'UNRESOLVED_RESOURCE_CAP')")
text=text.replace("'new_training': 0","'new_full_model_training': 0")
text=text.replace('Single bounded local norm diagnostic','Single bounded protected-response diagnostic')
ast.parse(text);ast.parse((HERE/'trust_region_worker.py').read_text())
write('local_entry.py',text)
q=json.loads((OLD/'PROTOCOL_FROZEN.json').read_bytes())
q['schema']='hepta.protected-response-trust-region-protocol.v80'
q['pre_execution_revision']=2
q['output']['journal_fsync']='explicit sync=True SVD begin/return and solve begin, plus final close; ordinary MM intents are complete unbuffered writes, not individually fsynced; exact arithmetic and PGD counters persist in normal final outputs, not at every operation'
q['key']='wsp601614-pocket4-protected-trust-region-workspace-v80'
q['norm_actual_root']=str(OLD/'actual')
q['execution']['task_pycache_prefix']=str(HERE/'unused_pycache')
worker_ast=ast.parse((HERE/'trust_region_worker.py').read_text())
q['operation_caps']=next(ast.literal_eval(n.value) for n in worker_ast.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='CAPS' for t in n.targets))
q['scientific_contract']={'features':'ACT280 protected; PRICE224 target; same 72 saved samples','full_model_forward':0,'full_model_training':0,'projected_gradient_steps':2000,'new_data':0,'production_mutation':0,'candidate_count_if_feasible':4,'solver':'2 untruncated SVDs + 1 fixed B inverse + max80 secular bisection','budget':'original exact layer radius and global radius after max(ideal,CPU) fixed-other-layer reservation; design guard 2^-12','norms':'exact dyadic ideal BA and exact stored CPU effective words','quality_qualified':False,'F64_optimization_is_numerical_not_interval_proof':True,'original_rank_proof_recomputed':False}
extra=[HERE/'build_protocol.py',HERE/'local_entry.py',HERE/'trust_region_worker.py',HERE/'METHOD_BEFORE_EXECUTION_ZH.md',
       OLD/'actual/RESULT.json',OLD/'actual/TERMINAL.json',OLD/'actual/ANCHOR_RELATIVE_TARGET_EXACT.json',
       ROOT/'root_wsp_v72/rank4_candidate_v75/actual/BASELINE_RANK4.safetensors',
       ROOT/'root_wsp_v72/Protected_Response_Trust_Region_Direct_Edit_ZH.md']
paths={r['path']:r for r in q['bound_files']}
for p in extra:paths[str(p)]={'path':str(p),**pin(p)}
q['bound_files']=[paths[p] for p in sorted(paths)]
for r in q['bound_files']:assert pin(Path(r['path']))=={k:r[k] for k in ('bytes','sha256')}
qp=write('PROTOCOL_FROZEN.json',q)
freeze={'schema':'hepta.protected-response-source-freeze.v80','science_calls':0,'source_AST_checks':2,
'state':'FROZEN_BEFORE_EXECUTION','protocol':qp,'wrapper':pin(HERE/'local_entry.py')}
write('SOURCE_FREEZE.json',freeze)
req={'key':q['key'],'maximum_launches':1,'retries':0,'outer_timeout_seconds':65,'kill_after_seconds':2,
'command':['timeout','-k','2','65',q['python_executable']['path'],'-B',str(HERE/'local_entry.py')],
'cwd':str(ROOT),'environment':{'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1'},
'protocol':qp,'wrapper':pin(HERE/'local_entry.py'),'worker':pin(HERE/'trust_region_worker.py'),
'new_full_model_calls':0,'source_review_required_before_execution':True}
write('REQUEST_FROZEN.json',req)
print(json.dumps({'protocol':qp,'worker':pin(HERE/'trust_region_worker.py'),'wrapper':pin(HERE/'local_entry.py'),'bound_files':len(q['bound_files']),'request':pin(HERE/'REQUEST_FROZEN.json')},sort_keys=True))

