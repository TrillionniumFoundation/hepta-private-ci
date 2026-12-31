"""Read-only comparison of existing local receipts; no numerical model calls."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json
ROOT=Path('/tmp/pft-debb7f791085')
AN=ROOT/'analysis'
A=ROOT/'hcsn_local_v2/pft971240_hcsn_async_cells_v1/result'
paths={'async_public':A/'HCSN_PUBLIC_RESULTS.json','async_bundle':A/'BUNDLE_EXECUTION.json','async_trajectory':A/'CORE_TRAJECTORY.json',
 'q_cost':AN/'q_binary_recheck/result/OPERATOR_COST.json','q_result':AN/'q_binary_recheck/result/BINARY_Q_RESULT.json',
 'structured_result':AN/'structured_inverse/result/STRUCTURED_RESULT.json','structured_cost':AN/'structured_inverse/result/OPERATOR_COST.json',
 'sync_result':AN/'synchronous_inverse/result/SYNC_RESULT.json','sync_cost':AN/'synchronous_inverse/result/OPERATOR_COST.json'}
d={k:json.loads(p.read_text())for k,p in paths.items()}
def f(p):return F(*map(int,p))
qcpu=d['q_cost']['child_cpu_total_seconds'];qwall=d['q_cost']['wall_seconds']
async_cost=d['async_bundle']['process']
rows=[{'method':'asynchronous_local_recheck','strict_point_calls':d['async_public']['core_counts']['observations_completed'],
       'coordinate_events':d['async_public']['core_counts']['events_committed'],
       'posterior':d['async_public']['final_bounds']['posterior_root_distance_upper'],
       'child_cpu_seconds':async_cost['whole_child_tree_cpu_seconds'],'child_wall_seconds':async_cost['whole_child_tree_wall_seconds'],
       'peak_rss_kib':async_cost['waited_process_peak_rss_kib'],'parent_cpu_seconds':d['async_bundle']['operator_cost_before_receipt_write']['self_cpu_seconds'],
       'point_scope':'includes one center admission, 26 coordinate updates and two diagnostics'},
      {'method':'synchronous_fixed_A','strict_point_calls':d['sync_result']['strict_point_returns'],
       'full_vector_updates':d['sync_result']['updates_completed'],'posterior':d['sync_result']['final_root_distance_upper'],
       'child_cpu_seconds':d['sync_cost']['child_cpu_total_seconds'],'child_wall_seconds':d['sync_cost']['wall_seconds'],
       'peak_rss_kib':d['sync_cost']['child_peak_rss_kib'],'parent_cpu_seconds':d['sync_cost']['parent_cpu_seconds_before_receipt'],
       'point_scope':'two strict update/validation calls; center reused from separately charged q setup'},
      {'method':'structured_candidate','strict_point_calls':d['structured_result']['new_strict_point_returns'],
       'scalar_cdf_calls':d['structured_result']['counts']['scalar_cdf'],'posterior':d['structured_result']['final_gate']['root_distance_upper'],
       'child_cpu_seconds':d['structured_cost']['child_cpu_total_seconds'],'child_wall_seconds':d['structured_cost']['wall_seconds'],
       'peak_rss_kib':d['structured_cost']['child_peak_rss_kib'],'parent_cpu_seconds':d['structured_cost']['parent_cpu_seconds_before_receipt'],
       'point_scope':'one final strict call plus separately counted high-precision scalar candidate work; center reused'}]
for row in rows:
 row['posterior_decimal_diagnostic']=float(f(row['posterior']))
 row['q_plus_method_measured_child_cpu_sum']=qcpu+row['child_cpu_seconds']
 row['q_plus_method_measured_child_wall_sum']=qwall+row['child_wall_seconds']
points={'asynchronous_local_recheck':list(map(f,d['async_trajectory']['final_state'])),
 'synchronous_fixed_A':list(map(f,d['sync_result']['final_state'])),
 'structured_candidate':list(map(f,d['structured_result']['candidate']['stored_grid_point']))}
post={row['method']:f(row['posterior'])for row in rows}
pairs=[]
names=list(points)
for i,n in enumerate(names):
 for other in names[i+1:]:
  distance=max(abs(x-y)for x,y in zip(points[n],points[other]));limit=post[n]+post[other]
  assert distance<=limit
  pairs.append({'methods':[n,other],'exact_stored_distance':[str(distance.numerator),str(distance.denominator)],
    'stored_distance_decimal':float(distance),'sum_posterior_bounds_decimal':float(limit),'within_sum_of_root_bounds':True})
ratio=rows[2]['child_cpu_seconds']/rows[1]['child_cpu_seconds']
out={'schema':'hepta.hcsn.local-matched-comparison.v1','scope':'One local run per method, no statistical speed guarantee or LLM/distributed training claim.',
 'same_target':'clean_d2','same_radius':'1e-5','same_grid_bits':48,'same_q':['3','10'],'same_root_tolerance':['1','10000000000'],
 'q_setup':{'child_cpu_seconds':qcpu,'child_wall_seconds':qwall,'peak_rss_kib':d['q_cost']['child_peak_rss_kib'],
  'parent_cpu_seconds':d['q_cost']['parent_cpu_seconds_before_receipt'],'scope':'shared once; separate new original-binary proof execution'},
 'methods':rows,'endpoint_pairwise_consistency':pairs,
 'structured_to_sync_cpu_ratio_single_observation':ratio,
 'key_conclusion':'Structured candidate halves new strict point calls but is slower than fixed-A synchronous solve in this single local run.',
 'joint_research_child_cpu_sum_q_once':qcpu+sum(row['child_cpu_seconds']for row in rows),
 'joint_research_parent_cpu_sum':d['q_cost']['parent_cpu_seconds_before_receipt']+sum(row['parent_cpu_seconds']for row in rows),
 'cost_scope_exclusions':['qualification','preparation','proof derivation','code review','literature search','repository operations','unmeasured surrounding work'],
 'cross_hardware_cloud_speed_ratio_computed':False,'new_graph_evaluations':0,
 'source_identities':{k:{'path':str(p),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}for k,p in paths.items()}}
(AN/'local_method_comparison.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({'methods':[{k:r[k]for k in ('method','strict_point_calls','child_cpu_seconds','child_wall_seconds','posterior_decimal_diagnostic','q_plus_method_measured_child_cpu_sum')}for r in rows],
 'structured_to_sync_cpu_ratio':ratio,'joint_child_cpu_q_once':out['joint_research_child_cpu_sum_q_once'],'endpoint_consistency':all(x['within_sum_of_root_bounds']for x in pairs)},indent=2))
