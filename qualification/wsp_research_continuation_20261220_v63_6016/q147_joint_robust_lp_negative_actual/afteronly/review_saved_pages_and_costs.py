"""After-only saved pages, byte identities and counts; no numerical target."""
from pathlib import Path
from decimal import Decimal
from collections import Counter
import hashlib,json,time
R=Path('/tmp/wsp601614-six-root-Q147-joint-robust-lp-execution-20261221-v1')
S=R/'work/scientific'
C=Path('/tmp/wsp601614-q147-joint-robust-lp-v1-closeout-20261221')
c0=time.process_time_ns();w0=time.monotonic_ns()
def read(n):return json.loads((S/n).read_bytes())
def pin(p):
 b=Path(p).read_bytes()
 return dict(path=str(p),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def rows(index):
 a=[];size=0
 for p in index['parts']:
  b=(S/p['name']).read_bytes();lines=b.splitlines(keepends=True)
  assert len(b)==p['bytes'] and hashlib.sha256(b).hexdigest()==p['sha256']
  assert p['complete'] and p['fsync_completed'] and p['first_row']==len(a)
  assert len(lines)==p['completed_row_writes'] and len(lines)<=index['page_rows_max']
  assert len(b)<=index['page_bytes_max'] and all(x.endswith(b'\n') and len(x)<=index['row_bytes_max'] for x in lines)
  a.extend(json.loads(x) for x in lines);size+=len(b)
 assert len(a)==index['rows']
 return a,dict(rows=len(a),pages=len(index['parts']),bytes=size)
res=read('RESULT.json');cnt=res['counts'];cost=read('COST_AND_COUNTS.json')
entry=read('ENTRY_RESULT.json');proc=json.loads((R/'PROCESS_RECEIPT.json').read_bytes())
assert cost['counts']==cnt and res['key']==entry['key']==proc['scientific_key']
assert all(x['scientific_completed'] for x in (res,entry,proc))
assert proc['overall_passed'] and proc['collection_complete'] and not proc['timeout'] and not proc['unknown_launch_outcome']
assert not res['errors'] and not res['denied_events'] and not res['output_poisoned']
j,jp=rows(read('JOINT_ROBUST_ROWS_INDEX.json'));n,np=rows(read('NEW_COMPARISON_ROWS_INDEX.json'))
r,rp=rows(read('RN32_COORDINATE_CUSHIONS_INDEX.json'));d,dp=rows(read('ORIGINAL_DOMAIN_RESULT.json')['rows'])
assert (len(j),len(n),len(r),len(d))==(18251,5086,147,147)
assert [x['coordinate'] for x in r]==[x['coordinate'] for x in d]==list(range(147))
assert all(x['original_inward_box'] and not x['COMMON_inner_reserve_used'] for x in r)
assert all(not x['COMMON_reserve_bounds_used_for_proposal'] for x in d)
origins=Counter();old_terms=new_terms=strict=constant=0
for i,x in enumerate(j):
 assert x['original_rhs_unchanged'] and x['upper_RHS_is_conservative']
 assert len(x['source_identity'])==6 and 0<=x['terms']<=98
 assert len(x['upper_guarded_RHS_F64_LE'])==len(x['previous_guarded_RHS_F64_LE'])==16
 if i<13165:
  assert x['family']=='old_original' and x['source_identity'][0]==i and not x['tau_on_new_strict'] and x['terms']>0
  origins[x['source_identity'][1]]+=1;old_terms+=x['terms']
 else:
  k=i-13165;y=n[k]
  assert x['family']=='new_root' and x['source_identity']==[k]+y['state']+[y['target'],y['opponent']]
  assert x['terms']==y['terms'] and x['tau_on_new_strict']==y['strict']
  new_terms+=x['terms'];strict+=int(y['strict']);constant+=int(y['terms']==0)
assert origins=={0:8865,1:4300}
assert (old_terms,new_terms,strict,constant)==(695261,219912,2506,1336)
assert old_terms==cnt['old_original_reserve_products']==cnt['old_nonzero_coefficients_lifted']
assert new_terms==cnt['new_root_reserve_products']
assert old_terms+new_terms==cnt['LP_coefficient_conversions']==915173
assert cnt['joint_rows_constructed']==cnt['LP_rhs_conversions']==cnt['RHS_directed_enclosure_checks']==18251
assert cnt['RHS_nearest_F64_seeds']==18251 and cnt['RHS_F64_exact_lifts']==54753
assert cnt['RHS_nextafter_calls']==18251+cnt['RHS_upward_corrections']==26792
assert cnt['old_dense_coefficient_words_scanned']==1935255
problem=read('JOINT_LP_ACTUAL_PROBLEM.json')
def array(a,shape):
 assert a['shape']==shape and a['dtype']=='<f8'
 size=8
 for k in shape:size*=k
 assert a['bytes']==size==sum(p['bytes'] for p in a['parts'])
 for p in a['parts']:
  b=(S/p['name']).read_bytes()
  assert p['complete'] and p['fsync_completed'] and len(b)==p['bytes'] and hashlib.sha256(b).hexdigest()==p['sha256']
 return size
cursor=0;ab=bb=0
for p in problem['matrix_pages']:
 assert p['first']==cursor and cursor<p['last']<=min(cursor+256,18251)
 count=p['last']-cursor;ab+=array(p['A'],[count,148]);bb+=array(p['b'],[count]);cursor=p['last']
assert cursor==18251 and len(problem['matrix_pages'])==72 and (ab,bb)==(21609184,146008)
ob=array(problem['objective'],[148]);bounds=array(problem['bounds'],[148,2])
assert ab+bb+ob+bounds==cnt['retained_numeric_array_bytes']==21758744
solver=read('SOLVER_RETURN_ORIGINAL.json');s=solver['fields'];end=read('SOLE_ENDPOINT_STATUS.json')
assert (s['status'],s['success'],s['nit'],s['x'],s['fun'])==(2,False,855,None,None)
assert s['ineqlin']['marginals'] is None and s['ineqlin']['residual'] is None
assert not end['finite_complete_endpoint_available'] and end['solver_status']==2
assert cnt['solver_calls_started']==cnt['solver_calls_returned']==1
assert cnt['candidate_freeze_started']==cnt['candidate_RN32_calls']==cnt['candidate_RN32_coordinates_started']==0
assert all(cnt[k]==0 for k in ('new_Actor_calls','new_forward_calls','new_H_calls','new_B_dot_calls','new_DP_calls','new_native_head_calls','new_training_calls','B49_RN32_calls'))
names={x['name'] for x in read('OUTPUT_INDEX.json')['files']}
assert not any(x.startswith(('CANDIDATE_','NEW_STORED_COMPARISONS','SOLE_RETURNED_ENDPOINT')) or x=='EXACT_ORIGINAL46686_RESULT.json' for x in names)
assert len(cost['completed_and_partial_stages'])==9 and all(x['completed'] for x in cost['completed_and_partial_stages'])
wait=proc['child_wait4'];cpu=Decimal(str(wait['ru_utime']))+Decimal(str(wait['ru_stime']))
parent=Decimal(proc['parent_cpu_increment_ns_after_archive'])/Decimal(10**9)
out={
 'scope':'saved page order/schema/counters and raw array hashes/shapes only; no E/RHS/dot/solver recomputation',
 'source':pin(Path(__file__)),'result':pin(S/'RESULT.json'),'process':pin(R/'PROCESS_RECEIPT.json'),
 'byte_review':pin(C/'COMPLETE_BYTE_REVIEW.json'),
 'saved_pages':{'joint_reserve':jp,'new_comparison':np,'coordinate_cushion':rp,'original_domain':dp},
 'old_origin_rows':dict(origins),'old_reserve_products':old_terms,'new_reserve_products':new_terms,
 'new_strict_rows':strict,'new_weak_rows':len(n)-strict,'new_constant_rows':constant,
 'matrix_logical_pages':72,'matrix_bytes':ab,'rhs_bytes':bb,'retained_numeric_array_bytes':ab+bb+ob+bounds,
 'all_saved_row_order_and_cross_identity_verified':True,'all_saved_byte_lengths_and_close_flags_verified':True,
 'all_raw_array_bytes_verified_no_float_decode':True,'solver_original_fields':s,'solver_original_warnings':solver['warnings'],
 'new_candidates':0,'new_candidate_RN32':0,'new_candidate_geometry_or_old_new_posteriors_run':False,
 'fixed_old_scalar_checks':{'old_constant':cnt['saved_old_constant_predicates_checked'],'new_constant':cnt['saved_new_constant_predicates_checked'],'B_trust':cnt['saved_fixed_B_trust_predicates_checked']},
 'new_exact_continuous_or_F32_infeasibility_proof':False,'saved_Farkas_or_support_proof':None,
 'cost':{'each_stage':cost['completed_and_partial_stages'],'stage_CPU_ns_sum':sum(x['CPU_ns'] for x in cost['completed_and_partial_stages']),
 'worker_CPU_ns':cost['worker_CPU_ns'],'worker_wall_ns':cost['worker_wall_ns'],'child_wait4_original':wait,
 'child_CPU_seconds_from_displayed_rusage':str(cpu),'parent_CPU_after_archive_ns':proc['parent_cpu_increment_ns_after_archive'],
 'child_plus_parent_CPU_seconds':str(cpu+parent),'parent_wall_after_archive_ns':proc['parent_wall_ns_after_archive'],
 'raw_work_bytes':proc['raw_output_bytes'],'archive_bytes':proc['output_archive']['bytes'],
 'LP_stage_includes_numeric_assembly_and_retention_not_pure_solver':True},
 'new_Actor_DP_native_training_calls':0,'new_numerical_target_imports_or_calls':0,
 'bookkeeping_CPU_ns':time.process_time_ns()-c0,'bookkeeping_wall_ns':time.monotonic_ns()-w0}
p=C/'SAVED_PAGES_COUNTS_AND_BUDGET_REVIEW.json'
with p.open('x') as f:f.write(json.dumps(out,sort_keys=True,indent=2)+'\n')
print(json.dumps({'path':str(p),**{k:pin(p)[k] for k in ('bytes','sha256')},'solver_status':2,'nit':855,'CPU_seconds':str(cpu+parent),'new_target_calls':0}))
