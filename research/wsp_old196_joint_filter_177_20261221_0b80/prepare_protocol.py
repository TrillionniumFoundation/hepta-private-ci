"""Metadata and AST-only preparation; no synthetic/actual module is imported."""
from pathlib import Path
import ast,hashlib,json,re

ROOT=Path(__file__).resolve().parent
WORK=ROOT.parent
AUDIT=WORK/'old196_risk_support_audit_v1'
REMOTE='/home/qian-qi/wsp0b80-old196-joint-gate-filter177-v1'
AUDIT_REMOTE='/home/qian-qi/wsp0b80-old196-development177-risk-support-audit-v1'
EVENT='wsp0b80-old196-joint-gate-filter-development177-once-v1'


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def save(name,value):
    raw=(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    with (ROOT/name).open('xb') as handle:handle.write(raw)
    return pin(raw)


def main():
    previous_raw=(AUDIT/'PROTOCOL_FROZEN.json').read_bytes();previous=json.loads(previous_raw)
    metadata=dict(previous['metadata_inputs']);origins={k:dict(from_completed_audit_protocol=pin(previous_raw)) for k in metadata}
    attachments={}
    def local(role,path,remote):
        data=path.read_bytes();metadata[role]=dict(path=remote,**pin(data))
        origins[role]=dict(local_metadata_path=str(path),**pin(data))
    local('audit_protocol',AUDIT/'PROTOCOL_FROZEN.json',AUDIT_REMOTE+'/PROTOCOL_FROZEN.json')
    for role,name in (('audit_result','RESULT.json'),('audit_schema','ARRAY_SCHEMA.json'),('audit_manifest','OUTPUT_MANIFEST.json')):
        local(role,AUDIT/'downloaded_output'/name,AUDIT_REMOTE+'/audit_once/'+name)
    for role,name in (('audit_start','ORIGINAL_AUDIT_START.json'),('audit_status','ORIGINAL_AUDIT_STATUS_01.json'),
                      ('audit_log','ORIGINAL_AUDIT_LOG_READ_01.json')):
        local(role,AUDIT/'execution'/name,REMOTE+'/'+name)
        attachments[name]=dict(local=str(AUDIT/'execution'/name),**pin((AUDIT/'execution'/name).read_bytes()))
    risk_protocol=json.loads((WORK/'global_hinge_action_gate_v1/ACTUAL_PROTOCOL_FROZEN.json').read_bytes())
    pmf_root=risk_protocol['pmf_root']
    for role,name in (('pmf_result','RESULT.json'),('pmf_case_index','CASE_INDEX.json'),('pmf_manifest','OUTPUT_MANIFEST.json')):
        local(role,WORK/'development177_own_pmf_export_v1/downloaded_output'/name,pmf_root+'/'+name)
        assert metadata[role]==risk_protocol['metadata_inputs'][role]
    assert len(metadata)==25
    own_sizes=json.loads((WORK/'old196_development177_actions_export_v1/NEXT_RISK_AUDIT_INPUT_SIZE_METADATA.json').read_bytes())
    audit_manifest=json.loads((AUDIT/'downloaded_output/OUTPUT_MANIFEST.json').read_bytes())
    pmf_manifest=json.loads((WORK/'development177_own_pmf_export_v1/downloaded_output/OUTPUT_MANIFEST.json').read_bytes())
    flags=[r for r in audit_manifest if re.fullmatch(r'development_[0-9]{3}_FLAGS.u8',r['name'])]
    payoffs=[r for r in pmf_manifest if re.fullmatch(r'development_[0-9]{3}_PAYOFF.json',r['name'])]
    assert len(flags)==len(payoffs)==177 and sum(r['bytes'] for r in flags)==538888
    sizes=dict(saved_action_bytes=own_sizes['saved_action_bytes'],flags_bytes=sum(r['bytes'] for r in flags),
        own_compressed_bytes=own_sizes['own_compressed_bytes'],risk_compressed_bytes=own_sizes['risk_compressed_bytes'],
        saved_parent_payoff_bytes=sum(r['bytes'] for r in payoffs))
    names=('filter_rule.py','policy_flow.py','saved_io.py','saved_inputs.py','filter_pipeline.py',
        'qualification_reference.py','qualification.py','run_once.py','run_filter_once.sh','exact_math.py',
        'directed_mixture.py','common_threshold.py','MATHEMATICS_AND_SCOPE_ZH.md','SOURCE_REUSE_AND_NOVELTY_ZH.md',
        'UNCHANGED_REUSED_SOURCES.json','prepare_protocol.py')
    sources={}
    for name in names:
        raw=(ROOT/name).read_bytes()
        if name.endswith('.py'):ast.parse(raw,filename=name);compile(raw,name,'exec')
        sources[name]=pin(raw)
    assert not (ROOT/'ONCE.lock').exists() and not (ROOT/'filter_once').exists()
    budget=dict(one_CPU=True,nice=15,CPU_soft=45,CPU_hard=46,AS_bytes=512<<20,FSIZE_bytes=4<<20,
        NOFILE=64,CORE=0,work_CPU_stop=42,work_wall_stop=53,alarm_seconds=60,outer_KILL_seconds=65,
        H_timeout_seconds=75,H_memory_bytes=640<<20,H_cpu_quota_percent=100,total_output_bytes=64<<20,
        terminal_reserve_bytes=2<<20,max_writer_artifacts=1460,stdout_stderr_expected_each_under_4096=True,
        lock_bytes_included=True,hard_termination_may_prevent_STOPPED_receipt=True,
        directory_fsync_before_success_stdout=[REMOTE+'/filter_once',REMOTE],
        directory_open_allowed_only_in_terminal_sync_phase=True)
    protocol=dict(schema='hepta.old196.fixed-joint-filter.protocol.v1',status='DRAFT_AWAITING_FULL_REVIEW',
        event=EVENT,remote_root=REMOTE,action_root=previous['action_root'],audit_root=AUDIT_REMOTE+'/audit_once',
        reward_root=previous['reward_root'],risk_root=previous['risk_root'],pmf_root=pmf_root,
        sources=sources,metadata_inputs=metadata,transport_only_attachments=attachments,
        predecessors=dict(export=dict(job='1a29cf5c42c-d253-9069',
            request_digest='a4b79cbcd922038b670c7de281d42c298856edc3e6216e0297a71121ac3f3154',
            root=str(Path(previous['action_root']).parent)),
            audit=dict(job='1a29d12c076-d253-92e6',
            request_digest='bbe9e369fca5303eb3bd725a1e04796a13f48ea09a6a9d25b61f3d4276dba118',root=AUDIT_REMOTE)),
        fixed_eta='84307385024375687/72057594037927936',tail_mass='1/20',uniform_world_weight='1/177',
        selection=dict(worlds=177,states=76984,arms=previous['selection']['arms'],parent='E6_BASELINE',
            split_counts=dict(old=1,train=16,validation=16,iid=72,ood=72),all_worlds_previously_exposed=True,
            new64_or1024_reads=0),
        candidate_rule='for each old arm retain old action iff original joint gate admits it; otherwise original E6 action',
        phases=['closed-input synthetic qualification','metadata bind and original actions/FLAGS reads',
            'all 1239 candidate tables and GLOBAL_FILTER_SEAL fsynced, immutable, then all exact-byte-readback verified',
            'own/risk/parent-PMF inputs released, all filtered rules reverified',
            '15 fixed policy root distribution evaluations per world','same-axis Q128 pooled bounds and all-arm report'],
        input_accounting=dict(metadata_files=len(metadata),metadata_bytes=sum(r['bytes'] for r in metadata.values()),
            original_payload_files=2124,original_payload_bytes=sum(sizes.values()),
            total_original_input_bytes=sum(sizes.values())+sum(r['bytes'] for r in metadata.values()),
            payload_sizes_by_role=sizes,construction_payload_reads=1593,evaluation_original_payload_reads=531,
            filtered_action_exact_readbacks=1239,complete_seal_readbacks=2,
            input_file_cap=4<<20,expanded_file_cap=16<<20,expanded_total_cap=256<<20,
            exact_fraction_bits=16384,preoperation_integer_bits=32770,arithmetic_operations_cap=12000000),
        work=dict(new_explicit_action_controllers=7,new_action_files=1239,new_action_bytes=538888,
            original_and_filtered_policy_axis=15,root_policy_distribution_expansions=2655,
            max_prefix_nodes_per_policy=121,max_terminal_paths_per_policy=27,max_loss_atoms_per_policy=54,
            max_total_prefix_nodes=321255,max_total_terminal_paths=71685,max_total_loss_atoms=143370,
            all_state_gate_verifications=538888,normalized_edges=83478,normalized_rows=58214,legal_actions=289166,
            new_Actor=0,new_head=0,new_argmax=0,new_gradients=0,new_LP=0,new_Bellman_max=0,new_worlds=0,
            independent_law_reads=0,weight_changes=0),
        synthetic=dict(graphs=6,policy_axis=[12,192,108,108,4,2],policies=426,root_flow_calls=858,
            independent_complete_path_comparisons=852,mean_hinge_bound_checks=852,rejections=16,
            maximum_tree_fixture_nodes=121,maximum_tree_fixture_leaves=27,
            own_actual_input_whitelist_empty=True,independent_reference='complete terminal paths and exact min-eta CVaR',
            isolated_arithmetic_cpu_stop=8,isolated_arithmetic_wall_stop=10,actual_process_caps_not_extended=True),
        resources=budget,route=dict(host='rog',
            reason='Immutable original payloads exceed the recorded formal Colab private 8MiB/16-file contract; use existing saved assets, no old UNKNOWN runtime.'),
        command=dict(executable='/usr/bin/nice',args=['-n','15','/bin/sh',REMOTE+'/run_filter_once.sh','EXACT_FROZEN_PROTOCOL_SHA256'],
            cwd=REMOTE,env={'PYTHONDONTWRITEBYTECODE':'1'}),
        quality=dict(all_filtered_states_joint_safe_required=True,each_filtered_root_mean_nondecrease_required=True,
            each_filtered_root_common_eta_hinge_increase_forbidden=True,
            pooled_CVaR_guarantee_from_fixed_parent_optimal_eta=True,
            individual_world_CVaR_reported_not_guaranteed=True,strict_gains_reported_not_assumed=True,
            old_arms_not_discarded_on_any_measured_failure=True,external_prices_unregistered=True,production_NDU=False),
        failure=dict(no_automatic_retry=True,preserve_all_partial_outputs=True,
            unknown_recovery_same_identity_only=True,completion_requires='original H durable succeeded0, complete logs, exact output pins and resource gates'),
        interpretation=dict(controller_not_equal_capacity_neural_weight_edit=True,
            root_distribution_work_counted=True,own_model_conditional_not_external_law_guarantee=True,
            source_reading_without_data_fitting=True,all_seven_candidates_preserved_without_selection=True),
        historical_unknown='Real147 v2 remains fenced historical UNKNOWN; never replayed or consumed by this event.',
        delivery=dict(public='source, fixed protocol, original receipts and aggregate report only',
            private='per-world PMFs, action arrays and complete inputs retained in private ROG archive',
            Library_quota_blocked=True,no_new_Library_upload_planned=True))
    result=save('PROTOCOL_DRAFT_V3.json',protocol)
    receipt=save('PREPARATION_RECEIPT_V3.json',dict(scope='metadata/AST-only preparation, no imported target or fixture execution',
        protocol=result,sources=sources,metadata_origins=origins,transport_only_attachments=attachments,
        original_input_accounting=protocol['input_accounting'],actual_payload_reads=0,synthetic_runs=0,
        filtering_runs=0,policy_distribution_runs=0))
    print(json.dumps(dict(protocol=result,receipt=receipt,source_files=len(sources),source_bytes=sum(x['bytes'] for x in sources.values()),
        metadata_files=len(metadata),actual_payload_reads=0,input_bytes=protocol['input_accounting']['total_original_input_bytes'])))


if __name__=='__main__':main()
