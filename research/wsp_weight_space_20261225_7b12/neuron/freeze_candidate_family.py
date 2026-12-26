"""Freeze the predeclared five model identities after complete44 selection."""
import collections,json,zipfile
from pathlib import Path
import io_tools as c

HERE=Path(__file__).resolve().parent
result_path=HERE/'matched_development_evaluation_v1/RESULT.json'
result=c.load(result_path);assert result['completed'] and result['all44_verified']
selection=c.load(HERE/'matched_development_evaluation_v1'/result['statistics']['file'],result['statistics'])
paths=[HERE.parent/'root/runs/adam_shard0_v3/SHARD_RESULT.zip',HERE.parent/'root/runs/adam_shard1_v4/SHARD_RESULT.zip']
records={};counts=collections.Counter();gates=collections.Counter();norms=[]
for path in paths:
    with zipfile.ZipFile(path) as archive:
        summary=json.loads(archive.read('SUMMARY.json'));assert summary['completed']
        for arm in summary['attempts']:
            raw=archive.read(arm['result']['file']);assert c.pin(raw)=={k:arm['result'][k] for k in ('bytes','sha256')}
            row=json.loads(raw);assert arm['id'] not in records
            records[arm['id']]=dict(target=row['target'],configuration=row['configuration'],gate=row['gate'],
                theta147=row['theta147'],actions=row['actions'],CPU_seconds=row['CPU_seconds'],wall_seconds=row['wall_seconds'])
            for k in ('real_Adam_updates','gradient_steps','neural_weight_gradient_evaluations','gradient_constraint_rows',
                      'affine_forward_constraint_rows','all_state_affine_scan_rows','full_safety_constraint_scans','actual_cached_full_head_rows'):
                counts[k]+=row[k]
            g=row['gate'];gates['passed']+=g['passed'];gates['within_radius']+=g['within_radius']
            gates['belief_unchanged']+=g['belief_bits_unchanged'];gates['affine_contract_passed']+=g['affine_contract_passed']
            gates['root_action_matches']+=g['actual_root_action']==g['desired_root_action']
            gates['both_law_zero_bad']+=not any(g['bad_counts'].values())
assert len(records)==44
models={n:HERE/'inputs'/(n+'.json.gz') for n in ('e6','target012','adam_old','r3')}
models['adam_matched']=HERE/'matched_development_evaluation_v1'/result['selected_model']['file']
family=dict(schema='hepta-neuron-confirm256-family-v1',completed=True,
    selection_result=dict(file=str(result_path),**c.pin(c.read(result_path))),
    models={n:dict(file=str(path),**c.pin(c.read(path))) for n,path in models.items()},
    selected_matched_Adam=result['selected'],matched_Adam_is_fallback_E6=result['selected']=='e6',
    target012_checkpoint_changed=False,new_confirmation_worlds_generated=0,
    history=c.pin(c.read(HERE/'history/KNOWN_UNION.sha256.bin')),history_unique=6224,
    statistical_family='retain all12 preregistered scalar labels even if matched_Adam equals E6; no posthoc alpha reduction',
    no_more_candidate_selection_for_this_confirmation=True,production_adoption=False)
family_receipt=c.save(HERE,'CANDIDATE_FAMILY_FREEZE.json',family)
report=dict(schema='hepta-adam44-complete-aggregate-v1',completed=True,arms=44,records=records,
    counts=dict(counts),gates=dict(gates),selected=result['selected'],family=family_receipt,
    full_Actor_PMF_evaluation=result,failed_arms_not_forwarded_to_full_PMF=True,
    comparison_scope='same labels/domain and known11-target subset; squared hinge differs from QP objective; no universal gradient impossibility or full-network training claim')
receipt=c.save(HERE,'MATCHED_ADAM44_AGGREGATE.json',report)
print(json.dumps(dict(family=family_receipt,aggregate=receipt,counts=dict(counts),gates=dict(gates))))
