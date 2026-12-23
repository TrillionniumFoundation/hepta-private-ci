"""Bind passed independent audits to original retained training artifacts."""
from fractions import Fraction as F
import math
import struct

from comparison_inputs import (ARMS, BANK_IDENTITY, BANK_SHA, READER_SHA, canonical,
                               digest, need, parse, runtime_binding, sha)

PREFIXES = ('train_initial','round_01/actual','round_02/actual','round_03/actual',
            'round_04/actual','eval_initial','eval_final')
METRICS = {'G','fee','reward','depth','text_invalid','text_empty','text_bytes'}


def pair(value):
    return [str(value.numerator),str(value.denominator)]


def rational(value):
    need(type(value) is list and len(value)==2 and all(type(v) is str and len(v)<=4096 for v in value),
         'Canonical bounded original rational pair')
    result=F(int(value[0]),int(value[1]))
    need(pair(result)==value,'Reduced exact rational words')
    return result


def endpoints(record):
    need(type(record) is dict and set(record)=={'lower','upper'},'Original interval endpoints')
    result={}
    for side,value in record.items():
        need(type(value) is dict and set(value)=={'numerator','denominator'},'Original rational endpoint shape')
        result[side]=rational([value['numerator'],value['denominator']])
    need(-1<=result['lower']<=result['upper']<=1,'Ordered bounded original CE interval')
    return result


def passed_audit(inputs, item, reader_files, mode, arm):
    audit=inputs.json(item,4*1024**2)
    need(audit['schema']=='natural-phase-independent-complete-artifact-audit-v1'
         and audit['passed'] is True and audit['source_manifest_sha256']==READER_SHA
         and audit['reader_sources']==reader_files and audit['actual_model_training_or_reexecution'] is False
         and audit['original_bytes_modified'] is False and audit['private_originals_and_audit'] is True,
         'Original successful immutable independent audit from the frozen eleven-module reader')
    need(audit['schedule']['mode']==mode and audit['schedule']['arm']==arm,
         'Exact independently audited request mode and architecture arm')
    execution=audit['execution_record_binding']
    need(execution['passed'] is True and execution['whole_bank_files']==295
         and execution['whole_bank_identity_sha256']==BANK_IDENTITY,
         'The original full bank identity is common and independently audited')
    return audit


def collect_batch(bundle, saved, prefix, arm):
    need(saved['prefix']==prefix and saved['passed'] is True and saved['trees']==8
         and saved['atom_count']==584 and saved['total_count']==8192,
         'Complete previously audited eight-context batch')
    indices=list(range(8)) if prefix.startswith('eval_') else list(range(8,16))
    need(saved['context_indices']==indices and len(saved['tree_json_identities'])==8,
         'Fixed original train/eval context indices without subsampling')
    identities, cohort, atoms = [], [], []
    depth=[F(0),F(0),F(0)]
    sums={name:F(0) for name in METRICS}
    modal=[F(0)]*4
    for position,index in enumerate(indices):
        raw=bundle.read(prefix+'/tree_%02d.json'%position,131072)
        identity=dict(bytes=len(raw),sha256=sha(raw))
        need(identity==saved['tree_json_identities'][position],'Exact original audited tree byte identity')
        tree=parse(raw)
        need(tree['context_index']==index and len(tree['leaves'])==73
             and len(tree['target_sha256'])==4 and all(digest(v) for v in tree['target_sha256']),
             'Complete original per-context target identities and leaves')
        cohort.append(dict(index=index,target_sha256=list(tree['target_sha256'])))
        identities.append(identity)
        need(sum(v['count'] for v in tree['leaves'])==1024,'Every original context retains its full probability mass')
        for leaf in tree['leaves']:
            count,level=leaf['count'],leaf['depth']
            need(type(count) is int and count>0 and type(level) is int and level in (0,1,2),
                 'Positive terminal mass and original depth budget')
            weight=F(count,8192)
            depth[level]+=weight
            qualities=[rational(tree['payloads'][p]['quality']) for p in leaf['payload_ids']]
            text=tree['payloads'][leaf['payload_ids'][0]]
            values=dict(G=rational(leaf['quality']),fee=rational(leaf['fee']),
                reward=rational(leaf['reward']),depth=F(level),text_invalid=F(not text['decoded_valid']),
                text_empty=F(text['decoded_valid'] and text['bytes']==0),text_bytes=F(text['bytes']))
            for name,value in values.items():
                sums[name]+=weight*value
            for mode in range(4):
                modal[mode]+=weight*qualities[mode]
            atoms.append(dict(count=count,reward_q32_raw=leaf['reward_q32_raw'],
                              continuation_f64_bits='0000000000000000'))
    need(sum(depth)==1 and sums['G']-sums['fee']==sums['reward']
         and sums['depth']==depth[1]+2*depth[2], 'Exact depth law and expected reward decomposition')
    summary_raw=bundle.read(prefix+'/summary.json',16384)
    summary=parse(summary_raw)
    means={name:pair(value) for name,value in sums.items()}
    quality=[pair(value) for value in modal]
    need(sha(summary_raw)==saved['summary_sha256'] and summary['exact_expectations']==means
         and saved['exact_expectations']==means and summary['exact_modal_quality']==quality
         and saved['exact_modal_quality']==quality,'Original and audited summary moments from all original leaves')
    input_raw=bundle.read(prefix+'/interval_input.json',192*1024)
    wanted=dict(eta_f64_bits='3ff0000000000000',atoms=atoms)
    need(sha(input_raw)==saved['interval_input_sha256'] and parse(input_raw)==wanted,
         'Same complete finite law used in the original audited CE')
    interval_raw=bundle.read(prefix+'/interval.json',65536)
    interval=parse(interval_raw)
    need(sha(interval_raw)==saved['interval_record_sha256']
         and interval['input_sha256']==sha(input_raw),'Original CE interval and exact law identities')
    enclosed=endpoints(interval['ce_interval'])
    need({side:pair(value) for side,value in enclosed.items()}==saved['original_endpoints'],
         'Original unchanged CE endpoints match the passed independent audit')
    calls=dict(initial=8,head=608,policy=72,advance=64,phase_rows=0 if arm=='plain' else 8)
    need(summary['calls']==saved['recorded_calls']==calls
         and summary['wall_seconds']==saved['recorded_wall_seconds'],'Same original call/time observations')
    return dict(prefix=prefix,context_indices=indices,cohort=cohort,tree_identities=identities,
        original_CE={side:pair(value) for side,value in enclosed.items()},exact_expectations=means,
        exact_modal_quality=quality,terminal_depth_probabilities=[pair(v) for v in depth],
        root_STOP_probability=pair(depth[0]),refine_then_STOP_probability=pair(depth[1]),
        any_STOP_probability=pair(depth[0]+depth[1]),recorded_wall_seconds=summary['wall_seconds'],
        recorded_calls=calls,interval_record_sha256=sha(interval_raw),interval_input_sha256=sha(input_raw))


def nonnegative(value):
    need(type(value) in (int,float) and math.isfinite(value) and value>=0,'Finite nonnegative recorded cost')
    return value


def costs(bundle, report, batches, arm, primitive_work):
    stages=[]
    surrogate={name:0 for name in ('initial','head','policy','advance','phase_rows')}
    for number in range(1,5):
        meta=bundle.json('gradients/round_%02d.layout.json'%number,32768)
        proposal=bundle.json('round_%02d/proposal.json'%number,32768)
        need(all(proposal.get(name)==value for name,value in meta.items()),'Unchanged full gradient/proposal timing metadata')
        need(meta['calls']==dict(initial=8,head=608,policy=72,advance=64,phase_rows=0 if arm=='plain' else 8),
             'Original full soft-tree call observations')
        for key in surrogate:
            surrogate[key]+=meta['calls'][key]
        stages.append(dict(round=number,gradient_seconds=nonnegative(meta['gradient_seconds']),
            projection_and_checkpoint_seconds=nonnegative(proposal['projection_and_checkpoint_seconds'])))
    actual={name:sum(batch['recorded_calls'][name] for batch in batches.values()) for name in surrogate}
    need(type(report['RSS_high_water_bytes']) is int and report['RSS_high_water_bytes']>=0
         and report['original_fee_excludes_additional_phase_compute'] is True,'Original memory and fee scope')
    def forward_work(rows):
        return {name:rows*value for name,value in primitive_work.items()}
    return dict(recorded_whole_scientific_seconds=nonnegative(report['whole_scientific_seconds']),
        recorded_CPU_seconds=nonnegative(report['CPU_seconds']),recorded_RSS_high_water_bytes=report['RSS_high_water_bytes'],
        recorded_initialization_seconds=nonnegative(report['initialization_seconds']),round_stage_times=stages,
        actual_batch_wall_seconds={prefix:nonnegative(value['recorded_wall_seconds']) for prefix,value in batches.items()},
        actual_tree_recorded_calls=actual,soft_training_recorded_calls=surrogate,
        source_implied_phase_forward_work_actual=forward_work(actual['phase_rows']),
        source_implied_phase_forward_work_soft=forward_work(surrogate['phase_rows']),
        phase_VJP_operations_independently_counted=False,original_fee_excludes_additional_phase_compute=True,
        whole_scientific_clock_scope='generated ENTRY.py STARTED before source decoding/import/admission through after-science identity postcheck; excludes final scientific archive packaging and provider collection',
        CPU_clock_scope='process cumulative RUSAGE_SELF user plus system; no entry baseline subtracted, so process/bootstrap CPU before ENTRY.py STARTED is included',
        stage_clock_scope='original clocks include their recorded tensor/codec/scoring/serialization/storage work; not isolated kernel timings',
        source_operation_counts_are_measured_wall_time=False)


def word_changes(left, right):
    need(type(left) is bytes and type(right) is bytes and len(left)==len(right)
         and len(left)%4==0,'Equal complete F32 word layouts')
    return sum(a!=b for a,b in zip(struct.iter_unpack('<I',left),struct.iter_unpack('<I',right)))


def bind_pilot(inputs, item, freeze, reader_files):
    expected=freeze['pilot']
    need(item['sha256']==expected['audit_sha256'],'Exactly the predeclared original pilot audit')
    audit=passed_audit(inputs,item,reader_files,'pilot','phase_trainable')
    initial=audit['schedule']['initialization']
    need(audit['original_archive_sha256']==expected['artifact_sha256']
         and initial['initial_sha256']==expected['initial_phase_sha256']
         and initial['initial_base_sha256']==expected['initial_base_sha256'],
         'Original completed train-only pilot supplies both initialization seals')
    return dict(audit_sha256=item['sha256'],artifact_sha256=expected['artifact_sha256'],
        initial_phase_sha256=initial['initial_sha256'],initial_base_sha256=initial['initial_base_sha256'],
        pilot_archive_reaudited_by_comparison=False)


def collect_arm(inputs, original, freeze, reader_files, arm, primitive_work):
    # The main entry verifies every frozen reader source before these imports.
    from audit_bundle import Bundle, verify_source_binding
    from audit_execution import verify_execution
    from audit_state import verify_checkpoint
    plan=freeze['arms'][arm]
    need(original['config']['sha256']==plan['config_sha256']
         and original['build_receipt']['sha256']==plan['build_receipt_sha256'],
         'No source/config/build changes after the prospective three-request freeze')
    audit=passed_audit(inputs,original['audit'],reader_files,'train',arm)
    need(audit['original_archive_sha256']==original['archive']['sha256']
         and audit['original_archive_bytes']==original['archive']['bytes'],
         'Exact complete artifact associated with this passed independent audit')
    config_raw=inputs.read(original['config'],65536)
    build_raw=inputs.read(original['build_receipt'],65536)
    path=inputs.path(original['archive'],98041856)
    bundle=Bundle(path,original['archive']['sha256'])
    try:
        report=bundle.complete_manifest()
        config,binding=verify_source_binding(bundle,config_raw,build_raw,plan['build_receipt_sha256'])
        execution=verify_execution(bundle,config,report,binding)
        need(config['mode']=='train' and config['arm']==arm
             and binding==audit['source_binding'] and execution==audit['execution_record_binding']
             and len(bundle.files)==audit['original_members'] and bundle.original_bytes==audit['original_member_bytes'],
             'Independent audit is bound to the same original source, bank, environment and complete artifact')
        values=dict(entry_sha256=binding['entry_sha256'],core_manifest_sha256=config['core_manifest_sha256'],
            private_input_manifest_sha256=config['input_manifest_sha256'],bank_transport_sha256=config['bank_input']['sha256'],
            qualified_environment_sha256=sha(canonical(config['environment'])),
            expected_initial_sha256=config['expected_initial_sha256'],expected_base_sha256=config['expected_base_sha256'])
        need(all(plan[name]==value for name,value in values.items()),'Every request source/input/environment/initial seal matches its pre-dispatch plan')
        runtime=runtime_binding(inputs,original,plan,freeze['declaration']['recorded_utc'],report['resources']['native_identity'])
        schedule=audit['schedule']
        need(len(schedule['batches'])==7 and tuple(row['prefix'] for row in schedule['batches'])==PREFIXES
             and len(schedule['checkpoints'])==5 and len(schedule['gradients'])==4
             and len(schedule['decisions'])==4,'Exactly the frozen four-round complete schedule')
        batches={prefix:collect_batch(bundle,saved,prefix,arm) for prefix,saved in zip(PREFIXES,schedule['batches'])}
        for prefix,checked in zip(('initial','proposal_01','proposal_02','proposal_03','proposal_04'),schedule['checkpoints']):
            item=bundle.files['checkpoints/'+prefix+'.f32le']
            need(item['sha256']==checked['whole_sha256'] and item['bytes']==checked['bytes'],
                 'Every stored initial/proposed checkpoint identity agrees with the complete audit')
        initial=bundle.read('checkpoints/initial.f32le')
        layout=bundle.json('checkpoints/initial.layout.json',16384)
        checked=verify_checkpoint(initial,layout,arm)
        need(checked==schedule['checkpoints'][0] and checked['whole_sha256']==plan['expected_initial_sha256']
             and checked['base_sha256']==plan['expected_base_sha256'],'Complete actual initial words match the pilot and audit')
        final_item=report['final_checkpoint']
        allowed={'checkpoints/'+name+'.f32le' for name in ('initial','proposal_01','proposal_02','proposal_03','proposal_04')}
        need(final_item['name'] in allowed and final_item==bundle.files[final_item['name']]
             and final_item['sha256']==schedule['final_checkpoint_sha256'],
             'Final checkpoint is exactly the independently audited retained endpoint')
        final=bundle.read(final_item['name'])
        changes=dict(base=word_changes(initial[:4*827123],final[:4*827123]),
                     phase=word_changes(initial[4*827123:],final[4*827123:]))
        need(arm!='phase_fixed' or changes['phase']==0,'Fixed phase parameters retain all original words')
        need(type(schedule['accepted_rounds']) is int and 0<=schedule['accepted_rounds']<=4
             and report['updates_committed']==schedule['accepted_rounds'], 'Original accepted-round count')
        rounds=[]
        for number,saved in enumerate(schedule['decisions'],1):
            decision=bundle.json('round_%02d/decision.json'%number,16384)
            need(decision==report['rounds'][number-1] and decision['committed']==saved['strictly_accepted']
                 and decision['retained_checkpoint_sha256']==saved['retained_checkpoint_sha256'],
                 'All accepted and rejected original decisions remain unchanged')
            rounds.append(dict(round=number,committed=decision['committed'],gate=decision['gate'],
                               retained_checkpoint_sha256=decision['retained_checkpoint_sha256']))
        cost=costs(bundle,report,batches,arm,primitive_work)
        cost.update(original_archive_bytes=original['archive']['bytes'],retained_original_member_bytes=bundle.original_bytes,
                    retained_original_members=len(bundle.files))
        bundle.close_checked()
        inputs.mark_archive_checked(original['archive'])
        return dict(arm=arm,audit_sha256=original['audit']['sha256'],archive_sha256=original['archive']['sha256'],
            request_binding=runtime,source_binding=binding,qualified_environment=execution['qualified_environment'],
            batches=batches,initial_checkpoint=dict(sha256=checked['whole_sha256'],base_sha256=checked['base_sha256'],
                bytes=len(initial),parameters=checked['parameters'],active_parameters=checked['active_parameters']),
            final_checkpoint_sha256=final_item['sha256'],initial_to_final_changed_F32_word_counts=changes,
            signed_zero_bit_changes_count_as_word_changes=True,accepted_rounds=schedule['accepted_rounds'],
            original_rounds=rounds,cost=cost), (initial,layout)
    except BaseException:
        bundle.close()
        raise
