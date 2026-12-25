"""Actual whole-E union admission, before any new exact DP."""
import json
from shared import need,pin
from shard_contract import fixed_shard

def scope(cfg,inputs,g,e):
    partition,shard=fixed_shard(cfg,g)
    need(g['scientific_result']['worlds']==64
         and e['scientific_result']['shard_id']==cfg['shard_id']
         and e['scientific_result']['world_indices']==shard['world_indices']
         and e['scientific_result']['worlds']==len(shard['world_indices'])
         and e['scientific_result']['law_states']==shard['law_states']
         and e['scientific_result']['world_partition_canonical_sha256']==cfg['world_partition_canonical_sha256'],
         'this exact qualified E slice of original G')
    raw=inputs.read('prior_E_union');final_raw=inputs.read('prior_E_union_completion')
    union,final=json.loads(raw),json.loads(final_raw);binding=cfg['E_union_binding']
    need(pin(raw)==binding['manifest'] and pin(final_raw)==binding['completion']
         and binding['authority_exit_code']==0 and binding['output_complete'] and binding['output_durable'],
         'actual whole-E union authority and complete bytes')
    need(union['schema']=='fresh64-complete-E-shard-union-v1' and union['complete']
         and not union['one_child_claimed'] and final['completed'] and final['result']==pin(raw)
         and union['partition_canonical_sha256']==cfg['world_partition_canonical_sha256']
         and union['actual_new_Actor_calls']==166194 and union['actual_new_extra_representation_calls']==110796
         and union['numerical_contract']==g['numerical_contract']==e['numerical_contract'],
         'all six E slices before V; no failed original E prefix')
    need(len(union['shards'])==6 and [x['shard_id'] for x in union['shards']]==list(range(6)),
         'six actual source/PID/receipt bindings')
    expected=[(w,l,m) for w in range(64) for l in ('own','independent') for m in ('e6','rn32','adam')]
    need([(x['world'],x['law'],x['model']) for x in union['frames_in_original_order']]==expected,
         'complete original world/law/model axis')
    row=union['shards'][cfg['shard_id']]['actual_upstream_and_artifacts']
    need(row['result']==cfg['upstream']['E']['result'] and row['finalization']==cfg['upstream']['E']['finalization'],
         'same E source belongs to whole actual union')
    verify_limits(cfg,partition)
    return partition,shard

def verify_limits(cfg,partition):
    limits=cfg['verification_global_caps'];sid=cfg['shard_id'];expected={}
    totals={'exact_basic_operations':4500000,'terminal_contributions':2000000,
            'forward_cost_mass_contributions':2000000,'created_state_cost_buckets':2000000}
    for key,total in totals.items():
        values=[total*s['law_states']//55398 for s in partition['shards']]
        for j in range(total-sum(values)):values[j]+=1
        need(limits[key]==values,'pre-outcome global cap allocation');expected[key]=values[sid]
    need(cfg['shard_verification_limits']==expected,'exact selected budget share')
