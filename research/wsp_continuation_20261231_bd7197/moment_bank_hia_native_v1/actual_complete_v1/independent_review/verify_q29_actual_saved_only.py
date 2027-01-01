"""Read saved Q29 outputs only. Never import target code, ctypes, or a solver."""
from pathlib import Path
import hashlib, json, struct
BASE=Path('/workspace/scratch/bd719729a748/recovery_2243')
ROOT=BASE/'moment_bank_hia_native_v1'
OUTER=BASE/'native_q29_local_execution_v2'
DEST=BASE/'q29_actual_independent_review_v1'
RUN='bd719729-moment-bank-q29-native-v1-once'
Q=1<<29
N=1446
bindings=[]
def need(x,m):
    if not x:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):
    need(p.is_file() and not p.is_symlink(),'Regular original file: '+str(p))
    b=p.read_bytes()
    bindings.append(dict(path=str(p),bytes=len(b),sha256=sha(b)))
    return b
def jread(p):return json.loads(read(p))
def exact(p,d):
    b=read(p);need(len(b)==d['bytes'] and sha(b)==d['sha256'],'Identity: '+str(p));return b
def ratio(word):
    sign=-1 if word>>63 else 1
    exponent=(word>>52)&2047
    fraction=word&((1<<52)-1)
    need(exponent<2047,'Finite saved IEEE754 word')
    n=sign*(fraction if exponent==0 else (1<<52)+fraction)
    power=-1074 if exponent==0 else exponent-1075
    return (n<<power,1) if power>=0 else (n,1<<(-power))
def jwrite(name,x):
    with (DEST/name).open('x',encoding='utf-8') as f:json.dump(x,f,indent=2,sort_keys=True);f.write('\n')
def main():
    DEST.mkdir(exist_ok=False)
    freeze_raw=read(ROOT/'SOURCE_FREEZE.json')
    need(sha(freeze_raw)=='fcf1907150e3b555ff4b1571fdf3b47d721cf917d5af8d645a3602fd952ccbab','Original source freeze')
    freeze=json.loads(freeze_raw);index={x['path']:x for x in freeze['files']}
    need(len(index)==len(freeze['files'])==68,'Original unique68')
    for path,d in index.items():exact(ROOT/path,d)
    actual=ROOT/'actual_once'
    expected={'ADMISSION_CONSUMED.json','INDEPENDENT_REVIEW_CONSUMED.json','FREEZE_CONSUMED.json','INTENT.json','RESULT.json'}
    for k in range(4):expected.update({f'CALL_{k}_INTENT.json',f'CALL_{k}_RETURN.json',f'LAW_{k}_NATIVE_OUTPUT.bin',f'LAW_{k}_QUALIFICATION.json'})
    need({p.name for p in actual.iterdir()}==expected,'Exact21 output member closure')
    admission_raw=read(OUTER/'EXECUTION_ADMISSION.json');admission=json.loads(admission_raw)
    need(admission['execution_id']==RUN and admission['admitted'] is True and admission['maximum_native_calls']==4,'Admitted four calls')
    need(admission['production_adoption_count']==0 and admission['external_wall_seconds']==35 and admission['external_kill_grace_seconds']==2,'Original limits')
    need(read(actual/'ADMISSION_CONSUMED.json')==admission_raw,'Worker consumed admission bytes')
    need(read(OUTER/'actual_once/ADMISSION_CONSUMED.json')==admission_raw,'Outer consumed admission bytes')
    need(read(actual/'FREEZE_CONSUMED.json')==freeze_raw,'Consumed freeze exact')
    review_raw=read(ROOT/'qualification_review/INDEPENDENT_SOURCE_REVIEW.json')
    need(sha(review_raw)=='02d9860a6ac933937c62218f5bb656992a43a274e4a89546ac5534d2a50f17ec','Independent source review exact')
    need(read(actual/'INDEPENDENT_REVIEW_CONSUMED.json')==review_raw and read(OUTER/'actual_once/REVIEW_CONSUMED.json')==review_raw,'Consumed review bytes')
    review=json.loads(review_raw);mdraw=read(OUTER/'LOCAL_METADATA.json');md=json.loads(mdraw)
    need(read(OUTER/'actual_once/LOCAL_METADATA_CONSUMED.json')==mdraw,'Consumed metadata')
    need(sha(mdraw)==review['local_metadata_sha256']==admission['local_metadata_sha256'],'Metadata binding')
    wrapper=read(OUTER/'run_local_bounded_once.py')
    need(sha(wrapper)==review['outer_wrapper_sha256']==md['outer_wrapper_sha256'],'Wrapper binding')
    owner=jread(OUTER/'ROOT_DISPATCH_INTENT.json')
    dispatch=jread(OUTER/'actual_once/DISPATCH_INTENT.json')
    entered=jread(OUTER/'actual_once/PROCESS_STARTED.json')
    intent=jread(actual/'INTENT.json')
    for x in (owner,dispatch,intent):need(x['execution_id']==RUN and x['admission_sha256']==sha(admission_raw),'Execution identity')
    need(owner['owner']=='/root' and owner['maximum_native_calls']==4 and owner['automatic_retry'] is False,'Root unique lease')
    need(intent['planned_native_calls']==4 and intent['native_heads']==5784,'Worker intent')
    tool=jread(OUTER/'ROOT_EXEC_TOOL_RETURN.json')
    external=jread(OUTER/'actual_once/EXTERNAL_TERMINAL.json')
    need(tool['chunk_id']=='9102db' and tool['exit_code']==0,'Real root tool zero')
    need(json.loads(tool['output'])==external,'Original external receipt agrees with tool stdout')
    need(external['scientific_pass'] is True and external['reaped'] is True and external['returncode']==0 and external['within_external_budget'] is True,'Outer success')
    need(not external['timed_out'] and not external['term_sent'] and not external['kill_sent'] and 'error_type' not in external,'No timeout/failure')
    need(0<=external['external_elapsed_seconds']<=35,'Final external elapsed')
    need(entered['pid']==external['pid']==entered['pgid']==external['pgid']==intent['pgid'],'Shared process group')
    need(entered['argv'][:5]==[md['timeout_executable'],'--signal=TERM','--kill-after=2s','35s',md['python_executable']],'Bound timeout and interpreter')
    need(read(OUTER/'actual_once/stderr.txt')==b'','Original stderr empty')
    stdout=json.loads(read(OUTER/'actual_once/stdout.txt'))
    need(stdout['status']=='completed' and stdout['native_call_returns']==4 and stdout['qualified_laws']==4 and stdout['production_adoption_count']==0,'Original worker stdout')
    raw_result=read(actual/'RESULT.json');result=json.loads(raw_result)
    need(len(raw_result)==external['result_bytes']==5832 and sha(raw_result)==external['result_sha256']=='04862e118695fb5e89aee907c17e94b6fa256aab825434c292789d76f3eb9045','Original result identity')
    need(result['status']=='completed' and result['scientific_qualification_pass'] is True and result['execution_id']==RUN,'Completed scientific result')
    need(result['native_call_attempts']==result['native_call_returns']==4,'Exactly4 actual native calls')
    need(result['saved_row_bit_comparisons']==11568 and result['integer_interval_certificates_checked']==5784,'Complete recorded checks')
    for k in ['production_adoption_count','new_environment_reference_calls','new_samples','training_steps','math_sqrt_reference_calls']:need(result[k]==0,'No extra '+k)
    old=jread(ROOT/'inputs/V8_RESULT.json')
    old_review=jread(ROOT/'inputs/V8_FULL_INDEPENDENT_REVIEW.json')
    need(old['completed'] is True and old['scientific_qualification_pass'] is True and old_review['review_pass'] is True,'Prior V8 true-law qualification')
    bank=read(ROOT/'inputs/MOMENT_HEADS_F32LE.bin')
    features=read(ROOT/'inputs/FEATURES_I64_DIV4.bin')
    need(sha(bank)==admission['bank_sha256']==intent['bank_sha256']=='c65a91c5422ce5a301a1168fba1c6d5b5468cbf874a24b5dbf59a884302c01b8','Raw bank identity')
    summaries=[];bit_checks=0;witness_checks=0;f_checks=0;bank_addresses=set()

    for li in range(4):
        rows=[]
        for chunk in range(3):
            rows.extend(json.loads(line) for line in read(ROOT/f'inputs/laws/LAW_{li}_CASES_{chunk}.jsonl').decode().splitlines())
        need(len(rows)==N,'Saved1446rows')
        entry=jread(actual/f'CALL_{li}_INTENT.json')
        returned=jread(actual/f'CALL_{li}_RETURN.json')
        raw=read(actual/f'LAW_{li}_NATIVE_OUTPUT.bin')
        need(entry['law']==li and entry['attempt']==li+1,'Sequential physical call intents')
        need(entry['bank_sha256']==sha(bank) and entry['feature_sha256']==sha(features[li*48:(li+1)*48]),'Actual pointer contents identity before native')
        bank_addresses.add(entry['bank_address'])
        need(entry['output_bytes']==len(raw)==64+N*48,'Complete raw output')
        need(returned['law']==li and returned['return_u64']=='0' and returned['abi_status']==returned['core_status']==0,'Native return statuses')
        need(returned['output_sha256']==sha(raw),'Saved native output digest')
        for k in ['weights_unchanged','features_unchanged','output_canaries_intact','bank_same_allocation']:need(returned[k] is True,'Retained runtime invariant '+k)
        magic,version,count,best,header_lo,header_hi,gap,status=struct.unpack_from('<8Q',raw)
        need(magic==0x314B4E41424D4D48 and version==1 and count==N and status==0 and best<N,'Native versioned header')
        lower=[];upper=[];max_width=0
        for ti,row in enumerate(rows):
            need(row['law_index']==li and row['tree_index']==ti,'Saved row address')
            mb,sb,loss_q,second_q,lo,hi=struct.unpack_from('<6Q',raw,64+ti*48)
            saved=row['actual_binary64_bits_hex']
            need(f'{mb:016x}'==saved[0] and f'{sb:016x}'==saved[1],'Exact saved two F64 words')
            bit_checks+=2
            mn,md=ratio(mb);sn,sd=ratio(sb)
            need(mn*Q==-loss_q*md and sn*Q==second_q*sd,'Independent Q29 moment to IEEE754 bit relation')
            need(loss_q<=33*(1<<26) and second_q<=17*Q,'Fixed moment domain')
            variance_numerator=second_q*Q-loss_q*loss_q
            need(variance_numerator>=0,'No variance clamp')
            radicand=Q*Q+variance_numerator
            root_floor=lo-10*loss_q
            need(Q*Q<=radicand<=18*Q*Q and radicand<(1<<63),'Radicand finite domain')
            need(root_floor>=0 and root_floor*root_floor<=radicand and (root_floor+1)*(root_floor+1)>radicand,'Stored floor-root witness')
            exact_square=root_floor*root_floor==radicand
            need(hi==lo+(0 if exact_square else 1),'Outward exact interval width')
            max_width=max(max_width,hi-lo)
            witness_checks+=1
            fn,fd=ratio(int(saved[3],16))
            low_n,hi_n,den=Q-hi,Q-lo,10*Q
            need((low_n*fd-fn*den)*10**12<=den*fd and (fn*den-hi_n*fd)*10**12<=den*fd,'Saved old objective within predeclared1e-12 expansion')
            f_checks+=1
            lower.append(lo);upper.append(hi)
        need(header_lo==lower[best] and header_hi==upper[best],'Best header points to actual row')
        alternatives=[lower[i]-upper[best] for i in range(N) if i!=best]
        need(len(alternatives)==1445 and min(alternatives)==gap and gap>0,'All1445 intervals strictly lose')
        prior=old['law_summaries'][li]
        need(best==prior['selected_actual_f32_tree_index'] and best in prior['exact_global_best_tree_indices'],'Native winner in previously certified true-law optimum')
        qual=jread(actual/f'LAW_{li}_QUALIFICATION.json')
        need(qual==result['qualified_laws'][li],'Per-law receipt and complete RESULT equality')
        need(qual['law_index']==li and qual['selected_tree']==best and qual['gap_cost_integer']==str(gap),'Per-law actual decision')
        need(qual['objective_gap_lower_numerator']==str(gap) and qual['objective_gap_denominator']==str(10*Q),'Gap scale')
        for k in ['all_original_mean_second_bits_match','strict_native_F_interval_winner','member_of_original_true_law_optimum']:need(qual[k] is True,k)
        summaries.append(dict(law_index=li,rows=N,native_selected_tree=best,exact_saved_optimum_indices=prior['exact_global_best_tree_indices'],gap_lower_numerator=str(gap),gap_denominator=str(10*Q),strict_alternative_intervals=1445,maximum_integer_interval_width=max_width,native_output_sha256=sha(raw)))
    need(len(bank_addresses)==1,'Same native weight-buffer address across all4')
    need((bit_checks,witness_checks,f_checks)==(11568,5784,5784),'Independent full coverage')
    derived=result['control_flow_derived_success_counts']
    expected_counts=dict(native_dual_output_heads=4*N,native_F32_word_decodes=4*N*12,native_F32_byte_loads=4*N*12*4,native_feature_byte_loads=4*N*12*8,i64_multiplications_for_dots=4*N*12,i64_additions_for_dots=4*N*12,native_integer_sqrt_calls=4*N,native_sqrt_bisection_iterations=4*N*32,native_output_bytes=4*(64+48*N),hardware_float_instructions_required=0,counts_are_hardware_instrumented=False)
    need(derived==expected_counts,'Derived successful-control-flow totals')
    for d in result['consumed_frozen_files']:need(d==index[d['path']],'Recorded consumer binding in originalfreeze')
    need(len(result['consumed_frozen_files'])==19,'Actual worker consumed19 listed files')
    seen={}
    for b in bindings:
        if b['path'] in seen:need(seen[b['path']]==b,'No read-time file drift')
        seen[b['path']]=b
    record=dict(schema='hepta.moment-bank-q29.actual-independent-review.v1',reviewer='/root/shadow_resume',review_pass=True,
        source_freeze_sha256=sha(freeze_raw),source_review_sha256=sha(review_raw),local_metadata_sha256=sha(mdraw),outer_wrapper_sha256=sha(wrapper),
        execution_id=RUN,actual_root_tool_exit_code=tool['exit_code'],actual_outer_exit_code=external['returncode'],
        actual_native_attempts=4,actual_native_returns=4,independent_mean_second_bit_comparisons=bit_checks,
        independent_integer_root_witness_checks=witness_checks,saved_F_expanded_interval_checks=f_checks,
        complete_law_outputs=4,same_weights_allocation_recorded=True,all_runtime_canary_and_unchanged_invariants_recorded=True,
        result_sha256=sha(raw_result),result_bytes=len(raw_result),selected_tree_indices=[x['native_selected_tree'] for x in summaries],
        law_summaries=summaries,control_flow_derived_success_counts=derived,
        timing=dict(root_tool_wall_time_seconds=tool['wall_time_seconds'],outer_seconds=external['external_elapsed_seconds'],worker_body_seconds=result['elapsed_seconds_from_body_entry']),
        resource_usage_original=result['resource_usage'],distinct_read_files=len(seen),
        qualification_scope='fixed4laws/1446finiteobservationfeedbacktrees; original F32bank and terminal globalF only',
        original_histories_preserved=['failed r1/r3/r4 source-only builds','unexecuted localwrapperv1','Colabstage0 source writer launch/retirementUNKNOWN','prior native shadow qualityrejection'],
        limitations=['No new general recursiveNDU qualification','No current real checkpoint gain, real financial CallPut or live production use',
            'Memory invariants are original runtime receipts; reviewer cannot retroactively observe freed buffers',
            'Integer interval checks certify saved native output; reviewer performs no isqrt/sqrt, native call, dot, DP or generator',
            'Previously independent V8 true-law full evidence supplies optimum membership; no new full-law enumeration',
            'Control-flow counts are derived, not hardware-instrumented','Not all backend/toolchain programs proved correct'],
        new_calls_by_review=dict(target_loads=0,native_calls=0,head_readouts=0,math_sqrt=0,integer_isqrt=0,DP=0,reference_solver=0,generator=0,compiler=0,model=0,training=0),
        production_adoption_count=0)
    jwrite('ACTUAL_Q29_INDEPENDENT_REVIEW.json',record)
    jwrite('READ_FILE_IDENTITIES.json',dict(schema='hepta.q29-actual-readonly-bindings.v1',files=[seen[k] for k in sorted(seen)]))
    print(json.dumps(record,sort_keys=True))
if __name__=='__main__':main()
