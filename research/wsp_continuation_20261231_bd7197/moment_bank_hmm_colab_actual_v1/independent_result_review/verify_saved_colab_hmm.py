#!/usr/bin/env python3
"""Independent read-only certificate review. Never imports/executes scientific sources."""
import hashlib, json, math, struct, zipfile
from fractions import Fraction as Q
from pathlib import Path, PurePosixPath
BASE=Path('/workspace/scratch/bd719729a748/recovery_2243/colab_hmm_actual_review_v1')
E=BASE/'evidence'; M=E/'moment_bank_hmm_v1'; A=M/'actual_once'
OUT=BASE/'independent_review'; OUT.mkdir(exist_ok=True)
def need(c,m):
    if not c: raise AssertionError(m)
def sha(b): return hashlib.sha256(b).hexdigest()
def J(p): return json.loads(p.read_text())
def rat(x):
    need(set(x)=={'numerator','denominator'},'rational fields')
    n,d=int(x['numerator']),int(x['denominator'])
    need(d>0 and str(n)==x['numerator'] and str(d)==x['denominator'],'rational canonical digits')
    q=Q(n,d)
    need(q.numerator==n and q.denominator==d,'rational reduced')
    return q
def qr(x): return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
def desc(p,root):
    b=p.read_bytes();return {'path':str(p.relative_to(root)),'bytes':len(b),'sha256':sha(b)}
def check_desc(d,root):
    need(set(d)>={'path','bytes','sha256'},'descriptor keys')
    path=PurePosixPath(d['path'])
    need(not path.is_absolute() and '..' not in path.parts,'relative descriptor')
    b=(root/path).read_bytes()
    need(len(b)==d['bytes'] and sha(b)==d['sha256'],'descriptor mismatch '+str(path))
    return b
def write(name,x):
    (OUT/name).write_text(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
zip_path=BASE/'HMM_SCIENCE_EVIDENCE.original.zip'
rawzip=zip_path.read_bytes()
need(len(rawzip)==9464545 and sha(rawzip)=='c87dbe865d7f37450961d311034fa1f5d4b505eb2ff5036bf1b61b7af412c3da','original ZIP identity')
inventory=[]
with zipfile.ZipFile(zip_path) as z:
    names=z.namelist()
    need(len(names)==213 and len(set(names))==213,'archive membership')
    need(z.testzip() is None,'CRC')
    for name in names:
        pp=PurePosixPath(name)
        need(not pp.is_absolute() and '..' not in pp.parts and not name.endswith('/'),'safe member')
        b=z.read(name)
        need((E/name).read_bytes()==b,'local byte equality '+name)
        inventory.append({'path':name,'bytes':len(b),'sha256':sha(b)})
need(set(x['path'] for x in inventory)==set(str(p.relative_to(E)) for p in E.rglob('*') if p.is_file()),'no missing/extra extracted files')
freeze=J(M/'SOURCE_FREEZE.json');review=J(M/'INDEPENDENT_SOURCE_REVIEW.json')
need(sha((M/'SOURCE_FREEZE.json').read_bytes())=='d1da5c749713020545e88320798ae13e1380da452b01b6ff759c53bb6daf1917','freeze')
need(sha((M/'INDEPENDENT_SOURCE_REVIEW.json').read_bytes())=='0664403cd78d1b2892374325d5fdb1d19ec9e466ceccc5210e039d7c50eeb7a0','source review')
need(review['review_pass'] and review['scientific_execution_admitted'],'source admission')
need(review['source_freeze_sha256']==sha((M/'SOURCE_FREEZE.json').read_bytes()),'review freeze')
need(len(freeze['source_files'])==5,'five sources')
for d in freeze['source_files']: check_desc(d,M)
cfg=J(M/'source/CONFIG.json')
need(cfg==freeze['configuration'],'configuration identity')
need(cfg['horizon']==3 and cfg['tree_counts_by_horizon']==[2,6,38,1446],'domain')
need(cfg['information_structure']['realized_initial_hidden_state_observed'] is False and cfg['information_structure']['realized_initial_accumulated_reward_observed'] is False,'information structure')
R=J(A/'RESULT.json');T=J(A/'WORKER_TERMINAL.json');I=J(A/'EXECUTION_INTENT.json')
X=J(E/'HMM_SCIENCE_EXTERNAL_TERMINAL.json');D=J(E/'HMM_SCIENCE_DISPATCH_INTENT.json');O=J(E/'HMM_SCIENCE_RESULT.json')
need(len((E/'HMM_SCIENCE_RESULT.json').read_bytes())==2112 and sha((E/'HMM_SCIENCE_RESULT.json').read_bytes())=='bc5cba1113921bf52f360264185a8fd5c323f82eb431a6a876a0a73c0d06848b','outer original result identity')
need(X['exit_code']==0 and X['process_reaped'] is True and X['automatic_retry'] is False,'actual child exit')
need(D['submissions_allowed']==1 and D['root_exclusive_dispatch_owner'] and not D['automatic_retry'],'dispatch scope')
need(D['argv']==X['argv'],'actual argv')
need(X['argv'][1:4]==['--signal=TERM','--kill-after=1s','64s'],'external timeout')
for name in ['hmm_worker.stdout','hmm_worker.stderr']:
    b=(E/name).read_bytes(); need(len(b)==X[name]['bytes'] and sha(b)==X[name]['sha256'],'worker logs')
need(R['schema']=='hepta.moment-bank-hmm.scientific-result.v1' and R['status']=='scientific_calculations_complete','result schema/status')
need(R['error'] is None and R['counts_finalized'] and R['worker_proposed_exit_code']==0 and R['scientific_qualification_pass'],'result complete')
need(T['worker_proposed_exit_code']==0 and T['scientific_calculations_complete'] and T['counts_finalized'],'terminal')
need(O['child_exit_code']==0 and O['proposed_outer_exit_code']==0 and O['status']=='SCIENTIFIC_EXECUTION_COMPLETE','outer')
need(O['scientific_child_submissions']==1 and not O['automatic_retry'],'outer submissions')
for d in (R,I,D,O):
    need(d['source_freeze_sha256']==sha((M/'SOURCE_FREEZE.json').read_bytes()),'source hash chain')
need(I['python_version']==freeze['python_version']==O['actual_python_version'],'python version')
need(I['python_version'].startswith('3.13.18 '),'python version fixed')
need(R['independent_source_review_sha256']==I['independent_source_review_sha256']==D['review_sha256']==sha((M/'INDEPENDENT_SOURCE_REVIEW.json').read_bytes()),'review hash chain')
need(I['intent_durable_before_any_tree_reference_weight_or_head_calculation'] and not I['automatic_retry'],'intent')
need(abs(I['main_absolute_deadline_monotonic']-I['program_entry_monotonic']-58)<1e-12 and abs(I['finalization_absolute_deadline_monotonic']-I['program_entry_monotonic']-63)<1e-12,'deadlines')
check_desc(T['result'],A);check_desc(T['artifact_manifest'],A)
need(O['original_result_sha256']==sha((A/'RESULT.json').read_bytes()),'outer result binding')
manifest=J(A/'ARTIFACT_MANIFEST.json');need(len(manifest['files'])==199,'manifest count')
need(len({d['path'] for d in manifest['files']})==199,'manifest unique')
for d in manifest['files']:check_desc(d,A)
need(set(d['path'] for d in manifest['files'])==set(p.name for p in A.iterdir() if p.is_file())-{'ARTIFACT_MANIFEST.json','WORKER_TERMINAL.json'},'manifest complete')
need(sum(d['bytes'] for d in manifest['files'])==manifest['bytes_before_manifest_and_terminal']==9318752,'manifest bytes')
need(manifest['within_output_budget_with_reserve'] and manifest['bytes_before_manifest_and_terminal']+1048576<=33554432,'output budget')
check_desc(R['complete_reference_laws'],A);weight_bytes=check_desc(R['actual_f32_weight_bank'],A)
need(len(weight_bytes)==69408 and sha(weight_bytes)=='c65a91c5422ce5a301a1168fba1c6d5b5468cbf874a24b5dbf59a884302c01b8','actual F32 bank')

# Check saved probability tables and saved certificates. No new path/reference enumeration.
lines=(A/'EXACT_MOMENTS_LAWS_AND_F32_READOUTS.jsonl').read_text().splitlines()
need(len(lines)==5784,'case line count')
cases=[[None]*1446 for _ in range(4)]
mass_entries=0; maximum_mean_error=Q(0); maximum_second_error=Q(0)
scale=10**60
for index,line in enumerate(lines):
    c=json.loads(line);li,ti=divmod(index,1446)
    need((c['law_index'],c['tree_index'])==(li,ti),'case canonical order')
    need(c['law_id']==cfg['initial_laws'][li]['id'],'case law identity')
    law=c['full_y_law'];den=law['probability_denominator'];pairs=law['outcome_mass_numerators']
    need(law['outcome_unit']=='one_cent' and den==256000,'law units/denominator')
    need(pairs and all(type(x)==int and type(w)==int and w>0 for x,w in pairs),'integer positive masses')
    need([x for x,_ in pairs]==sorted(set(x for x,_ in pairs)),'sorted unique outcomes')
    need(all(-403<=x<=0 for x,w in pairs),'declared reward range')
    need(sum(w for x,w in pairs)==den,'probability normalization')
    m=rat(c['mean_exact']);q=rat(c['second_moment_exact']);v=rat(c['variance_exact'])
    need(Q(sum(x*w for x,w in pairs),100*den)==m,'saved mean identity')
    need(Q(sum(x*x*w for x,w in pairs),10000*den)==q,'saved second moment identity')
    need(v==q-m*m and v>=0,'saved variance identity')
    lo=rat(c['objective_lower_exact']);hi=rat(c['objective_upper_exact'])
    # Recover the recorded square-root integer witness from the objective endpoint.
    lower_root=1+10*(m-hi);upper_root=1+10*(m-lo)
    k=lower_root*scale
    need(k.denominator==1 and k>=0,'integer root witness')
    k=k.numerator;rad=1+v
    lhs=rad.numerator*scale*scale;dd=rad.denominator
    need(k*k*dd<=lhs<(k+1)*(k+1)*dd,'saved isqrt enclosure')
    exact=k*k*dd==lhs
    need(upper_root==Q(k if exact else k+1,scale),'upper root endpoint')
    need(lo<=hi and (hi-lo in (Q(0),Q(1,10*scale))),'objective enclosure width')
    hexc=c['actual_f64_readout_hex']
    need(set(hexc)=={'mean','second_moment','variance','objective'},'saved float fields')
    fl={key:float.fromhex(value) for key,value in hexc.items()}
    need(all(math.isfinite(x) for x in fl.values()),'finite saved readout')
    need(all(fl[key].hex()==value for key,value in hexc.items()),'canonical saved float words')
    need(fl['variance']>=0 and fl['variance']==fl['second_moment']-fl['mean']*fl['mean'],'stored variance relation without clamp')
    maximum_mean_error=max(maximum_mean_error,abs(Q.from_float(fl['mean'])-m))
    maximum_second_error=max(maximum_second_error,abs(Q.from_float(fl['second_moment'])-q))
    c['_mean']=m;c['_second']=q;c['_variance']=v;c['_lo']=lo;c['_hi']=hi;c['_floats']=fl
    cases[li][ti]=c;mass_entries+=len(pairs)
need(mass_entries==32128,'stored mass entry count')
need(maximum_mean_error==rat(R['maximum_absolute_actual_mean_error_exact']),'maximum saved mean error')
need(maximum_second_error==rat(R['maximum_absolute_actual_second_moment_error_exact']),'maximum saved second error')
# Recover four root moments by linear inversion of two already-saved law tables.
# This is certificate consistency, not DP, policy execution, or dot-product replay.
coefficients=[];recovered=[]
for ti in range(1446):
    a,b=cases[0][ti],cases[1][ti]
    dm=b['_mean']+2
    d=(3*a['_mean']-2*dm,2*dm-a['_mean'])
    fm=b['_second']+4*b['_mean']+4
    f=(3*a['_second']-2*fm,2*fm-a['_second'])
    recovered.append((d,f))
    coefficients.extend((d[0],d[1],Q(1),Q(1),Q(0),Q(0),f[0],f[1],2*d[0],2*d[1],Q(1),Q(1)))
    for li,law in enumerate(cfg['initial_laws']):
        p=tuple(Q(n,law['probability_denominator']) for n in law['probability_numerators'])
        rr=tuple(Q(n,100) for n in law['accumulated_reward_cents'])
        ss=tuple(p[z]*rr[z] for z in range(2));tt=tuple(p[z]*rr[z]*rr[z] for z in range(2))
        need(sum(ss)+p[0]*d[0]+p[1]*d[1]==cases[li][ti]['_mean'],'cross-law first-moment identity')
        need(sum(tt)+2*(ss[0]*d[0]+ss[1]*d[1])+p[0]*f[0]+p[1]*f[1]==cases[li][ti]['_second'],'cross-law second-moment identity')
need(len(coefficients)==17352,'coefficient shape')
words=struct.unpack('<17352I',weight_bytes);values=struct.unpack('<17352f',weight_bytes)
maximum_coefficient_error=Q(0)
for word,value,exact in zip(words,values,coefficients):
    need(math.isfinite(value),'finite coefficient')
    need(struct.pack('<f',float(exact))==struct.pack('<I',word),'declared serialization word')
    err=abs(Q.from_float(value)-exact)
    maximum_coefficient_error=max(maximum_coefficient_error,err)
    neighbors=(1,0x80000001) if word in (0,0x80000000) else ((word-1)&0xffffffff,(word+1)&0xffffffff)
    for neighbor in neighbors:
        other=struct.unpack('<f',struct.pack('<I',neighbor))[0]
        if math.isfinite(other):
            other_err=abs(Q.from_float(other)-exact)
            need(err<=other_err,'nearest F32 word')
            if other_err==err: need(word%2==0,'ties to even')
need(maximum_coefficient_error==rat(R['actual_f32_weight_bank']['maximum_absolute_coefficient_error_exact']),'coefficient max error')
trees=J(A/'TREE_BANK.json')
need(trees['tree_counts']==[2,6,38,1446] and len(trees['levels'])==4,'tree counts')
need(trees['tuple_fields']==['action','negative_observation_child','positive_observation_child'],'tree semantics')
for h,level in enumerate(trees['levels']):
    need(len(level)==trees['tree_counts'][h] and level[:2]==[[0,-1,-1],[1,-1,-1]],'stop trees')
    if h:
        prev=trees['tree_counts'][h-1]
        need(len(level)==2+prev*prev,'complete child Cartesian-product count')
        for i,item in enumerate(level[2:]):
            need(item==[2,i//prev,i%prev],'stored complete tree indexing')
# Check all preserved group memberships, strict inequalities, and saved-output argmax.
rank_summaries=[];separations=0;groups_count=0
for li in range(4):
    rank=J(A/('LAW_'+str(li)+'_EXACT_ORDER.json'))
    need(rank['schema']=='hepta.moment-bank-hmm.exact-global-order.v1' and rank['law_index']==li,'rank schema')
    law=cfg['initial_laws'][li];need(rank['law']==law,'ranking law')
    p=[Q(n,law['probability_denominator']) for n in law['probability_numerators']]
    rr=[Q(n,100) for n in law['accumulated_reward_cents']]
    features=p+[p[z]*rr[z] for z in range(2)]+[p[z]*rr[z]*rr[z] for z in range(2)]
    need([rat(x) for x in rank['input_features_exact']]==features,'ranking input moments')
    groups=rank['groups_in_ascending_objective_interval_order'];covered=[];seen_keys=set();previous_hi=None
    for g in groups:
        ids=g['tree_indices'];need(ids==sorted(set(ids)) and ids,'group unique indices')
        m=rat(g['mean_exact']);v=rat(g['variance_exact']);lo=rat(g['objective_lower_exact']);hi=rat(g['objective_upper_exact'])
        need((m,v) not in seen_keys,'unique moment group');seen_keys.add((m,v))
        for ti in ids:
            need(0<=ti<1446,'group tree range');c=cases[li][ti]
            need((m,v,lo,hi)==(c['_mean'],c['_variance'],c['_lo'],c['_hi']),'group/case identity')
        if previous_hi is not None:
            need(previous_hi<lo,'strict adjacent objective separation');separations+=1
        previous_hi=hi;covered.extend(ids)
    need(sorted(covered)==list(range(1446)),'ranking full partition')
    need(len(groups)==rank['distinct_exact_mean_variance_groups'],'rank group count')
    need(rank['strict_interval_order_for_all_distinct_groups'] and not rank['unseparated_distinct_group_representatives'],'rank qualification')
    need(rank['same_mean_variance_ties_only_claimed_when_strict_order_passes'],'tie boundary')
    need(rank['exact_global_best_tree_indices']==groups[-1]['tree_indices'],'exact best group')
    saved_values=[c['_floats']['objective'] for c in cases[li]]
    selected=max(range(1446),key=lambda ti:saved_values[ti])
    need(selected==rank['selected_actual_f32_tree_index'],'argmax of saved binary64 values / first-index ties')
    need(cases[li][selected]['actual_f64_readout_hex']['objective']==rank['selected_actual_binary64_objective_hex'],'selected saved value')
    need(selected in rank['exact_global_best_tree_indices'] and rank['selected_tree_is_true_global_optimum'],'true optimality of actual selection')
    need(rat(rank['selected_tree_true_objective_regret_interval']['lower'])==rat(rank['selected_tree_true_objective_regret_interval']['upper'])==0,'zero true regret certificate')
    summary={k:v for k,v in rank.items() if k!='groups_in_ascending_objective_interval_order'}
    expected_summary=dict(R['law_summaries'][li]);check_desc(expected_summary.pop('complete_ranking'),A)
    need(summary==expected_summary,'result/ranking summary identity')
    rank_summaries.append({'law_index':li,'law_id':law['id'],'group_count':len(groups),'selected_tree_index':selected,'exact_best_tree_indices':rank['exact_global_best_tree_indices'],'selected_saved_readouts':cases[li][selected]['actual_f64_readout_hex'],'selected_true_mean_exact':qr(cases[li][selected]['_mean']),'selected_true_variance_exact':qr(cases[li][selected]['_variance'])})
    groups_count+=len(groups)
need(separations==4762 and groups_count==4766,'ranking total counts')

counters=R['counters']
for key,value in R['expected_completed_operation_counts'].items():need(counters[key]==value,'declared actual count '+key)
need(counters==O['counts'],'outer/worker count identity')
need(counters['distinct_moment_group_adjacent_separations_verified']==separations and counters['f32_selected_trees_qualified']==4,'ordering counts')
for key in ['explicit_rng_api_calls','model_training_steps','native_calls','original_checkpoint_reads','original_panel_rows','random_samples']:
    need(counters[key]==0,'forbidden scientific scope '+key)
progress_paths=sorted(A.glob('PROGRESS_*.json'))
need(len(progress_paths)==190 and [p.name for p in progress_paths]==['PROGRESS_'+format(i,'04d')+'.json' for i in range(190)],'progress no holes')
previous_counts={key:0 for key in counters};previous_elapsed=0
for p in progress_paths:
    pr=J(p)
    need(pr['schema']=='hepta.moment-bank-hmm.durable-progress.v1' and pr['counters_are_completed_at_this_snapshot_not_final_if_process_stops'],'progress semantics')
    need(set(pr['counters'])==set(counters),'progress counter names')
    for key,n in pr['counters'].items():
        need(type(n)==int and previous_counts[key]<=n<=counters[key],'monotone bounded count '+key)
    elapsed=pr['elapsed_from_program_entry_seconds'];need(previous_elapsed<=elapsed<58,'monotone work deadline')
    previous_counts=pr['counters'];previous_elapsed=elapsed
need(previous_counts==counters,'last progress final actual counts')
first=J(progress_paths[0]);need(first['phase']=='intent_complete_no_scientific_calls' and all(n==0 for n in first['counters'].values()),'zero counters before scientific work')
need(R['f32_integrity_io_snapshot_before_manifest']=={'completed_bytes':69408,'completed_reads':1,'read_attempts':1},'pre-manifest integrity reads')
need(T['f32_integrity_io_after_manifest']=={'completed_bytes':138816,'completed_reads':2,'read_attempts':2},'post-manifest integrity reads')
need(T['f32_consumption_file_readbacks']==1 and T['f32_consumption_serialized_bytes_read']==69408 and T['f32_total_completed_worker_file_reads']==3 and T['f32_total_completed_worker_file_bytes']==208224 and T['f32_io_completion_check_pass'],'full F32 IO accounting')
rs=R['resource_snapshot_before_terminal_write'];need(rs['address_space_soft_hard']==[268435456,268435456] and rs['cpu_soft_hard']==[60,60],'OS limit records')
need(len(R['actual_affinity'])==1 and rs['snapshot_within_declared_limits'] and rs['elapsed_seconds_from_program_entry']<63 and rs['maximum_rss_bytes']<=268435456 and rs['process_cpu_seconds_since_process_start']<=60,'resource snapshot')
need(T['elapsed_after_manifest_seconds']<63 and X['elapsed_seconds']<65 and O['total_outer_elapsed_seconds']<65,'outer/terminal time')
stdout=json.loads((E/'hmm_worker.stdout').read_text())
need(stdout['worker_exit_code']==0 and stdout['elapsed_after_all_durable_writes_seconds']<63 and stdout['cpu_after_all_durable_writes_seconds']<60 and stdout['maximum_rss_bytes']<=268435456,'post-write stdout resource record')
check_desc(stdout['result'],A);check_desc(stdout['worker_terminal'],A)
need(R['sources_unchanged_after_computation'] and not R['forbidden_process_network_or_import_attempts'],'source/guard completion')
for key in ['all_5784_exact_moment_pairs_pass','all_11568_scalar_moment_equalities_pass','all_four_actual_f32_selections_are_exact_optima','all_four_exact_global_orders_pass']:
    need(R[key] is True,'scientific gates')
need(not R['original_360_second_contract_reused'] and not R['original_v5_strict_failure_changed'] and R['production_adoption_count']==0,'old failure/no adoption')
inventory_object={'schema':'hepta.hmm.python-actual-independent-binding-inventory.v1','original_zip':desc(zip_path,BASE),'archive_members':inventory,'member_count':213,'manifest_member_count':199,'all_members_byte_identical_to_original_archive':True}
write('BINDING_INVENTORY.json',inventory_object)

checks={
'original_archive':{'pass':True,'zip_bytes':len(rawzip),'zip_sha256':sha(rawzip),'members':213,'safe_unique_names':True,'all_crc_pass':True,'all_local_bytes_equal':True,'worker_manifest_bound_members':199,'worker_manifest_complete':True},
'identity_and_physical_execution':{'pass':True,'five_sources_and_freeze_and_independent_review_byte_bound':True,'actual_python_version':I['python_version'],'external_child_exit_code':X['exit_code'],'process_reaped':True,'root_dispatch_limit':1,'outer_completed_child_submissions':1,'automatic_retry':False,'external_elapsed_seconds':X['elapsed_seconds'],'outer_elapsed_seconds':O['total_outer_elapsed_seconds'],'worker_program_entry_to_post_write_seconds':stdout['elapsed_after_all_durable_writes_seconds'],'worker_cpu_post_write_seconds':stdout['cpu_after_all_durable_writes_seconds'],'rss_bytes':stdout['maximum_rss_bytes'],'affinity':R['actual_affinity'],'os_limits_recorded':rs,'original_sources_after_computation_unchanged':True},
'saved_case_certificates':{'pass':True,'saved_records':5784,'saved_probability_mass_entries':mass_entries,'normalization_and_integer_payoff_checks':5784,'saved_first_and_second_moment_equalities':11568,'saved_variance_identities':5784,'exact_recorded_square_root_witness_inequalities':5784,'sqrt_solver_calls_added':0,'saved_binary64_words_checked':23136,'saved_variance_computation_relation_checked':5784,'maximum_saved_mean_error_exact':qr(maximum_mean_error),'maximum_saved_second_error_exact':qr(maximum_second_error)},
'saved_weight_and_tree_certificates':{'pass':True,'root_moment_pairs_recovered_by_linear_inversion_of_saved_tables':1446,'cross_law_moment_identity_checks':5784,'raw_weight_bytes':len(weight_bytes),'raw_weight_sha256':sha(weight_bytes),'all_f32_words_checked':17352,'nearest_f32_and_ties_even_checks':17352,'maximum_coefficient_error_exact':qr(maximum_coefficient_error),'stored_tree_levels_checked':4,'stored_tree_nodes_checked':1492,'method':'Algebraic inversion of two already-saved joint-law moment tables; check all four saved tables and all serialized words. No dynamic-programming backup, path enumeration, weighted head dot, or policy execution.'},
'saved_ordering_and_selection':{'pass':True,'complete_partitioned_cases':5784,'exact_moment_groups':groups_count,'strict_adjacent_group_separations':separations,'saved_output_argmax_rules_checked':4,'actual_selected_tree_true_optimality_certificates':4,'selected_tree_indices':[s['selected_tree_index'] for s in rank_summaries],'laws':rank_summaries},
'completed_accounting':{'pass':True,'progress_receipts':190,'all_completed_counters_monotone_and_final':True,'actual_worker_counters':counters,'f32_consumption_reads':1,'f32_integrity_reads_after_manifest':2,'f32_total_reads':3,'f32_total_read_bytes':208224,'output_bytes_before_manifest_terminal':manifest['bytes_before_manifest_and_terminal'],'output_with_reserve_within_budget':True,'reference_path_counter_basis':'Preserved actual counters and previously independently audited source control flow. Reviewer does not re-enumerate paths.'}}

review_out={
'schema':'hepta.moment-bank-hmm.actual-independent-evidence-review.v1','reviewer':'root/shadow_resume','execution_id':R['execution_id'],'review_pass':True,'scientific_result_evidence_pass':True,'actual_external_exit_zero_verified':True,
'original_source_freeze_sha256':sha((M/'SOURCE_FREEZE.json').read_bytes()),'original_source_review_sha256':sha((M/'INDEPENDENT_SOURCE_REVIEW.json').read_bytes()),'original_result_sha256':sha((A/'RESULT.json').read_bytes()),'original_zip_sha256':sha(rawzip),'binding_inventory':desc(OUT/'BINDING_INVENTORY.json',OUT),'checks':checks,
'cross_runtime_comparison':{'comparison_basis':'Python original raw bank SHA and exact selected indices equal the independently reviewed V8 immutable result; V8 execution was separate and is not reclassified as Python/native execution.','v8_review_git_tree':'040dd8381e413f8b7b16cb9f4c5ede0a2a739916','v8_review_git_blob':'99440763a6369e349c30289bee2825b747edecf5','v8_review_sha256':'151e5378660c4c24c0a97998f70e1477937a27941ce2e4345b982797adbed224','byte_identical_f32_bank':True,'selected_indices_identical':True},
'interpretation':{'finite_scope':'Four predeclared initial joint laws and all 1446 deterministic observation-feedback trees with at most three continuation steps. Controller knows the initial law/moments but not realized initial hidden state or accumulated payoff.','mathematical_objective':'F = mean - (sqrt(1+variance)-1)/10. U=h^{-1}(F) is not numerically evaluated.','zero_training':True,'serialized_f32_bank_is_consumed_before_selection':True,'f32_selection_is_certified_exact_optimal_on_all_four_laws':True,'h3_two_swapped_initial_payoff_laws_selected_same_tree_213':True,'h0_opposite_action_example_not_claimed_as_h3_observation':True,'no_real_checkpoint_endpoint_gain_claim':True},
'evidence_limits':['Checker reads saved artifacts, does integer/rational certificate arithmetic and verifies serialized coefficients. It does not rerun experiment, DP, path-law reference, objective sqrt solver, F32/F64 head, native code, or model.','No bit-for-bit nonlinear objective replay was added. Saved binary64 words and saved-argmax selection are checked; exact global optimality is established independently from stored full-law moments and integer interval certificates.','Physical path/operation totals are evidence from completed process and audited source, not independently re-executed reference calls.','Real provider collection/release receipts are supplied separately by root; this review binds original child external terminal and original artifact, and does not manufacture provider returncodes.','This finite 1446-tree bank is not old 2x48 head, unbounded-horizon solution, fixed-budget deployment proof, training-quality comparison, or real HeptaTrader trading validation.'],
'review_added_operations':{'model_calls':0,'new_head_calls':0,'native_calls':0,'dynamic_programming_backups':0,'new_reference_calls':0,'path_enumerations':0,'sqrt_solver_calls':0,'scientific_redispatches':0,'training_steps':0,'random_samples':0,'production_adoption_count':0},
'prior_failures_modified':False,'production_adoption_count':0}
write('ACTUAL_COLAB_HMM_INDEPENDENT_REVIEW.v1.json',review_out)
print(json.dumps({'review_pass':True,'review':desc(OUT/'ACTUAL_COLAB_HMM_INDEPENDENT_REVIEW.v1.json',OUT),'inventory':desc(OUT/'BINDING_INVENTORY.json',OUT),'selected_tree_indices':[s['selected_tree_index'] for s in rank_summaries],'case_count':5784,'raw_weight_sha256':sha(weight_bytes),'scientific_reexecutions':0},ensure_ascii=False))

