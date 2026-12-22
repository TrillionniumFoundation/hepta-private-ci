"""Source/metadata-only preparation; never import the audit or open payloads."""
from pathlib import Path
import ast
import hashlib
import json

ROOT = Path(__file__).resolve().parent
WORK = ROOT.parent
OLD = WORK / 'old196_development177_actions_export_v1'
REMOTE = '/home/qian-qi/wsp0b80-old196-development177-risk-support-audit-v1'
OLD_REMOTE = '/home/qian-qi/wsp0b80-old196-development177-saved-actions-export-v1'
RISK_REMOTE = '/home/qian-qi/wsp0b80-development177-global-hinge-action-gate-v1'
REWARD_REMOTE = '/home/qian-qi/wsp0b80-head147-reward-only-export-preparation-v1/export_once'
EVENT = 'wsp0b80-old196-development177-saved-risk-support-audit-once-v1'


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def write(name, value):
    raw = (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2) + '\n').encode()
    with (ROOT / name).open('xb') as handle:
        handle.write(raw)
    return pin(raw)


def main():
    metadata, origins = {}, {}
    def saved(role, local, remote):
        data = Path(local).read_bytes()
        metadata[role] = dict(path=remote, **pin(data))
        origins[role] = dict(local_metadata_path=str(local), **pin(data))
    saved('export_protocol', OLD/'PROTOCOL_FROZEN.json', OLD_REMOTE+'/PROTOCOL_FROZEN.json')
    saved('export_result', OLD/'downloaded_output/RESULT.json', OLD_REMOTE+'/export_once/RESULT.json')
    saved('export_models', OLD/'downloaded_output/MODEL_IDENTITIES.json', OLD_REMOTE+'/export_once/MODEL_IDENTITIES.json')
    for role, suffix in (('export_start','START'),('export_status','DURABLE_STATUS'),
                         ('export_log','COMPLETE_LOG_READ')):
        name = 'ORIGINAL_EXPORT_' + suffix + '.json'
        saved(role, OLD/'execution'/name, REMOTE+'/'+name)
    for role, number in (('export_case_index',1),('export_manifest',2)):
        local = OLD/f'execution/OUTPUT_METADATA_INFO_{number}.json'
        response = json.loads(local.read_bytes())
        value = response.get('structuredContent')
        if value is None:
            value = json.loads(next(r['text'] for r in response['content'] if r['type']=='text'))
        assert value['path'] == OLD_REMOTE+'/export_once/'+('CASE_INDEX.json' if number==1 else 'OUTPUT_MANIFEST.json')
        metadata[role] = dict(path=value['path'], bytes=value['size'], sha256=value['sha256'])
        origins[role] = dict(saved_tool_response_path=str(local), **pin(local.read_bytes()),
                             fixed_remote_version=value['version'], payload_not_read=True)
    saved('risk_protocol', OLD/'RISK_PROTOCOL_FROZEN.json', RISK_REMOTE+'/ACTUAL_PROTOCOL_FROZEN.json')
    saved('risk_result', OLD/'RISK_COMPLETED_RESULT.json', RISK_REMOTE+'/actual_once/RESULT.json')
    saved('risk_manifest', OLD/'RISK_OUTPUT_MANIFEST.json', RISK_REMOTE+'/actual_once/OUTPUT_MANIFEST.json')
    metadata['risk_case_index'] = json.loads((OLD/'PROTOCOL_FROZEN.json').read_bytes())['metadata_inputs']['risk_case_index']
    origins['risk_case_index'] = dict(from_already_executed_export_protocol=True, payload_not_read=True)
    saved('risk_threshold', WORK/'global_hinge_action_gate_v1/downloaded_output/GLOBAL_PARENT_THRESHOLD.json',
          RISK_REMOTE+'/actual_once/GLOBAL_PARENT_THRESHOLD.json')
    saved('reward_manifest', OLD/'REWARD177_OUTPUT_MANIFEST.json', REWARD_REMOTE+'/OUTPUT_MANIFEST.json')
    saved('reward_case_index', WORK/'head147_reward_only_export_preparation_v1/execution_v2/downloaded_output/CASE_INDEX.json',
          REWARD_REMOTE+'/CASE_INDEX.json')
    expected_roles = {'export_protocol','export_result','export_models','export_start','export_status',
        'export_log','export_case_index','export_manifest','risk_protocol','risk_result','risk_manifest',
        'risk_case_index','risk_threshold','reward_manifest','reward_case_index'}
    assert set(metadata) == expected_roles
    sizes = json.loads((OLD/'NEXT_RISK_AUDIT_INPUT_SIZE_METADATA.json').read_bytes())
    assert sizes['own_compressed_bytes']+sizes['risk_compressed_bytes']+sizes['saved_action_bytes'] == 15136629
    names = ('gate_support.py','saved_io.py','saved_inputs.py','qualification.py','audit_pipeline.py',
             'run_once.py','run_audit_once.sh','METHOD_AND_SCOPE_ZH.md','prepare_protocol.py')
    sources = {}
    for name in names:
        raw = (ROOT/name).read_bytes()
        if name.endswith('.py'):
            ast.parse(raw, filename=name)
            compile(raw, name, 'exec')
        sources[name] = pin(raw)
    assert not (ROOT/'ONCE.lock').exists() and not (ROOT/'audit_once').exists()
    protocol = dict(schema='hepta.old196.saved-risk-support-audit.protocol.v1',status='DRAFT_AWAITING_FULL_REVIEW',
        event=EVENT,remote_root=REMOTE,action_root=OLD_REMOTE+'/export_once',risk_root=RISK_REMOTE+'/actual_once',
        reward_root=REWARD_REMOTE,sources=sources,metadata_inputs=metadata,
        previous_export_job='1a29cf5c42c-d253-9069',
        previous_export_request_digest='a4b79cbcd922038b670c7de281d42c298856edc3e6216e0297a71121ac3f3154',
        fixed_eta='84307385024375687/72057594037927936',tail_mass='1/20',uniform_world_weight='1/177',
        selection=dict(worlds=177,states=76984,arms=['direct_q147','direct_belief49','direct_joint196',
            'pgd20','pgd100','pgd500','pgd2000'],parent='E6_BASELINE',
            split_counts=dict(old=1,train=16,validation=16,iid=72,ood=72),all_worlds_previously_exposed=True),
        input_accounting=dict(metadata_bytes=sum(x['bytes'] for x in metadata.values()),
            payload_files=1770,payload_bytes=15136629,metadata_files=len(metadata),
            total_actual_read_bytes=sum(x['bytes'] for x in metadata.values())+15136629,
            input_file_cap=4<<20,expanded_file_cap=16<<20,expanded_total_cap=256<<20,
            manifest_declared_payloads=sizes,fraction_bits=4096,row_accumulator_bits=8192,
            row_preoperation_denominator_bits=16384),
        work=dict(real_BFS_calls=2832,normalized_edges=83478,normalized_rows=58214,
            legal_actions=289166,original_zero_probability_edges=0,max_total_BFS_nodes_plus_links=10000000,
            new_occupancy_or_probability_propagations=0,new_value_or_distribution_DP=0,new_model_or_head=0,
            new_argmax=0,new_LP_or_gradient=0,new_worlds=0,independent_law_reads=0,weight_changes=0),
        synthetic=dict(fixtures=8,BFS_calls=32,scalar_pairs=25,positive_row_fixtures=2,invalid_rejections=8,
            reference='all complete small-DAG paths and direct Fraction expressions',
            all_checks_before_any_actual_metadata_or_payload_read=True),
        resources=dict(one_CPU=True,nice=15,CPU_soft=30,CPU_hard=31,AS_bytes=512<<20,
            work_CPU_stop=28,work_wall_stop=42,alarm_seconds=45,outer_KILL_seconds=50,H_timeout_seconds=60,
            H_memory_bytes=640<<20,H_cpu_quota_percent=100,NOFILE=64,CORE=0,FSIZE_bytes=4<<20,
            total_output_bytes=32<<20,terminal_reserve_bytes=1<<20,max_writer_artifacts=550,
            protocol_lock_bytes_included=True,protocol_lock_is_not_writer_artifact=True),
        route=dict(host='rog',reason='Existing immutable payloads alone exceed the recorded formal Colab private 8MiB/16-file contract; no new allocation or unknown runtime use.'),
        command=dict(executable='/usr/bin/nice',args=['-n','15','/bin/sh',REMOTE+'/run_audit_once.sh',
                     'EXACT_FROZEN_PROTOCOL_SHA256'],cwd=REMOTE,env={'PYTHONDONTWRITEBYTECODE':'1'}),
        failure=dict(no_automatic_retry=True,preserve_partial_outputs=True,unknown_original_identity_only=True,
            completion_requires='same original H durable succeeded0, all complete logs, output pins and total resource gates'),
        interpretation=dict(gate_is_sufficient_not_necessary=True,first_bad_support_is_path_existence=True,
            no_occupancy_frequency=True,individual_world_CVaR_guarantee=False,strict_improvement=False,
            global_scope='uniform177 mixture under the same stored own law and fixed parent-optimal eta',
            production_NDU=False,resource_prices_unregistered=True),
        historical_unknown='real147 v2 remains fenced historical UNKNOWN with current quiescence unproved; this event never replays or consumes it.',
        delivery=dict(public='source, mathematics, protocol, original receipts and aggregate only',
            private='per-state actions/risk/support and full audit archive retained on ROG',
            library_quota_blocked=True,no_new_Library_upload_planned=True))
    result = write('PROTOCOL_DRAFT_V2.json', protocol)
    receipt = dict(scope='metadata/source preparation only; AST+compile without executing modules',
        protocol=result,sources=sources,metadata_origins=origins,
        input_metadata_bytes=sum(x['bytes'] for x in metadata.values()),
        actual_payloads_opened=0,actual_BFS=0,synthetic_qualification_executions=0,
        model_DP_LP_or_gradient_calls=0)
    write('PREPARATION_RECEIPT_V2.json', receipt)
    print(json.dumps(dict(protocol=result,source_files=len(sources),source_bytes=sum(x['bytes'] for x in sources.values()),
        metadata_files=len(metadata),metadata_bytes=receipt['input_metadata_bytes'],actual_payload_reads=0)))


if __name__ == '__main__':
    main()
