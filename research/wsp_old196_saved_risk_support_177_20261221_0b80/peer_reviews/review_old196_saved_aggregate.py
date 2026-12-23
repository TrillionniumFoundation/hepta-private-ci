"""Saved aggregate arithmetic/identity only; no target import, BFS or payload read."""
import hashlib,json
from pathlib import Path
B=Path('/workspace/scratch/0b80cd98f64f/old196_risk_support_audit_v1')
O=B.parent/'weight_space_literature_peer_reviews'
pins={}; checks=0
def load(n):
    raw=(B/n).read_bytes(); pins[n]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    return json.loads(raw)
def need(ok,label):
    global checks
    checks+=1
    if not ok: raise AssertionError(label)
def unwrap(x):
    return x.get('structuredContent') or json.loads(next(c['text'] for c in x['content'] if c['type']=='text'))
r=load('downloaded_output/RESULT.json'); s=load('downloaded_output/START.json')
q=load('downloaded_output/SYNTHETIC_QUALIFICATION.json'); a=load('downloaded_output/ARRAY_SCHEMA.json')
p=load('PROTOCOL_FROZEN.json')
hs=unwrap(load('execution/ORIGINAL_AUDIT_START.json'))
ht=unwrap(load('execution/ORIGINAL_AUDIT_STATUS_01.json'))
hl=unwrap(load('execution/ORIGINAL_AUDIT_LOG_READ_01.json'))
need(pins['downloaded_output/RESULT.json']['sha256']=='dfcdbf21027dc51019505b4399b7147978b2ff61e19a9d767de7a109352d2d55','fixed result')
need(s['protocol_sha256']==pins['PROTOCOL_FROZEN.json']['sha256'],'protocol')
need(s['sources']==p['sources'] and s['metadata_inputs']==p['metadata_inputs']==r['metadata_inputs'],'declarations')
for name,expected in p['sources'].items():
    raw=(B/'frozen_review_v2'/name).read_bytes(); got={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    pins['frozen_review_v2/'+name]=got; need(got==expected,'reviewed source '+name)
need(r['event']==s['event']==p['event']==hs['job']['idempotency_key'],'event')
job=hs['job']['id']; need(job=='1a29d12c076-d253-92e6'==ht['job_id']==hl['job_id'],'job')
need(hs['job']['host']=='rog' and hs['reused'] is False,'unique host launch')
need(ht['state']=='succeeded' and ht['exit_code']==0 and ht['cancelled'] is False and ht['timed_out'] is False,'exit')
for key in ('output_durable','output_complete','terminal_publication_confirmed'): need(ht[key] is True,key)
for name in ('stdout','stderr'):
    x=hl[name]; raw=bytes.fromhex(x['bytes_hex'])
    need(raw==x['text'].encode(),'hex/text')
    need(x['offset']==0 and x['eof'] is True and x['size']==x['next_offset']==len(raw),'complete log')
    need(ht['log_bytes'][name]['seen']==ht['log_bytes'][name]['stored']==len(raw),'stored log')
    need(ht['log_synced'][name] is True and ht['log_truncated'][name] is False and ht['log_errors'][name] is None,'log status')
need(hl['stderr']['size']==0,'stderr'); terminal=json.loads(bytes.fromhex(hl['stdout']['bytes_hex']))
need(terminal['event']==r['event'],'terminal')
need(q==r['synthetic_qualification'],'duplicated qualification')
need(q==dict(BFS_calls=32,actual_inputs_read=0,complete=True,fixtures=8,independent_path_witness_checks=17,model_DP_LP_or_RNG_calls=0,positive_row_fixtures=2,reference='enumerate all small acyclic paths; direct Fraction scalar expressions',rejected=8,scalar_pairs=25),'fixed toy counts')
need(s['initial_allowed_actual_input_files']==0,'pre-release qualification')
arms=r['arms']; need(arms==a['FLAGS']['arms'] and set(arms)==set(r['arm_statistics']),'arms')
need(set(r['split_statistics'])=={'iid','old','ood','train','validation'},'five splits')
sizes={}
for split,rows in r['split_statistics'].items():
    need(set(rows)==set(arms),'split arms'); first=rows[arms[0]]
    sizes[split]={k:first[k] for k in ('worlds','states')}
    for arm in arms: need(all(rows[arm][k]==first[k] for k in ('worlds','states')),'shared dimensions')
for arm in arms:
    total=r['arm_statistics'][arm]
    for field,value in total.items():
        need(type(value) is int and value>=0,'count type')
        need(sum(rows[arm][field] for rows in r['split_statistics'].values())==value,arm+' split sum '+field)
    for row in [total]+[rows[arm] for rows in r['split_statistics'].values()]:
        for scope,extent in (('all_state',row['states']),('parent_reachable',row['parent_reachable']),('candidate_reachable',row['candidate_reachable']),('first_bad',row['first_bad_support'])):
            na,pb,both,bad=(row[scope+x] for x in ('_negative_A','_positive_B','_both','_unsafe'))
            need(bad==na+pb-both,'union')
            need(0<=both<=min(na,pb) and max(na,pb)<=bad<=row[scope+'_changed']<=extent,'set bounds')
        need(row['first_bad_support']==row['first_bad_unsafe']==row['first_bad_changed'],'first bad')
        need(row['all_state_changed']==row['changed_actions'],'change alias')
        need(row['all_state_gate_worlds']<=row['candidate_support_gate_worlds']<=row['worlds'],'gate containment')
        need(row['worlds']-row['candidate_support_gate_worlds']<=row['first_bad_support']<=row['candidate_reachable_unsafe'],'bad world/node bounds')
        need(row['root_bad']<=row['first_bad_support'] and row['unsupported_rows']==0,'root/unsupported')
        need(row['formally_reachable']==row['states'],'formal coverage')
    z=r['sufficient_qualifications'][arm]
    need(z['all_state_joint_sufficient_gate']==(total['all_state_unsafe']==0),'all-state gate')
    need(z['candidate_support_joint_sufficient_gate']==(total['candidate_reachable_unsafe']==0),'candidate gate')
    need(z['own_uniform177_global_CVaR_and_mean_weak_nonregression_sufficient']==z['candidate_support_joint_sufficient_gate'],'conclusion')
    need(r['candidate_reachable_utility_rejections'][arm]['0']==total['candidate_reachable_negative_A'],'kappa0')
    for k,count in r['candidate_reachable_utility_rejections'][arm].items():
        need(0<=count<=total['candidate_reachable_changed'],'utility count')
        need(z['kappa_candidate_support_sufficient'][k]==(count==0),'utility gate')
    need(z['rejection_is_not_a_measured_return_or_CVaR_regression'] is True and z['per_world_CVaR_guarantee'] is False and z['strict_improvement_established'] is False and z['production_NDU'] is False,'scope flags')
need(sum(x['worlds'] for x in sizes.values())==r['counts']['worlds']==177,'world total')
need(sum(x['states'] for x in sizes.values())==r['counts']['states']==76984,'state total')
need(r['counts']['BFS_calls']==16*177==2832,'BFS count')
need(r['counts']['actual_input_files_read']==1785 and r['counts']['actual_input_bytes_read']==16522703,'input count')
need(r['tail_mass']=='1/20' and r['uniform_world_weight']=='1/177' and r['common_eta']==p['fixed_eta'],'pooled threshold')
for k in ('independent_law_reads','new_LP','new_argmax_decodes','new_gradient_steps','new_model_or_head_forwards','new_value_or_distribution_DP','new_weight_or_candidate_selections','new_worlds','probability_propagations'): need(r[k]==0,'zero declaration '+k)
need(r['complete'] is True and r['all_worlds_previously_exposed'] is True and r['production_NDU'] is False,'final scope')
summary=dict(scope=__doc__,checks=checks,complete=True,input_pins=pins,splits=sizes,arms={arm:{k:r['arm_statistics'][arm][k] for k in ('candidate_support_gate_worlds','candidate_reachable_unsafe','first_bad_support','root_bad','all_state_gate_worlds')} for arm in arms},original_job=job,original_post_fsync_terminal=terminal,not_recomputed=['individual state flags','support traversals','per-world arrays','probability/occupancy','returns/CVaR'])
(O/'OLD196_RISK_SUPPORT_SAVED_AGGREGATE_REVIEW.json').write_text(json.dumps(summary,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
print(json.dumps({k:summary[k] for k in ('checks','complete','splits','arms','original_job','original_post_fsync_terminal')},ensure_ascii=False))
