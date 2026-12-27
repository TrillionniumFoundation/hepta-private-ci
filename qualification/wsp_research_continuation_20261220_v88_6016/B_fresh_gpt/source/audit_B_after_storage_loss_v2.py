#!/usr/bin/env python3
"""Explicit after-only reconstruction of the lost local B audit; no model calls.
This is new audit source, not an asserted byte restoration of the lost v1 source.
"""
import argparse,base64,collections,csv,hashlib,io,json,math,os,re,struct,time,traceback,unicodedata,zipfile
from fractions import Fraction
from pathlib import Path
CHECKS=[]
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(x):return (json.dumps(x,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(',',':'))+'\n').encode()
def ck(ok,label):
    CHECKS.append({'name':label,'passed':bool(ok)})
    if not ok:raise ValueError(label)
def save(p,b):
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def norm(s,first):
    s=''.join(c for c in unicodedata.normalize('NFKD',s) if not unicodedata.combining(c)).strip().lower()
    if first:s=s.split('\n',1)[0].strip()
    return re.sub(r'[\.,;:!?"“”‘’]+$','',s).strip().strip("'\"")
def scores(s,aliases):
    a,b=norm(s,True),norm(s,False); aa=[norm(x,True) for x in aliases]
    return {'normalized':a,'full_normalized':b,'correct':bool(a) and any(a==x or a.startswith(x+' ') or a.startswith(x+',') for x in aa),'strict_firstline_exact':a in aa,'strict_fullgeneration_exact':b in [norm(x,False) for x in aliases]}
def frac(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
def main(args,out):
    root=Path(args.artifacts);manifest=json.loads(Path(args.manifest).read_bytes());config_raw=Path(args.config).read_bytes();cfg=json.loads(config_raw)
    ck(len(config_raw)==103061 and sha(config_raw)=='630db9db947045a2f857b06460d7db922f0854216ee0a0374b5643fc6c8bafb4','original_config_exact')
    artifacts={}
    for r in manifest['artifacts']:
        b=(root/r['name']).read_bytes();ck(len(b)==r['bytes'] and sha(b)==r['sha256'],'original_artifact:'+r['name']);artifacts[r['name']]=b
    ck(len(artifacts)==32 and set(artifacts)==set(cfg['artifacts']),'32_complete_originals')
    def j(n):return json.loads(artifacts[n])
    def jl(n):
        b=artifacts[n];ck(b.endswith(b'\n'),'jsonl_terminated:'+n);return [json.loads(x) for x in b.splitlines()]
    protocol=j('PROTOCOL.json');result=j('RESULT.json');costs=j('COSTS.json');runtime=j('RUNTIME.json')
    ck(cfg['protocol']==protocol and protocol['primary_and_secondary']['rules_fixed_before_A_or_editor'],'frozen_scoring_and_protocol')
    inputs={}
    for n,r in cfg['inputs'].items():
        b=base64.b64decode(r['base64'],validate=True);ck(len(b)==r['bytes'] and sha(b)==r['sha256'],'embedded:'+n);inputs[n]=b
    with zipfile.ZipFile(io.BytesIO(artifacts['SOURCE_EVIDENCE.zip'])) as z:
        ck(z.testzip() is None,'source_zip_crc')
        ck(set(z.namelist())=={'dataset/README.md','model/LICENSE','PROTOCOL_FROZEN.json'}|{'input/'+n for n in inputs}|{'source/'+n for n in cfg['worker_sources']},'source_exact_members')
        for n,b in inputs.items():ck(z.read('input/'+n)==b,'source_input:'+n)
        for n,r in cfg['worker_sources'].items():
            b=z.read('source/'+n);ck(len(b)==r['bytes'] and sha(b)==r['sha256'],'source_code:'+n)
        ck(z.read('PROTOCOL_FROZEN.json')==artifacts['PROTOCOL.json'],'source_protocol')
    data=json.loads(inputs['CAPITAL_B.json']);ck(len(data['train'])==16 and len(data['test'])==114 and 'dev' not in data,'fixed_train16_exposed114')
    ck(data['source_split_sha256']==protocol['data']['original_split_sha256'] and protocol['data']['test114_already_exposed'] and not protocol['data']['blind_holdout_claim'],'data_provenance')
    ck(artifacts['CANDIDATE_PROVENANCE.json']==inputs['CANDIDATE_BINDING.json'],'candidate_provenance_exact')
    formats=('train','qa','arrow','word_answer');prompts={'train':'Input: {x}\nOutput:','qa':'Q: {x}\nA:','arrow':'{x} ->','word_answer':'word: {x}\nanswer:'}
    groups=collections.defaultdict(list);audited=[];allrows=[]
    for shard in range(3):
        rows=jl(f'GENERATIONS_{shard}.jsonl');ck(len(rows)==342,'342_rows_per_shard')
        for k,r in enumerate(rows):
            i=r['row'];tag=r['condition']+'/'+r['template'];country,aliases=data['test'][i];s=scores(r['decoded_raw'],aliases)
            ck(r['input']==country and r['answers']==aliases and r['prompt']==prompts[r['template']].format(x=country) and r['split']=='test','prompt_and_row:'+tag+'/'+str(i))
            ck(all(r[key]==v for key,v in s.items()),'independent_labels:'+tag+'/'+str(i))
            mask=r['attention_mask'];ck(len(mask)==len(r['input_ids']) and 1<=len(mask)<=32 and mask==sorted(mask) and set(mask)<={0,1} and mask[-1]==1,'saved_input_mask')
            ck(r['max_new_tokens']==8 and len(r['generated_suffix_ids'])<=8 and r['batch_start']==32*(i//32),'generation_limits')
            groups[tag].append(r);allrows.append(r);audited.append({'tag':tag,'row':i,'source':f'GENERATIONS_{shard}.jsonl','line':k+1,**s})
    tags=[c+'/'+f for c in ('baseline','candidate') for f in formats]+['restored/train'];ck(set(groups)==set(tags) and len(allrows)==1026,'1026_complete_rows')
    primary={};secondary={};diagnostic={}
    for tag in tags:
        rs=groups[tag];ck([r['row'] for r in rs]==list(range(114)),'ordered114:'+tag);correct=sum(r['correct'] for r in rs)
        primary[tag]={'rows':114,'correct':correct,'accuracy':correct/114};secondary[tag]={'rows':114,**{key:sum(r[key] for r in rs) for key in ('strict_firstline_exact','strict_fullgeneration_exact')}}
        diagnostic[tag]={'primary_not_firstline':[r['row'] for r in rs if r['correct'] and not r['strict_firstline_exact']],'firstline_not_full':[r['row'] for r in rs if r['strict_firstline_exact'] and not r['strict_fullgeneration_exact']],
            'correct_with_nonempty_following_line':sum(r['correct'] and '\n' in r['decoded_raw'].strip() and bool(r['decoded_raw'].strip().split('\n',1)[1].strip()) for r in rs)}
    ck(primary==result['primary_scores'],'primary_aggregates');ck(secondary==result['strict_secondary_scores']==j('SECONDARY_SCORES.json')['scores'],'strict_aggregates')
    pair=[];paired={};input_fields=('row','input','answers','prompt','input_ids','attention_mask')
    for fmt in formats:
        cnt=dict.fromkeys(('both_correct','baseline_only_correct','candidate_only_correct','both_wrong'),0)
        for a,b in zip(groups['baseline/'+fmt],groups['candidate/'+fmt]):
            ck(all(a[k]==b[k] for k in input_fields),'identical_paired_inputs')
            cat={(True,True):'both_correct',(True,False):'baseline_only_correct',(False,True):'candidate_only_correct',(False,False):'both_wrong'}[(a['correct'],b['correct'])];cnt[cat]+=1
            pair.append({'format':fmt,'row':a['row'],'input':a['input'],'category':cat,'baseline_correct':a['correct'],'candidate_correct':b['correct'],'baseline_firstline':a['strict_firstline_exact'],'candidate_firstline':b['strict_firstline_exact'],'baseline_full':a['strict_fullgeneration_exact'],'candidate_full':b['strict_fullgeneration_exact'],'baseline_raw':a['decoded_raw'],'candidate_raw':b['decoded_raw']})
        paired[fmt]=cnt
    ck(paired==result['candidate_quality_gate']['paired_primary'],'paired_counts')
    restore_fields=input_fields+('generated_suffix_ids','decoded_raw','normalized','full_normalized','correct','strict_firstline_exact','strict_fullgeneration_exact')
    ck(all(all(a[k]==b[k] for k in restore_fields) for a,b in zip(groups['baseline/train'],groups['restored/train'])),'114_restored_tokens_strings_equal')
    edits=jl('EDIT.jsonl');raw=artifacts['EDIT_SLICES.bin'];ck(len(raw)==32256,'three_support_snapshots');original,candidate,restored=raw[:10752],raw[10752:21504],raw[21504:]
    ck(original==restored==inputs['ORIGINAL_2688.f32le'] and candidate==inputs['CANDIDATE_2688.f32le'],'raw_supports_exact')
    for i,stage in enumerate(('before','candidate','restored')):
        record=next(r for r in edits if r.get('stage')==stage);ck(record['offset']==i*10752 and record['bytes']==10752 and record['sha256']==sha(raw[i*10752:(i+1)*10752]),'support_snapshot_offsets')
    deltas=[];parts=[];scale=1<<149
    for section,label in enumerate(('gate','up','down')):
        wc=nc=ss=0
        for i in range(section*896,(section+1)*896):
            a,b=original[4*i:4*i+4],candidate[4*i:4*i+4];x=struct.unpack('<f',a)[0];y=struct.unpack('<f',b)[0];ck(math.isfinite(x) and math.isfinite(y),'finite_F32_support')
            d=Fraction(y)-Fraction(x);u=d*scale;ck(u.denominator==1,'exact_F32_units');deltas.append(d);ss+=u.numerator**2;wc+=(a!=b);nc+=(x!=y)
        parts.append({'label':label,'word_changes':wc,'numerical_changes':nc,'sum_squared_units':str(ss)})
    squared=sum((d*d for d in deltas),Fraction(0));maximum=max(map(abs,deltas));b=result['candidate_budget']
    ck(frac(squared)==b['l2_squared_exact'] and frac(maximum)==b['max_abs_delta_exact'] and parts==b['per_slice'],'exact_rational_budget')
    ck(maximum<=Fraction(1,4) and squared<=4 and sum(p['word_changes'] for p in parts)==b['word_changes']==2688 and sum(p['numerical_changes'] for p in parts)==b['numerical_changes']==2688 and not b['projection_or_repair'],'fixed_budget_no_projection')
    models={n:j('MODEL_'+n+'.json') for n in ('BEFORE','CANDIDATE','RESTORED','FINAL')}
    for n,m in models.items():
        ps=m['parameters'];ck(len({p['name'] for p in ps})==len(ps) and sum(p['numel'] for p in ps)==m['unique_numel']==494032768 and sum(p['bytes'] for p in ps)==m['unique_raw_bytes']==1976131072,'whole_manifest_sizes')
        ck(all(p['numel']==math.prod(p['shape']) and p['bytes']==4*p['numel'] and p['dtype']=='torch.float32' for p in ps) and sha(enc(ps))==m['canonical_parameter_manifest_sha256'],'whole_manifest_encoding')
    ck(artifacts['MODEL_BEFORE.json']==artifacts['MODEL_RESTORED.json']==artifacts['MODEL_FINAL.json'],'restored_manifest_bytes_equal')
    before,after=models['BEFORE'],models['CANDIDATE'];ck(before['canonical_parameter_manifest_sha256']==protocol['model']['full_original_manifest_sha256'] and before['aliases']==after['aliases'] and before['buffers']==after['buffers'],'parent_alias_buffer_identity')
    orig={p['name']:p for p in before['parameters']};edited={p['name']:p for p in after['parameters']};ck(set(orig)==set(edited),'same_parameter_names');names=['model.layers.14.mlp.'+n+'_proj.weight' for n in ('gate','up','down')]
    for name,a in orig.items():
        b=edited[name]
        if name in names:ck(b['non_edit_bytes_sha256']==a['sha256'] and b['sha256']!=a['sha256'] and {k:v for k,v in b.items() if k not in ('sha256','non_edit_bytes_sha256')}=={k:v for k,v in a.items() if k!='sha256'},'saved_offsupport_whole_hash')
        else:ck(a==b,'other_parameter_hash_exact')
    events=jl('FORWARDS.jsonl');starts={};ends={};ck(len(events)==676,'676_forward_events')
    for i in range(0,len(events),2):
        a,b=events[i:i+2];o=i//2+1
        ck(a['event']=='BEGIN' and b['event']=='RETURN' and a['ordinal']==b['ordinal']==o and a['phase']==b['phase'] and not a['grad_enabled'] and not b['gpu_synchronized_timing'],'forward_pairs_no_grad')
        ck(a['input_token_slots']==math.prod(a['input_shape']) and b['host_wall_seconds']>=0 and b['host_own_cpu_seconds']>=0,'forward_shapes_timing');starts[o]=a;ends[o]=b
    generation_ordinals=set()
    for tag,rs in groups.items():
        for batch_start in (0,32,64,96):
            batch=rs[batch_start:batch_start+32];first=batch[0]['forward_first_ordinal'];last=batch[0]['forward_last_ordinal'];width=len(batch[0]['input_ids'])
            ck(1<=last-first+1<=8 and all(r['forward_first_ordinal']==first and r['forward_last_ordinal']==last and len(r['input_ids'])==width for r in batch),'generation_batch_ranges')
            for o in range(first,last+1):
                e=starts[o];step=o-first;ck(e['phase']=='generate/'+tag+'/batch'+str(batch_start//32) and e['input_shape']==[len(batch),width if step==0 else 1] and e['attention_mask_slots']==len(batch)*(width+step),'generation_forward_binding');generation_ordinals.add(o)
    wiki=jl('WIKITEXT.jsonl');w=[r for r in wiki if r['event']=='FROZEN_WINDOWS'];ck(len(w)==1,'one_frozen_PPL_table');w=w[0]
    ck(len(w['tokens'])==12288 and sha(struct.pack('<'+'q'*12288,*w['tokens']))==w['token_i64le_sha256'] and w['windows']==24 and w['tokens_per_window']==512 and w['causal_scored_tokens_per_window']==511 and not w['attention_mask_passed'],'PPL_frozen_tokens_geometry')
    pp={};ppl_ordinals=[]
    for condition in ('baseline','candidate'):
        losses=[r for r in wiki if r['event']=='LOSS' and r['condition']==condition];summaries=[r for r in wiki if r['event']=='PPL' and r['condition']==condition]
        ck(len(losses)==24 and [r['window'] for r in losses]==list(range(24)) and len(summaries)==1,'24_PPL_losses')
        for r in losses:
            o=r['forward_ordinal'];ppl_ordinals.append(o)
            ck(struct.unpack('<f',bytes.fromhex(r['loss_original_bytes_hex']))[0]==r['loss']==float.fromhex(r['loss_float64_hex']) and math.isfinite(r['loss']),'PPL_loss_bytes')
            ck(starts[o]['phase']=='ppl/'+condition+'/'+str(r['window']) and starts[o]['input_shape']==[1,512] and starts[o]['attention_mask_slots']==0,'PPL_forward_binding')
        summary={k:v for k,v in summaries[0].items() if k not in ('event','condition')};values=[r['loss'] for r in losses];total=sum(values);mean=struct.pack('<f',total/24);retained=bytes.fromhex(summary['ppl_tensor_f32_hex']);independent=struct.pack('<f',math.exp(struct.unpack('<f',mean)[0]))
        ck(summary==result['WikiText_PPL'][condition] and values==summary['losses'] and total==summary['sum_loss'] and mean.hex()==summary['mean_tensor_f32_hex'] and struct.unpack('<f',retained)[0]==summary['perplexity'],'PPL_saved_aggregation')
        pp[condition]={'perplexity':summary['perplexity'],'sum_loss':total,'mean_f32_hex':mean.hex(),'retained_ppl_f32_hex':retained.hex(),'stdlib_exp_f32_hex':independent.hex(),'stdlib_exp_ulp_difference':abs(struct.unpack('<I',retained)[0]-struct.unpack('<I',independent)[0]),'scope':'saved loss aggregation; no logits recomputed or general cross-library exp claim'}
    ts=jl('TEACHER.jsonl');frozen=[r for r in ts if r['event']=='FROZEN_TEACHER_BATCH'];ck(len(frozen)==1,'one_teacher_batch');t=frozen[0];width=t['shape'][1];targets=0
    ck(t['shape'][0]==16 and width<=64 and t['padding_side']=='right' and t['prompt_and_pad_label']==-100 and not t['EOS_or_newline_target_added'] and not t['used_for_candidate_selection'],'teacher_contract')
    for i,r in enumerate(t['rows']):
        country,answers=data['train'][i];token_ids=r['input_ids_unpadded'];n=len(token_ids);np=r['prompt_tokens'];labels=[-100]*np+token_ids[np:]
        ck(r['row']==i and r['input']==country and r['canonical_answer']==answers[0] and r['completion']==' '+answers[0] and r['accepted_aliases_not_used_as_extra_targets']==answers and r['prompt']==prompts['train'].format(x=country),'teacher_targets')
        ck(0<np<n<=width and r['labels_unpadded']==labels and r['supervised_tokens']==n-np and t['padded_input_ids'][i]==token_ids+[runtime['pad_token_id']]*(width-n) and t['attention_masks'][i]==[1]*n+[0]*(width-n) and t['padded_labels'][i]==labels+[-100]*(width-n),'teacher_prompt_pad_masks');targets+=n-np
    ck(len(t['rows'])==16 and targets==t['supervised_tokens']==41,'41_target_tokens')
    teachers={};teacher_ordinals=[]
    for r in ts:
        if r['event']!='TEACHER_LOSS':continue
        c=r['condition'];o=r['forward_ordinal'];teacher_ordinals.append(o)
        ck(c not in teachers and c in ('baseline','candidate') and struct.unpack('<f',bytes.fromhex(r['loss_f32_hex']))[0]==r['loss'] and not r['gradients'] and not r['candidate_selection_uses_loss'] and r['supervised_tokens']==41 and starts[o]['phase']=='teacher/'+c and starts[o]['input_shape']==[16,width] and starts[o]['attention_mask_slots']==16*width,'teacher_forward_loss_binding');teachers[c]={k:v for k,v in r.items() if k!='event'}
    ck(teachers==result['teacher_losses'] and len(teachers)==2,'teacher_loss_result')
    ck(len(generation_ordinals)==288 and len(ppl_ordinals)==48 and len(teacher_ordinals)==2 and generation_ordinals.isdisjoint(ppl_ordinals) and generation_ordinals.isdisjoint(teacher_ordinals) and set(ppl_ordinals).isdisjoint(teacher_ordinals) and generation_ordinals|set(ppl_ordinals)|set(teacher_ordinals)==set(starts),'all338_forwards_accounted')
    modules=[j('MODULES_BEFORE.json'),j('MODULES_AFTER.json')];maps=[{r['path']:r for r in m['files']} for m in modules]
    ck(all(len(mm)==len(m['files']) and sum(r['bytes'] for r in m['files'])==m['hashed_bytes'] and m['hashed_bytes']<=8589934592 for mm,m in zip(maps,modules)),'runtime_manifest_sizes')
    ck(all(maps[1].get(k)==v for k,v in maps[0].items()),'old_runtime_records_unchanged')
    ops=costs['operations'];derived={'model_forward_started':len(starts),'model_forward_returned':len(ends),'root_pre_hook_entries':len(starts),'root_sequence_rows':sum(r['input_shape'][0] for r in starts.values()),'input_token_slots':sum(r['input_token_slots'] for r in starts.values()),'attention_mask_slots':sum(r['attention_mask_slots'] for r in starts.values()),'generate_calls_started':36,'generate_calls_returned':36,'generated_sequence_rows':len(allrows),'ppl_windows_returned':48,'teacher_calls_started':2,'teacher_calls_returned':2,'full_hash_started':4,'full_hash_returned':4,'parameter_raw_bytes_hashed':sum(m['unique_raw_bytes'] for m in models.values()),'buffer_raw_bytes_hashed':sum(sum(r['bytes'] for r in m['buffers']) for m in models.values()),'non_support_restored_copy_bytes_hashed':sum(orig[n]['bytes'] for n in names),'runtime_manifest_started':2,'runtime_manifest_returned':2,'runtime_completed_manifest_hashed_bytes':sum(m['hashed_bytes'] for m in modules)}
    ck(ops==result['operations'] and all(ops[k]==v for k,v in derived.items()),'derived_cost_counts')
    ck(all(ops[k]==0 for k in ('backwards','optimizer_steps','candidate_program_executions_by_worker','new_editor_calls_by_worker','model_or_batch_retries','model_forward_no_output','pre_hook_entries_rejected_before_compute')) and ops['pending'] is None,'no_extra_model_editor_gradient_calls')
    ck(ops['tokenizer_call_sites']==69 and ops['batch_decode_calls']==36 and ops['model_load_started']==ops['model_load_returned']==ops['tokenizer_load_started']==ops['tokenizer_load_returned']==1,'retained_load_tokenizer_counts')
    bounds=protocol['target_bounds'];ck(derived['model_forward_started']<=bounds['forwards'] and derived['root_sequence_rows']<=bounds['rows'] and derived['input_token_slots']<=bounds['input_slots'] and derived['attention_mask_slots']<=bounds['mask_slots'],'forward_bounds')
    downloads=jl('DOWNLOADS.jsonl');ck(len(downloads)==20,'10_download_pairs');downloaded=0
    for i in range(0,20,2):
        a,b=downloads[i:i+2];ck(a['event']=='BEGIN' and b['event']=='RETURN' and a['ordinal']==b['ordinal']==i//2+1 and a['expected']==b['expected'] and a['local']==b['local'] and b['bytes']==b['expected']['bytes'] and a['attempts']==b['attempts']==1 and a['automatic_retries']==b['automatic_retries']==0,'download_pair');downloaded+=b['bytes']
    ck(costs['downloads']=={'attempts':10,'completed':10,'completed_bytes':downloaded} and downloaded==1000340605,'download_totals')
    ck(all(r['wall_seconds']>=0 and r['own_cpu_seconds']>=0 for r in costs['phases']) and sum(r['wall_seconds'] for r in costs['phases'])<=costs['worker_wall_seconds']+1e-9 and sum(r['own_cpu_seconds'] for r in costs['phases'])<=costs['worker_own_cpu_seconds']+1e-9,'phase_costs')
    restoration=j('RESTORATION.json');ck(restoration==result['restoration'] and restoration['completed'] and restoration['assignment_errors']==[] and restoration['support_bytes_equal_original'] and restoration['whole_identity_objects_equal'] and restoration['final_whole_identity_objects_equal'],'recorded_restoration_evidence')
    ratio=pp['candidate']['perplexity']/pp['baseline']['perplexity'];gate={'main_gain_at_least_16':primary['candidate/train']['correct']-primary['baseline/train']['correct']>=16,'qa_not_below_fresh_baseline':primary['candidate/qa']['correct']>=primary['baseline/qa']['correct'],'arrow_not_below_fresh_baseline':primary['candidate/arrow']['correct']>=primary['baseline/arrow']['correct'],'word_answer_not_below_fresh_baseline':primary['candidate/word_answer']['correct']>=primary['baseline/word_answer']['correct'],'PPL_ratio_at_most_1_02':ratio<=1.02,'full_support_and_restoration_passed':True}
    ck(gate==result['candidate_quality_gate']['checks'] and ratio==result['candidate_quality_gate']['candidate_PPL_over_baseline'] and all(gate.values())==result['candidate_passed_pragmatic_gate']==result['candidate_quality_gate']['passed'],'frozen_quality_gate')
    cloud=j('CLOUD_PROCESS.json');ck(cloud['attempts']==cloud['new_worker_process_intents']==cloud['new_worker_processes_started']==1 and cloud['automatic_retries']==0 and cloud['returncode']==0 and not cloud['timeout'] and not cloud['unknown_launch_outcome'] and cloud['overall_passed'] and cloud['not_produced_artifacts']==[] and cloud['candidate_passed_pragmatic_gate']==all(gate.values()),'single_child_completed_negative')
    ck(result['completed'] and result['failure'] is None and j('FAILURE.json') is None and not result['production_model_published'] and not result['candidate_applied_to_live_service'],'no_publication_or_hidden_failure')
    idx=j('OUTPUT_INDEX.json');ck(idx['count_excluding_index']==31 and len(idx['artifacts'])==31 and {r['name'] for r in idx['artifacts']}==set(artifacts)-{'OUTPUT_INDEX.json'},'output_index_names')
    ck(all(not r['not_produced'] and r['bytes']==len(artifacts[r['name']]) and r['sha256']==sha(artifacts[r['name']]) for r in idx['artifacts']),'output_index_bytes')
    save(out/'ROW_AUDIT.jsonl',b''.join(enc(r) for r in audited));s=io.StringIO(newline='');writer=csv.DictWriter(s,fieldnames=list(pair[0]));writer.writeheader();writer.writerows(pair);save(out/'PAIRED_SAVED_GENERATIONS.csv',s.getvalue().encode());save(out/'SCORING_DIAGNOSTICS.json',enc(diagnostic))
    summary={'schema':'wsp-B-after-storage-loss-independent-audit-v2','audit_passed':True,'candidate_quality_passed':all(gate.values()),'after_only_reconstruction':True,'previous_v1_original_files_lost':True,
        'previous_v1_observed_source_sha256':'74cad1a867f51d4bbab48a475ddd594f96dc417da48cfabad69725ec74742875','previous_v1_observed_result_sha256':'09050e3027a0965d21b325678f154217c91977280b420ea1298eddf71515c5cd','previous_v1_observed_checks':22139,
        'new_target_editor_DAG_calls':0,'new_stdlib_audit_source_not_claimed_same_as_v1':True,'checks_count':len(CHECKS),'primary_scores':primary,'strict_secondary_scores':secondary,'paired_primary':paired,'quality_checks':gate,
        'candidate_budget':result['candidate_budget'],'saved_loss_aggregation':pp,'teacher_saved_loss_and_mask_audit':{'supervised_tokens':targets,'shape':t['shape'],'losses':teachers},'PPL_ratio':ratio,
        'restoration':restoration,'complete_manifest_files_identical':True,'retained_manifest_file_sha256':sha(artifacts['MODEL_BEFORE.json']),
        'independent_cost_counts':derived,'costs_retained':costs,'limits':['No new logits/tokenizer/target/DAG/editor calls','Complete tensor and runtime hashes are original-run manifest evidence; full tensors are not locally present','Teacher prompt boundary is original source assertion; saved token masks verified, not retokenized','Host hook times are unsynchronized; no editor-total-cost claim','Previously exposed114 and known layer14/unit4234','No kill/device-loss/concurrent-serving atomic restoration claim']}
    save(out/'AUDIT_RESULT.json',enc(summary))
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:z.writestr('CHECKS.json',enc(CHECKS))
    save(out/'CHECKS.zip',buf.getvalue());return {'audit_passed':True,'quality_passed':all(gate.values()),'checks':len(CHECKS),'result_sha256':sha(enc(summary)),'new_model_calls':0}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--artifacts',required=True);p.add_argument('--manifest',required=True);p.add_argument('--config',required=True);p.add_argument('--output',required=True);args=p.parse_args();out=Path(args.output);out.mkdir(exist_ok=False);wall,cpu=time.monotonic(),time.process_time()
    try:r=main(args,out);code=0
    except Exception as e:r={'audit_passed':False,'error':str(e),'traceback':traceback.format_exc(),'checks_completed':len(CHECKS),'new_model_calls':0};save(out/'FAILURE.json',enc(r));code=2
    r.update({'wall_seconds':time.monotonic()-wall,'own_cpu_seconds':time.process_time()-cpu});save(out/'EXECUTION_SUMMARY.json',enc(r));print(json.dumps(r,ensure_ascii=False,sort_keys=True));raise SystemExit(code)
