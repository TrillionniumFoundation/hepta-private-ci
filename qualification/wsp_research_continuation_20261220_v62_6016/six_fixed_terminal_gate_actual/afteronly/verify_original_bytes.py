"""After-only archive, stream bytes and saved metadata; never calls a target."""
from pathlib import Path
import hashlib,json,time,zipfile

R=Path('/tmp/wsp601614-six-root-fixed-terminal-gate-execution-20261221-v1')
B=Path('/tmp/wsp601614-six-constant-gate-preparation-v1')
O=Path('/tmp/wsp601614-six-constant-afteronly-v62')
start=time.process_time_ns()
def need(ok,text):
    if not ok:raise ValueError(text)
def p(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def check(raw,item):need(p(raw)=={k:item[k] for k in ('bytes','sha256')},'whole original byte pin')
def js(path,value):
    with path.open('x') as f:json.dump(value,f,sort_keys=True,indent=2);f.write('\n')
receipt=json.loads((R/'PROCESS_RECEIPT.json').read_bytes())
need(receipt['overall_passed'] is True and receipt['scientific_completed'] is True
     and receipt['collection_complete'] is True and receipt['child_returncode']==0
     and receipt['child_launch_attempts']==1 and not receipt['unknown_launch_outcome']
     and not receipt['timeout'] and not receipt['errors'],'complete independent parent')
zip_raw=(R/'OUTPUTS.zip').read_bytes();check(zip_raw,receipt['output_archive'])
manifest=json.loads((R/'OUTPUT_MANIFEST.json').read_bytes())['files']
with zipfile.ZipFile(R/'OUTPUTS.zip') as z:
    expected={x['name']:x for x in manifest}
    expected['OUTPUT_MANIFEST.json']=p((R/'OUTPUT_MANIFEST.json').read_bytes())
    need(len(z.namelist())==len(expected) and set(z.namelist())==set(expected),'all archive members')
    for name,item in expected.items():
        raw=z.read(name);check(raw,item);need(raw==(R/name).read_bytes(),'archive equals original on disk')
work=R/'work';sci=work/'scientific'
actual={str(x.relative_to(work)):x for x in work.rglob('*') if x.is_file()}
retained={x['relative_path']:x for x in receipt['retained_outputs']}
need(set(actual)==set(retained),'all work files')
for name,path in actual.items():check(path.read_bytes(),retained[name])
result_raw=(sci/'RESULT.json').read_bytes();result=json.loads(result_raw)
entry=json.loads((sci/'ENTRY_RESULT.json').read_bytes())
need(result['scientific_completed'] is True and result['constant_gate_passed'] is True
     and not result['errors'] and not result['denied_events'] and not result['output_poisoned'],
     'saved complete comparison result')
need(entry['scientific_completed'] is True and entry['entry_exit_code']==0
     and not entry['errors'] and not entry['runtime_denials'],'saved complete entry')
check(result_raw,entry['result'])
index_raw=(sci/'OUTPUT_INDEX.json').read_bytes();check(index_raw,result['output_index'])
index=json.loads(index_raw);items={x['name']:x for x in index['files']}
need(set(x.name for x in sci.iterdir())==set(items)|{'RESULT.json','ENTRY_RESULT.json','OUTPUT_INDEX.json'},
     'exact complete scientific index')
for name,item in items.items():
    need(item['complete'] and item['fsync_completed'],'no incomplete output');check((sci/name).read_bytes(),item)
protocol=json.loads((B/'PROTOCOL_FROZEN.json').read_bytes())
summaries=[];hex_word_checks=0;source_slices=0;first_legal_comparisons=0;constant_comparisons=0
for ordinal,(saved,selected) in enumerate(zip(result['rows'],protocol['selected'])):
    raw=(sci/saved['row_result']['name']).read_bytes();check(raw,saved['row_result']);row=json.loads(raw)
    need(saved['identity']==selected['identity']
         and saved['constant_rows_passed']==row['constant_rows_passed']
         and saved['fixed_terminal_checks']==row['fixed_terminal_checks'],'all saved row metadata agrees')
    qraw=(sci/row['q6_output']['name']).read_bytes();check(qraw,row['q6_output'])
    original=row['original_source_pins']['forward'];forward=Path(original['path']).read_bytes();check(forward,original)
    offset=row['original_forward_offset_bytes']
    need(qraw==forward[offset:offset+48],'same original 48-byte slice, no numeric comparison')
    source_slices+=1
    for j,word in enumerate(row['q6_words']):
        need(qraw[8*j:8*j+8].hex()==word['raw_word_little_endian_hex']
             and qraw[8*j:8*j+8][::-1].hex()==word['raw_word_hex'],'saved raw word spelling')
        hex_word_checks+=1
    first_legal_comparisons+=sum(row['mask'])-1
    constant_comparisons+=len(row['fixed_terminal_checks'])
    summaries.append({'ordinal':row['ordinal'],'case_id':row['case_id'],'state':row['state'],
                      'mask':row['mask'],'e6_action':row['saved_e6_action'],
                      'R3_target':row['saved_r3_target'],'fixed_terminal_checks':row['fixed_terminal_checks'],
                      'constant_rows_passed':row['constant_rows_passed'],'scope':row['scope']})
need(hex_word_checks==36 and source_slices==6 and first_legal_comparisons==23
     and constant_comparisons==4,'saved stream metadata counts')
counts=result['counts']
need(counts['selected_states_completed']==6 and counts['saved_F64_word_reads']==36
     and counts['finite_word_checks']==36 and counts['saved_score_descriptions']==36
     and counts['saved_first_legal_calls']==6 and counts['saved_first_legal_comparisons']==23
     and counts['fixed_terminal_target_comparisons']==4,'saved actual counters')
need(json.loads((R/'control/BEFORE_SOURCE_READBACK.json').read_bytes())
     ==json.loads((R/'control/AFTER_SOURCE_READBACK.json').read_bytes()),'same complete source closure')
events=[json.loads(x) for x in (sci/'PHASE_EVENTS.jsonl').read_text().splitlines()]
need(len(events)==14 and events[-1]['stage']=='terminal_computation'
     and events[-1]['comparison_body_completed'] is True,'all six start/end and terminal events')
js(O/'SAVED_SIX_ROW_SUMMARY.json',{'rows':summaries,'counts':counts,
   'only_saved_metadata_and_byte_spelling_compared':True,'new_numeric_order_comparisons':0})
js(O/'SAVED_COST_AND_FENV.json',{'child_wait4':receipt['child_wait4'],
   'parent_initial_rusage':receipt['parent_initial_rusage'],'parent_final_rusage_prearchive':receipt['parent_final_rusage'],
   'parent_cpu_increment_ns_prearchive':receipt['parent_cpu_increment_ns'],
   'parent_cpu_increment_ns_afterarchive':receipt['parent_cpu_increment_ns_after_archive'],
   'parent_wall_ns_afterarchive':receipt['parent_wall_ns_after_archive'],
   'worker_cpu_ns_before_final_JSON':result['worker_cpu_ns_before_final_JSON'],
   'worker_process_cpu_total_ns_before_final_JSON':result['worker_process_cpu_total_ns_before_final_JSON'],
   'worker_wall_ns_before_final_JSON':result['worker_wall_ns_before_final_JSON'],
   'fenv_calls':result['floating_environment_metadata_calls'],
   'before':json.loads((sci/'RUNTIME_BEFORE.json').read_bytes()),
   'after':json.loads((sci/'RUNTIME_AFTER.json').read_bytes()),
   'old_Actor_DP_or_generation_costs_not_relabelled':True})
review={'schema':'six-constant-afteronly-complete-byte-review-v1','status':'ALL_ORIGINALS_BYTE_VERIFIED',
        'archive':p(zip_raw),'archive_members':len(expected),'archive_uncompressed_bytes':sum(x['bytes'] for x in expected.values()),
        'work_files':len(actual),'work_bytes':sum(x['bytes'] for x in retained.values()),
        'scientific_files':len(items)+3,'whole_original_q6_slices_compared':source_slices,
        'saved_word_spellings_compared':hex_word_checks,'phase_rows':len(events),
        'scientific_completed':True,'constant_gate_passed':True,'errors':[],
        'new_numeric_order_comparisons':0,'new_Actor_forward_DP_Fraction_solver_native':0,
        'afteronly_cpu_ns_before_final_review':time.process_time_ns()-start,
        'scope':'Hash/member/index and saved-field correspondence only; did not import/call the scientific worker or redo its finite-order/first-legal comparisons.'}
js(O/'BYTE_REVIEW.json',review)
print(json.dumps(review,sort_keys=True))
