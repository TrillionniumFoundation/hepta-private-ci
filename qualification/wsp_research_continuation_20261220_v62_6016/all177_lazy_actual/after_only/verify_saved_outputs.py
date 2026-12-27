from pathlib import Path
import json,hashlib,zipfile,re,time,collections
R=Path('/tmp/wsp601614-all177-lazy-envelope-execution-20261221-v2')
S=R/'work/scientific';C=Path('/tmp/wsp601614-all177-lazy-afteronly-closeout-v62')
start=time.process_time_ns()
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(p.read_bytes())
def check(p,d):
 b=p.read_bytes();assert len(b)==d['bytes'] and sha(b)==d['sha256'],str(p)
 return b
P=read(R/'PROCESS_RECEIPT.json');V=read(S/'RESULT.json');E=read(S/'ENTRY_RESULT.json');I=read(S/'OUTPUT_INDEX.json');M=read(R/'OUTPUT_MANIFEST.json')
assert P['overall_passed'] and P['scientific_completed'] and P['collection_complete'] and P['child_returncode']==0
assert P['child_launch_attempts']==1 and not P['timeout'] and not P['unknown_launch_outcome'] and not P['errors']
assert V['scientific_completed'] and E['scientific_completed'] and not V['errors'] and not V['denied_events'] and not V['output_poisoned'] and not E['runtime_denials'] and not E['errors']
check(S/'RESULT.json',E['result']);check(S/'OUTPUT_INDEX.json',V['output_index'])
assert not I['poisoned'] and all(x['complete'] and x['fsync_completed'] for x in I['files'])
assert sum(x['bytes'] for x in I['files'])==I['physical_prefix_bytes']
for x in I['files']:check(S/x['name'],x)
actual_scientific={p.name for p in S.iterdir() if p.is_file()}
assert actual_scientific=={x['name'] for x in I['files']}|{'OUTPUT_INDEX.json','RESULT.json','ENTRY_RESULT.json'}
# Parent raw_output_bytes covers all work files, including 312-byte stdout.
assert sum(p.stat().st_size for p in (R/'work').rglob('*') if p.is_file())==P['raw_output_bytes']
for x in P['retained_outputs']:check(R/'work'/x['relative_path'],x)
manifest_names={x['name'] for x in M['files']};assert len(manifest_names)==len(M['files'])
assert {str(p.relative_to(R)) for p in R.rglob('*') if p.is_file()}==manifest_names|{'OUTPUTS.zip','OUTPUT_MANIFEST.json','PROCESS_RECEIPT.json'}
check(R/'OUTPUTS.zip',P['output_archive'])
with zipfile.ZipFile(R/'OUTPUTS.zip') as z:
 assert len(z.namelist())==len(set(z.namelist()))==len(M['files'])+1
 assert set(z.namelist())==manifest_names|{'OUTPUT_MANIFEST.json'}
 for x in M['files']:assert z.read(x['name'])==check(R/x['name'],x)
 assert z.read('OUTPUT_MANIFEST.json')==(R/'OUTPUT_MANIFEST.json').read_bytes()
 archive_members=len(z.namelist())
totals=collections.Counter();groups={};case_rows=[];conflicts=[];restored=[];branch_counts=collections.Counter();pages_count=0
def record(g):
 assert isinstance(g,list) and len(g)==3 and g[0] in [1,2,3,4,5]
 if g[0]==4:
  assert type(g[1]) is bool and isinstance(g[2],list) and len(g[2])==2
  a,b=g[2];assert re.fullmatch(r'(0|[1-9a-f][0-9a-f]*|-[1-9a-f][0-9a-f]*)',a)
  assert re.fullmatch(r'[1-9a-f][0-9a-f]*',b)
  assert g[1]==(not a.startswith('-'))
  if a=='0':assert b=='1'
 elif g[0]==5:assert g[1] is None and g[2] is None
 else:assert g[1] is True and g[2] is None
 branch_counts[str(g[0])]+=1
assert len(V['cases'])==177
for ordinal,case in enumerate(V['cases']):
 assert case['ordinal']==ordinal
 w=read(S/case['summary_file']['name']);check(S/case['summary_file']['name'],case['summary_file']);sm=w['summary'];parts=w['pages']['parts'];plan=check(S/w['abstract_plan']['name'],w['abstract_plan'])
 assert len(plan)==case['states'] and sm['case_id']==case['case_id'] and sm['ordinal']==ordinal
 tag=f"{ordinal:03d}_{case['case_id']}"
 old=(R/'frozen/data/r3/cases'/tag/'reference_r3_ACTIONS.u8').read_bytes();new=(R/'frozen/data/e6/cases'/tag/'candidate_ACTIONS.u8').read_bytes()
 assert len(old)==len(new)==len(plan)
 st=collections.Counter();negative=[0,0];state=0;first=None
 for part in parts:
  b=check(S/part['name'],part);lines=b.splitlines();assert part['complete'] and part['fsync_completed']
  assert len(b)<=524288 and len(lines)==part['completed_row_writes']<=256 and part['first_state']==state
  pages_count+=1
  for line in lines:
   assert len(line)+1<=65536
   row=json.loads(line);assert len(row)==9
   sid,a0,a1,d0,d1,selected,reason,g0,g1=row
   assert sid==state and a0==old[state] and a1==new[state] and selected==plan[state]
   assert d0 in [-1,0,1] and d1 in [-1,0,1] and len(g0)==len(g1)==2
   for g in g0+g1:
    record(g);st['numeric_gamma_records' if g[0]==4 else 'unrequested_records' if g[0]==5 else 'proof_records']+=1
   if a0==a1:
    assert reason==1 and selected==a1 and all(g[0]==1 for g in g0+g1);st['same_action']+=1
    if a0 in [0,4,5]:assert d0==d1==0
   else:
    st['different_action']+=1
    assert all(g[0]==(4 if d<0 else 2) for g,d in zip(g1,[d0,d1]))
    e6_ok=all(g[1] is True for g in g1)
    if e6_ok:assert reason==2 and selected==a1 and all(g[0]==5 for g in g0)
    else:
     assert all(g[0]==(4 if d>0 else 3) for g,d in zip(g0,[d0,d1]))
     if all(g[1] is True for g in g0):assert reason==3 and selected==a0
     else:assert reason==4 and selected==255
   st['kept_e6' if reason in [1,2] else 'restored_R3' if reason==3 else 'two_parent_sufficient_conflicts']+=1
   if reason==3:restored.append({'ordinal':ordinal,'case_id':case['case_id'],'state':state,'old':a0,'e6':a1})
   if reason==4:conflicts.append({'ordinal':ordinal,'case_id':case['case_id'],'row':row})
   for j,d in enumerate([d0,d1]):negative[j]+=d<0
   if min(d0,d1)<0:
    st['negative_delta_union']+=1
    if a0!=a1:st['changed_action_negative_union']+=1
   if first is None:first=row
   state+=1
 assert state==case['states']==w['pages']['completed_row_writes']
 assert first==sm['root_record'] and first[5]==case['root_selected_action_or_255']
 assert first[3:5]==case['root_delta_signs']
 st['states']=state;st['numeric_gamma_rows']=st['numeric_gamma_records']
 for k in ['states','same_action','different_action','kept_e6','restored_R3','two_parent_sufficient_conflicts','numeric_gamma_rows','numeric_gamma_records','proof_records','unrequested_records','negative_delta_union','changed_action_negative_union']:
  assert st[k]==case[k]==sm[k],(ordinal,k,st[k],case[k])
 assert negative==[case['negative_delta_states']['independent'],case['negative_delta_states']['learned']]
 complete=st['two_parent_sufficient_conflicts']==0;assert complete==case['complete_two_parent_sufficient_plan']
 totals.update(st);group=case['source_group']+'/'+case['stratum'];g=groups.setdefault(group,collections.Counter());g.update(st);g['worlds']+=1;g['complete_worlds']+=complete
 case_rows.append({'ordinal':ordinal,'case_id':case['case_id'],'group':group,'complete':complete,**dict(st),'negative_independent':negative[0],'negative_learned':negative[1],'root_delta_signs':case['root_delta_signs']})
assert totals['states']==76984 and sum(branch_counts.values())==4*76984
assert totals['same_action']+totals['different_action']==76984
assert totals['kept_e6']+totals['restored_R3']+totals['two_parent_sufficient_conflicts']==76984
ct=V['counts'];assert ct['worlds_completed']==177 and ct['state_plan_rows_completed']==76984
assert ct['saved_value_fraction_parses']==4*76984 and ct['saved_value_delta_subtractions']==2*76984
assert ct['numeric_gamma_rows']==ct['numeric_gamma_R3']+ct['numeric_gamma_e6']==totals['numeric_gamma_records']
assert ct['numeric_gamma_rows']==ct['selected_probability_rows_normalized']+ct['numeric_gamma_terminal_zero_rows']
assert ct['numeric_gamma_rows']<=1772 and ct['selected_edge_items']<=113408
assert ct['probability_F64_to_Fraction']==ct['selected_edge_items']
assert V['all_worlds_have_complete_two_parent_sufficient_plan']==all(x['complete'] for x in case_rows)
def save(n,v):
 b=(json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
 with (C/n).open('xb') as f:f.write(b)
 return {'name':n,'bytes':len(b),'sha256':sha(b)}
artifacts=[]
artifacts.append(save('ALL_WORLD_PLAN_COUNTS.json',{'cases':case_rows,'groups':groups,'totals':totals}))
artifacts.append(save('ALL_RESTORED_STATE_IDENTITIES.json',{'states':restored,'count':len(restored),'source':'saved completed pages; no new planner call'}))
artifacts.append(save('UNRESOLVED_ROWS.json',{'rows':conflicts,'count':len(conflicts),'sentinel':255,'not_general_value_infeasibility':True}))
cost={k:V[k] for k in ['counts','worker_cpu_ns_before_final_JSON','worker_process_cpu_total_ns_before_final_JSON','worker_wall_ns_before_final_JSON','normalized_fraction_max_bits','floating_environment_metadata_calls']}
cost['parent']={k:P[k] for k in ['child_wait4','parent_initial_rusage','parent_final_rusage','parent_cpu_increment_ns','parent_cpu_increment_ns_after_archive','parent_process_cpu_ns','parent_wall_ns','parent_wall_ns_after_archive','child_launch_attempts','physical_venue']}
cost['scope']='original reported intervals retained; parent_final_rusage sampled before archive; after_archive increment is separate; counters not machine instructions'
artifacts.append(save('PUBLIC_COST_ORIGINAL_FIELDS.json',cost))
result={'schema':'all177-lazy-after-only-byte-and-counter-review-v1','passed':True,'archive_members_verified':archive_members,'manifest_files_verified':len(M['files']),'retained_work_files_verified':len(P['retained_outputs']),'scientific_index_files_verified':len(I['files']),'scientific_files_verified':len(actual_scientific),'pages_verified':pages_count,'state_rows_verified':totals['states'],'gamma_records_verified':sum(branch_counts.values()),'branch_counts':branch_counts,'complete_worlds':sum(x['complete'] for x in case_rows),'total_worlds':177,'totals':totals,'groups':groups,'conflicts':conflicts,'original_counts':ct,'raw_output_bytes':P['raw_output_bytes'],'output_archive':P['output_archive'],'process_receipt':{'bytes':(R/'PROCESS_RECEIPT.json').stat().st_size,'sha256':sha((R/'PROCESS_RECEIPT.json').read_bytes())},'scientific_result':E['result'],'manifest_sha256':sha((R/'OUTPUT_MANIFEST.json').read_bytes()),'artifacts':artifacts,'new_Gamma_calls':0,'new_Fraction_or_probability_evaluations':0,'new_Actor_DP_training_calls':0,'output_directory_unchanged':True,'after_only_cpu_ns':time.process_time_ns()-start}
p=save('BYTE_AND_PLAN_REVIEW.json',result)
print(json.dumps({'review':p,'archive_members':archive_members,'pages':pages_count,'totals':totals,'groups':groups,'conflicts':conflicts,'complete_worlds':result['complete_worlds'],'after_only_cpu_ns':result['after_only_cpu_ns']},ensure_ascii=False))
