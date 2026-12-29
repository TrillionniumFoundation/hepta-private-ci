"""Read-only identity, syntax and SAVED-return comparisons; no candidate imports.
No Core, FFI, quantizer, model, reference, ODE, exp, log, H or network calls.
Only native git cat-file reads of already fetched immutable historical blobs.
"""
from pathlib import Path
from fractions import Fraction
from collections import Counter
import ast, base64, csv, hashlib, io, json, math, re, struct, subprocess, sys, time, traceback

ROOT = Path(__file__).resolve().parent
WORK = ROOT.parent
CAN = ROOT / 'canonical'
REPO = WORK / 'hepta-private-ci'
RP = 'research/hcsn_foundation_20261227/'
FP = 'tools/hcsn/foundation_20261227/'
NP = 'tools/hcsn/direct_stem_20261227/hia_renewal/'
CHECKS = []
DETAILS = {}

def sha(b): return hashlib.sha256(b).hexdigest()
def blob(b): return hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest()
def canon(x): return json.dumps(x, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()
def frac(x): return Fraction.from_float(x) if isinstance(x, float) else Fraction(x)
def fj(x): return {'numerator':str(x.numerator), 'denominator':str(x.denominator), 'display_approximation':float(x)}
def check(name, condition, detail=None):
    row={'check':name, 'passed':bool(condition)}
    if detail is not None: row['detail']=detail
    CHECKS.append(row)
    return row['passed']
def raw(path): return (CAN/path).read_bytes()
def obj(path): return json.loads(raw(path))
def read_git_blob(identity):
    if re.fullmatch('[0-9a-f]{40}',identity) is None: raise ValueError('Only fixed full Git blob identifiers')
    p=subprocess.run(['git','-C',str(REPO),'cat-file','blob',identity],capture_output=True,timeout=15,check=True)
    return p.stdout

def variant_identity(data, expected):
    if sha(data)==expected: return 'raw_bytes'
    x=json.loads(data)
    if sha(canon(x))==expected: return 'sorted_compact_UTF8_JSON_without_LF'
    return None

def logcheck(prefix, log):
    for stream in ['stdout','stderr']:
        d=log[stream]; b=bytes.fromhex(d['bytes_hex'])
        check(prefix+'/'+stream+'/complete_words',len(b)==d['size']==d['next_offset'] and d['offset']==0 and d['eof'] is True and b==d['text'].encode())

def main():
    inv=json.loads((ROOT/'INVENTORY.json').read_bytes())
    entries=inv['entries']; bypath={e['path']:e for e in entries}
    check('coverage/256_unique_paths',len(bypath)==len(entries)==256)
    check('coverage/42_commits',inv['identity']['commits']==42)
    new=[]; inherited=[]; parsed=[]; all_data={}
    for e in entries:
        p=CAN/e['path']
        if p.is_file(): new.append(e); b=p.read_bytes()
        else:
            inherited.append(e); p=Path(e['prior_review']['local']); b=p.read_bytes()
            check('inherited_scope/'+e['path'],e['prior_review']['sha256']==e['sha256'] and e['prior_review']['git_blob']==e['git_blob'])
        all_data[e['path']]=b
        check('body_identity/'+e['path'],len(b)==e['bytes'] and sha(b)==e['sha256'] and blob(b)==e['git_blob'])
        if e in new and (e['path'].endswith('.py') or e['path'].endswith('.py.txt')):
            ast.parse(b,filename=e['path']); parsed.append(e['path']);check('AST_only/'+e['path'],True)
        if e in new and e['path'].endswith('.json'): json.loads(b)
    check('coverage/partition',len(new)==79 and len(inherited)==177 and sum(e['bytes'] for e in new)==3189554)
    prior_pins=json.loads((ROOT/'PRIOR_REVIEW_PINS.json').read_bytes())
    for folder,pins in prior_pins.items():
        for name,pin in pins.items():
            b=(WORK/folder/name).read_bytes();check('prior_review_pin/'+folder+'/'+name,len(b)==pin['bytes'] and sha(b)==pin['sha256'])
    DETAILS['coverage']={'new_complete_bodies':len(new),'new_bytes':sum(e['bytes'] for e in new),'inherited_exact_bodies':len(inherited),'AST_only_files':parsed,'AST_only_count':len(parsed)}
    tsv_details=[]
    for rel in [RP+'hia/FILES_SHA256.tsv',RP+'hia_renewal/FILES_SHA256.tsv',RP+'hia_renewal/PRE_EXPLICIT_GATES_FILES_SHA256.tsv']:
        rows=list(csv.DictReader(io.StringIO(raw(rel).decode()),delimiter='\t'))
        for i,row in enumerate(rows):
            expected=row['sha256']; b=all_data.get(row['path']); origin='fixed_head_or_inherited_exact_body'
            if b is None or sha(b)!=expected:
                if 'git_blob' in row:
                    b=read_git_blob(row['git_blob']);origin='historical_Git_blob_read_only'
                elif row['path']=='research/hcsn_foundation_20261227/HCSN_PFT_AUDIT.md' and expected=='9d55bf47a7edcdd6febca68c23f17b4a2bcab7dcb74479567392ecb5817478a4':
                    b=(ROOT/'historical_source_pins/HCSN_PFT_AUDIT.original.md').read_bytes();origin='retained_pinned_historical_markdown_bb62cf0'
                else:
                    raise ValueError('Unresolved source listed by historical TSV: '+row['path'])
            check('TSV/'+rel+'/'+str(i),sha(b)==expected and len(b)==int(row['bytes']) and ('git_blob' not in row or blob(b)==row['git_blob']))
            tsv_details.append({'manifest':rel,'path':row['path'],'sha256':expected,'bytes':int(row['bytes']),'origin':origin})
    DETAILS['TSV_rows']=tsv_details
    group_details={}
    for group,core_rel,work_rel,elf_rel,total,nreturn,ntrap in [
        ('hia',FP+'hia/q24_lerp.core.json',FP+'hia/workload.json',RP+'hia/q24_lerp.so.base64',196,189,7),
        ('hia_renewal',NP+'renewal.core.json',NP+'workload.json',NP+'renewal.so.base64',268,256,12)]:
        pfx=RP+group+'/'
        work=obj(work_rel); full=obj(pfx+'NATIVE_MEASUREMENTS.json'); m=full.get('fields',full)
        build=obj(pfx+'NATIVE_BUILD.json'); ev=obj(pfx+'EVALUATION_RECEIPT.json'); summary=obj(pfx+'NATIVE_SUMMARY.json')
        core_sha=sha(canon(obj(core_rel))); native=base64.b64decode(raw(elf_rel).strip(),validate=True); elfsha=sha(native)
        check(group+'/ELF_identity',elfsha==build['native_artifact']['sha256']==build['native_build']['artifact_sha256'] and len(native)==build['native_build']['artifact_bytes'])
        check(group+'/ELF_header_only',native[:7]==b'\x7fELF\x02\x01\x01' and struct.unpack_from('<HH',native,16)==(3,62))
        check(group+'/Core_canonical_identity',core_sha==build['core_sha256']==ev['candidate_core_sha256']==ev['baseline_core_sha256'])
        check(group+'/workload_scope',work['repetitions']==1 and work['warmup_iterations']==0 and len(work['cases'])==total==len(m['observations'])==m['planned_cases'])
        check(group+'/unchanged_artifact',m['baseline_artifact']==m['candidate_artifact']==build['native_artifact'] and m['baseline_value']==m['candidate_value']==str(len(native)) and m['outcome']=='unchanged' and m['metric']=='artifact_bytes' and m['improvement_ratio']==0)
        check(group+'/evaluation_scope',ev['adopted'] is False and ev['net_optimization_benefit_proved'] is False and ev['outcome']=='unchanged' and ev['report_complete'] is True and ev['planned_workload_complete'] is True and ev['termination_confirmed'] is True)
        check(group+'/build_claim_limits',build['native_build']['claims']['backend_refinement_proved'] is False and build['native_build']['claims']['native_execution_qualified'] is False and build['native_build']['claims']['whole_language_soundness_proved'] is False and build['installation']==ev['installation'])
        for i,cmd in enumerate(build['native_build']['commands']):
            check(group+'/linker_command/'+str(i),cmd['returncode']==0 and cmd['status']=='completed' and all(cmd[s+'_complete'] is True and len(bytes.fromhex(cmd[s+'_hex']))==cmd[s+'_total_bytes'] for s in ['stdout','stderr']))
        returned=[];trapped=[]
        for i,(w,o) in enumerate(zip(work['cases'],m['observations'])):
            tag=group+'/case/'+str(i)
            check(tag+'/identity',o['index']==i and o['function']==w['function'] and o['arguments']==w['arguments'] and all(type(a) is int and 0<=a<2**64 for a in o['arguments']))
            status=w['expected']['status']; sides=['baseline_native','candidate_native','baseline_vm','candidate_vm']
            check(tag+'/all_four_status',all(o[s]['status']==status for s in sides))
            if status=='returned':
                returned.append(o)
                check(tag+'/all_saved_values',all(o[s]['values']==w['expected']['values'] for s in sides) and all(type(v) is int and 0<=v<2**64 for v in w['expected']['values']) and all(o[s]['mismatch'] is False and int(o[s]['elapsed_ns'])>=0 for s in ['baseline_native','candidate_native']))
            elif status=='trapped':
                trapped.append(o)
                check(tag+'/all_saved_traps',all(o[s]['returncode']==-6 for s in ['baseline_native','candidate_native']) and all(o[s]['trap_code']=='overflow' for s in ['baseline_vm','candidate_vm']))
            else: check(tag+'/recognized_status',False,status)
            for side in ['baseline_vm','candidate_vm']:
                l=o[side]['ledger']
                check(tag+'/'+side+'/ledger',l['word_bits']==64 and l['source_used'] is False and l['function']==o['function'] and l['input_sha256']==l['program_sha256']==core_sha and l['status']==status and type(l['steps']) is int and l['steps']>0 and all(type(v) is int and v==0 for v in l['resources'].values()) and l['claims']=={'backend_refinement_proved':False,'finite_core_execution':True,'whole_language_soundness_proved':False})
                if status=='returned':check(tag+'/'+side+'/ledger_return',l['values']==o[side]['values'] and l['result']==o[side]['values'][0])
                else:check(tag+'/'+side+'/ledger_error',l['error']['code']=='overflow')
        check(group+'/count_returns_traps',len(returned)==nreturn and len(trapped)==ntrap)
        native_totals={}
        for side,n in m['native_runs'].items():
            norm=n['normal'];rep=norm['report'];saved=[o[side+'_native'] for o in returned]
            check(group+'/'+side+'/normal_return',norm['returncode']==0 and norm['started'] is True and norm['termination_confirmed'] is True and norm['status']=='returned')
            check(group+'/'+side+'/normal_report',rep['artifact_sha256']==elfsha and rep['complete'] is True and rep['completed_cases']==rep['planned_cases']==rep['measured_calls']==nreturn and rep['observations']==saved and rep['repetitions']==1 and rep['warmup']==0)
            summed=sum(int(o['elapsed_ns']) for o in saved)
            check(group+'/'+side+'/time_sum',summed==int(rep['total_native_ns'])==int(n['total_native_ns']))
            check(group+'/'+side+'/trap_indices',[t['index'] for t in n['traps']]==[o['index'] for o in trapped])
            for t in n['traps']:
                check(group+'/'+side+'/trap_process/'+str(t['index']),t['report'] is None and t['returncode']==-6 and t['status']=='trapped' and t['started'] is True and t['termination_confirmed'] is True and int(t['wall_ns'])>=0)
            native_totals[side]=summed
        if group=='hia_renewal':
            check(group+'/measurement_original_identity',sha(raw(pfx+'NATIVE_MEASUREMENTS.json'))==ev['measurements']['sha256']==summary['measurement_sha256'] and len(raw(pfx+'NATIVE_MEASUREMENTS.json'))==summary['measurement_bytes'])
            for side,n in m['reference_runs'].items():
                rep=n['report']
                check(group+'/'+side+'/reference_process',n['returncode']==0 and n['started'] is True and n['termination_confirmed'] is True and n['status']=='returned')
                check(group+'/'+side+'/reference_full_original',rep['artifact_sha256']==core_sha and rep['complete'] is True and rep['completed_cases']==rep['planned_cases']==total and rep['native_code_executed'] is False and rep['observations']==[o[side+'_vm'] for o in m['observations']] and rep['warmup']==0 and rep['repetitions']==1)
            check(group+'/reference_wall_fields_positive',all(int(n['wall_ns'])>0 for n in m['reference_runs'].values()) and int(m['reference_wall_ns'])>0)
            DETAILS['reference_wall_scope']={'reported_total_ns':m['reference_wall_ns'],'sum_saved_subprocess_wall_ns':str(sum(int(n['wall_ns']) for n in m['reference_runs'].values())),'difference_ns':str(int(m['reference_wall_ns'])-sum(int(n['wall_ns']) for n in m['reference_runs'].values())),'interpretation':'Separate saved elapsed fields. This source subset does not declare they are the same stopwatch; no exact additivity or speedup claim.'}
        else:
            check(group+'/projection_not_full_measurement',full['source_artifact']['sha256']==ev['measurements']['sha256']==summary['measurements']['sha256'] and 'reference_runs' not in m and 'reference_runs' in full['selection'] and full['schema']=='hepta.hcsn.hia-native-measurement-projection.v1')
        evfile=raw(pfx+'EVALUATION_RECEIPT.json');buildfile=raw(pfx+'NATIVE_BUILD.json')
        be=obj(pfx+'BUILD_EVIDENCE.json')
        def result(k):
            z=be[k]; return z.get('response',z)['result']
        e=result('emit'); c=result('candidate')
        check(group+'/emission_same_bindings',e['adopted'] is False and e['native_artifact']==build['native_artifact'] and e['candidate']==build['candidate'] and e['build_receipt']==ev['build_receipt'] and c['core_admitted'] is True and c['behavior_equivalence_proved'] is False and c['adopted'] is False)
        build_variant=variant_identity(buildfile,e['build_receipt']['sha256'])
        check(group+'/build_receipt_serialization',build_variant is not None)
        ev_identity=summary['evaluation_receipt']['sha256'] if group=='hia' else result('evaluate')['evaluation_receipt']['sha256']
        ev_variant=variant_identity(evfile,ev_identity);check(group+'/evaluation_receipt_serialization',ev_variant is not None)
        for k,claim in [('verify_core','core_admission'),('verify_encoding','encoding_check')]:
            v=result(k);check(group+'/'+k+'/scope',v['adopted'] is False and v['candidate']==build['candidate'] and len(v['checks'])==1 and v['verification_receipt'] in ev['verification_receipts'])
            cc=v['checks'][0];check(group+'/'+k+'/retained_claim_limits',cc['claim']==claim and cc['status']=='proved' and cc['global_safety_proved'] is False and cc['execution_authority_granted'] is False and cc['subject']['candidate_core_sha256']==core_sha and cc['checker']['installation']==build['installation'] and 'core_to_machine_refinement' in [u['id'] for u in cc['unproved_obligations']])
        group_details[group]={'cases':total,'returned':nreturn,'trapped':ntrap,'native_executions_per_side':total,'native_timing_sums_ns':native_totals,'ELF_bytes':len(native),'ELF_sha256':elfsha,'raw_core_sha256':sha(raw(core_rel)),'canonical_core_sha256':core_sha,'build_raw_sha256':sha(buildfile),'issued_build_sha256':e['build_receipt']['sha256'],'build_serialization_match':build_variant,'evaluation_raw_sha256':sha(evfile),'issued_evaluation_sha256':ev_identity,'evaluation_serialization_match':ev_variant,'source_measurement_sha256':ev['measurements']['sha256'],'local_measurement_sha256':sha(raw(pfx+'NATIVE_MEASUREMENTS.json')),'full_reference_process_reports_retained_locally':group=='hia_renewal','adopted':False,'net_optimization_benefit_proved':False}
    DETAILS['saved_native_cases']=group_details
    qual=obj(RP+'hia_renewal/QUALIFICATION.json'); pre=obj(RP+'hia_renewal/PRE_EXPLICIT_GATES_QUALIFICATION.json')
    trace=obj(RP+'hia_renewal/TRAJECTORIES.json');Q=1<<24
    check('trace/12_groups',len(trace)==qual['complete_trajectories']==12)
    maxima=[Fraction(0),Fraction(0)];ode=Fraction(0);max_locs=[None,None];ode_loc=None;count=0
    for i,t in enumerate(trace):
        check('trace/group/'+str(i),len(t['steps'])==qual['steps_per_trajectory']==512 and len(t['initial'])==2 and all(0<=v<=1 for v in t['initial']))
        for j,row in enumerate(t['steps']):
            check('trace/row/'+str(i)+'/'+str(j),len(row)==8 and all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) for v in row) and all(type(v) is int and 0<=v<=Q for v in row[2:4]) and all(0<=v<=1 for v in row[4:8]))
            count+=1
            for k in range(2):
                d=abs(Fraction(row[2+k],Q)-frac(row[4+k]));od=abs(frac(row[4+k])-frac(row[6+k]))
                if d>maxima[k]:maxima[k]=d;max_locs[k]=[i,j]
                if od>ode:ode=od;ode_loc=[i,j,k]
    check('trace/6144_rows',count==qual['state_steps']==6144)
    check('trace/maxima_exact_saved_word_arithmetic',all(v==frac(s) for v,s in zip(maxima,qual['maximum_state_errors'])) and ode==frac(qual['independent_rk4_affine_max_error']))
    check('trace/original_byte_identity',sha(raw(RP+'hia_renewal/TRAJECTORIES.json'))==qual['trajectory_sha256']==pre['trajectory_sha256'] and len(raw(RP+'hia_renewal/TRAJECTORIES.json'))==qual['trajectory_bytes']==pre['trajectory_bytes'])
    check('trace/same_saved_numerical_summary',all(qual[k]==v for k,v in pre.items() if k!='schema'))
    check('trace/12852_declared_actual_calls',qual['native_calls']==2*count+2*qual['frozen_service_sequence_steps_replayed']+2*sum(v['points'] for v in qual['upstream_consumer_comparison']['results'].values()))
    check('trace/final_runtime_source',sha(raw(NP+'native_renewal.py'))==qual['runtime_source_sha256'] and qual['python_optimize']==0 and qual['runtime_slot_changed'] is False and qual['independent_native_refinement_proved'] is False)
    check('trace/pinned_upstream_model',sha(all_data['tools/hcsn/direct_stem_20261227/upstream/model.py'])==qual['upstream_consumer_comparison']['source_sha256'])
    DETAILS['saved_trace']={'rows':count,'groups':len(trace),'native_q24_vs_saved_float64_maxima':list(map(fj,maxima)),'maximum_locations':max_locs,'saved_float64_vs_saved_RK4_maximum':fj(ode),'maximum_RK4_location':ode_loc,'no_recurrence_or_RK4_recomputation':True,'integer_reference_full_6144_sequences_separately_retained':False,'upstream_77_per_dtype_only_aggregate_errors_retained':True}
    normals=[]
    for name,retfile in [('PROCESS_RECEIPT.json','QUALIFICATION.json'),('PRE_EXPLICIT_GATES_PROCESS_RECEIPT.json','PRE_EXPLICIT_GATES_QUALIFICATION.json'),('GATE_PROCESS_RECEIPT.json','GATE_REGRESSION.json')]:
        v=obj(RP+'hia_renewal/'+name);req=v['request'];job=v['launch']['job'];st=v['final_status'];logs=v['logs'];logcheck(name,logs)
        check(name+'/complete_success',st['state']=='succeeded' and st['exit_code']==0 and st['output_complete'] is True and st['output_durable'] is True and st['terminal_publication_confirmed'] is True and not st['timed_out'] and not st['cancelled'] and not st['automatic_retry'])
        check(name+'/request_start_status_logs',job['id']==st['job_id']==logs['job_id'] and all(req[k]==job[k] for k in ['host','executable','args','cwd','idempotency_key']) and v['launch']['reused'] is False and v['launch']['launch']['ok'] is True)
        check(name+'/stdout_exact_original',logs['stdout']['text'].encode()==raw(RP+'hia_renewal/'+retfile))
        check(name+'/stream_totals',all(st['log_bytes'][s]['seen']==st['log_bytes'][s]['stored']==logs[s]['size'] and st['log_errors'][s] is None and st['log_synced'][s] is True and st['log_truncated'][s] is False for s in ['stdout','stderr']))
        normals.append({'source':name,'job_id':job['id'],'idempotency_key':job['idempotency_key'],'stdout_bytes':logs['stdout']['size'],'stderr_bytes':logs['stderr']['size'],'stderr_text':logs['stderr']['text'],'normal_success':True})
    check('qualification/internal_logs_differ_from_outer_stderr',raw(RP+'hia_renewal/QUALIFICATION_STDERR.log')==raw(RP+'hia_renewal/QUALIFICATION_STDOUT.log')==b'' and normals[0]['stderr_bytes']==normals[1]['stderr_bytes']==110)
    gate=obj(RP+'hia_renewal/GATE_REGRESSION.json')
    check('gates/2_saved_fail_closed_cases',gate['passed'] is True and gate['tests_run']==2 and len(gate['cases'])==2 and all(c['returncode']==1 and c['stdout']=='' for c in gate['cases']))
    check('gates/no_output_before_O_rejection',gate['cases'][0]['name']=='reject_python_O' and gate['cases'][0]['output_absent'] is True and 'QualificationError: qualification requires Python optimization disabled' in gate['cases'][0]['stderr'])
    check('gates/existing_bytes_and_mtime_unchanged',gate['cases'][1]['name']=='reject_existing_output' and gate['cases'][1]['before']==gate['cases'][1]['after'] and 'FileExistsError' in gate['cases'][1]['stderr'])
    for n,h in gate['input_artifact_sha256'].items():check('gates/input_pin/'+n,sha(raw(NP+n))==h)
    initial=obj(RP+'hia_renewal/INITIAL_ATTEMPT.json');logcheck('INITIAL_ATTEMPT',initial['logs']);logcheck('INITIAL_DIAGNOSTIC',initial['diagnostic_logs'])
    check('initial/original_failed_source',initial['runtime_source_sha256']==sha(raw(RP+'hia_renewal/INITIAL_RUNTIME_SOURCE.py.txt')) and 'ValueError: coefficient invariance/contraction domain' in initial['logs']['stderr']['text'] and 'final_status' not in initial)
    dg=[json.loads(x) for x in initial['diagnostic_logs']['stdout']['text'].splitlines()]
    row=dg[1]['overbox_rows'][0];co=row['coeff'];overshoot=frac(co['da'])+frac(co['ra'])-1
    check('initial/float32_saved_overshoot',dg[0]['overbox_rows']==[] and len(dg[1]['overbox_rows'])==1 and row['pair']==[-10.0,3.0] and overshoot==frac(row['budget_overshoot'])==Fraction(1,1<<25) and overshoot<Fraction(1,1<<23) and row['q_a_sum']==Q)
    DETAILS['normal_history']=normals
    DETAILS['initial_failure']={'job_id':initial['launch']['job']['id'],'first_failure_scope':'Source comparison reached float32 coefficient-domain gate; complete terminal status is not contained in this INITIAL_ATTEMPT file. Do not invent it.','original_failure_stderr_bytes':initial['logs']['stderr']['size'],'diagnostic_job_id':initial['diagnostic_launch']['job']['id'],'overshoot':fj(overshoot),'later_explicit_float32_budget':fj(Fraction(1,1<<23))}
    inv2=obj(RP+'REPOSITORY_INVENTORY.json');paths=inv2['matching_paths_with_blob_identity'];heads=inv2['matching_remote_heads']
    check('inventory/2021_path_identifiers',len(paths)==inv2['matching_paths']==len({x['path'] for x in paths})==2021 and all(re.fullmatch('[0-9a-f]{40}',x['git_blob']) for x in paths))
    check('inventory/381_head_identifiers',len(heads)==inv2['matching_remote_branch_count']==len({x['ref'] for x in heads})==381 and all(re.fullmatch('[0-9a-f]{40}',x['sha']) for x in heads))
    cross=obj(RP+'CROSS_REPOSITORY_INVENTORY.json')
    check('inventory/cross_scope',len(cross['heads'])==8 and len(cross['queries'])==22 and len(cross['sources'])==20 and cross['new_experiments_in_this_cross_repository_audit']==0)
    for i,q in enumerate(cross['queries']):check('inventory/query/'+str(i),q['returned_count']==len(q['results']) and 'bounded' in q['scope'])
    DETAILS['inventory_scope']={'2021_path_metadata_records_read':True,'381_remote_ref_metadata_records_read':True,'8_cross_repository_head_records_read':True,'22_query_metadata_records_read':True,'20_source_reference_records_read':True,'not_independent_full_semantic_review_of_all_referenced_paths_or_repositories':True}
    a=obj(RP+'ADAPTER_QUALIFICATION.json');af=obj(RP+'ADAPTER_QUALIFICATION_FINAL.json')
    check('adapter/old_failure_retained',a['passed'] is False and a['tests_run']==6 and a['failures']==1 and af['passed'] is True and af['tests_run']==6 and af['failures']==0)
    changed=[p for p,h in a['source_sha256'].items() if af['source_sha256'][p]!=h]
    check('adapter/only_fixture_identity_changed',changed==[FP+'test_hcsn_adapter.py'] and af['source_sha256'][changed[0]]==sha(raw(changed[0])))
    protocol=obj(RP+'independent_benchmark_protocol.json')
    check('benchmark/case_accounting',sum(protocol['field_families'].values())==protocol['field_cases']==1694 and sum(protocol['trajectory_families'].values())==protocol['trajectory_cases']==56 and protocol['trajectory_steps']==56*48 and protocol['semantic_generalization_measured'] is False)
    local=obj(RP+'hia/LOCAL_QUALIFICATION.json');metric=local['metrics'];fp=metric['field_profile']
    check('lerp/local_saved_scope',local['passed'] is True and local['tests']==4 and local['failures']==local['errors']==0 and local['full_hcsn_native'] is False and local['runtime_slot_changed'] is False and fp['table_bytes']==fp['position_points']*fp['boundary_points']*2*4 and fp['native']['native_calls']==(metric['field_queries']+4)*6==6024)
    DETAILS['adapter_and_benchmark_scope']={'old_adapter_failure_preserved':True,'final_adapter_qualification':{'tests':6,'failures':0},'saved_lerp_field_queries':metric['field_queries'],'lerp_finite_field_errors':metric['field_max_absolute_error'],'independent_benchmark_protocol':protocol,'no_new_case_execution':True}

if __name__=='__main__':
    out=ROOT/'saved_review_actual_v4';out.mkdir(exist_ok=False)
    begun=time.monotonic(); failure=None
    try: main()
    except BaseException as exc:
        failure={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    passed=failure is None and all(x['passed'] for x in CHECKS)
    result={'schema':'repo-audit.main-0ee.saved-evidence-readonly.v1','passed':passed,'checks':len(CHECKS),'failed_checks':[x for x in CHECKS if not x['passed']],'failure':failure,'new_candidate_calls':0,'new_qualification_cases':0,'new_model_codec_target_native_calls':0,'actions':'Hash/parse/AST/saved-return equality and Fraction arithmetic only; immutable local Git blobs read with cat-file where a historical TSV names an older object.','elapsed_seconds':time.monotonic()-begun,'details':DETAILS}
    (out/'CHECKS.json').write_bytes(json.dumps(CHECKS,ensure_ascii=False,sort_keys=True,indent=2).encode()+b'\n')
    (out/'RESULT.json').write_bytes(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2).encode()+b'\n')
    print(json.dumps({'passed':passed,'checks':len(CHECKS),'failed_checks':result['failed_checks'],'failure':failure,'elapsed_seconds':result['elapsed_seconds']},ensure_ascii=False))
    raise SystemExit(0 if passed else 1)
