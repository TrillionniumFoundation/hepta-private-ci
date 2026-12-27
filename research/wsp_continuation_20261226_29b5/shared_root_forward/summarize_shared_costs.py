"""Read saved receipts only; zero new model, world or endpoint evaluations."""
import json,sys,hashlib,time
from pathlib import Path
b=Path(sys.argv[1]);out=Path(sys.argv[2]);cpu=time.process_time()
names=['qualification_v1/RESULT.public.json','qualification_process_v1/PROCESS_COST.public.json','full_saved_v1/RESULT.public.json','full_saved_process_v1/PROCESS_COST.public.json']
raw=[(b/n).read_bytes() for n in names];q,qp,f,fp=map(json.loads,raw)
assert q['completed'] and f['completed'] and qp['successful_complete_process'] and fp['successful_complete_process']
rows=[]
for name in ('b17','ball_direct','ball_adam','full_mlp_adam','all_four'):
 row={'workload':name}
 for mode in ('unshared','shared'):
  blocks=[x for x in q['benchmark_blocks'] if x['workload']==name and x['mode']==mode];assert len(blocks)==2
  row[mode]={'queries':sum(x['world_queries'] for x in blocks),'graph_CPU':sum(x['graph_function_timings_and_checks']['graph_CPU_ns'] for x in blocks)/1e9,'graph_wall':sum(x['graph_function_timings_and_checks']['graph_wall_ns'] for x in blocks)/1e9,'block_CPU_including_validation':sum(x['block_CPU_including_validation'] for x in blocks)}
 for metric in ('graph_CPU','graph_wall','block_CPU_including_validation'):row[metric+'_ratio_unshared_over_shared']=row['unshared'][metric]/row['shared'][metric]
 rows.append(row)
s=f['full_shared_source_counts'];func=sum(v for k,v in s.items() if k.endswith('_CPU_ns'))/1e9;graph=f['checks']['graph_CPU_ns']/1e9
r={'schema':'hepta.shared-root.measured-cost-display.v1','ABBA':rows,'full_component_counts':{k:v for k,v in s.items() if k.endswith('_source_bound')},'full_verified_outputs':f['checks']['full_output_pairs_exact'],'full_verified_F64_words':f['checks']['F64_word_pairs_exact'],'full_verified_G_tail_equalities':f['checks']['paired_G_tail_equalities'],'full_nested_CPU':{'function_bodies':func,'graph_including_bodies':graph,'graph_remainder':graph-func,'whole_worker':fp['worker_CPU_including_import_and_exit'],'whole_remainder':fp['worker_CPU_including_import_and_exit']-graph},'qualification_worker_CPU':qp['worker_CPU_including_import_and_exit'],'full_worker_CPU':fp['worker_CPU_including_import_and_exit'],'both_workers_CPU':qp['worker_CPU_including_import_and_exit']+fp['worker_CPU_including_import_and_exit'],'total_complete_prediction_outputs':sum(x['full_prediction_outputs'] for x in q['graph_counts'].values())+f['checks']['full_output_pairs_exact'],'actual_original_predict_calls_in_ABBA':q['graph_counts']['unshared']['full_prediction_outputs'],'new_Actor_calls_in_this_postprocessor':0,'new_worlds':0,'new_training':0,'new_quality_alpha':'0','nested_timings_must_not_be_added':True,'fixed_ABBA_not_general_hardware_speed_proof':True,'fine_CPU_attribution_may_be_quantized':True,'inputs':{n:{'bytes':len(x),'sha256':hashlib.sha256(x).hexdigest()} for n,x in zip(names,raw)},'postprocessing_CPU':time.process_time()-cpu}
out.write_text(json.dumps(r,sort_keys=True,indent=2)+'\n');print(json.dumps({'summary_bytes':out.stat().st_size,'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'nested':r['full_nested_CPU'],'two_worker_CPU':r['both_workers_CPU'],'total_outputs':r['total_complete_prediction_outputs']}))
