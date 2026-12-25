"""Bounded saved-byte diagnosis. No matrix application, scoring or optimization."""
import os,sys,time,signal,resource
from pathlib import Path
import json,hashlib,gzip,struct
from fractions import Fraction as F
START=time.monotonic_ns();CPU=time.process_time_ns()
resource.setrlimit(resource.RLIMIT_CPU,(5,5))
resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,256*1024*1024))
resource.setrlimit(resource.RLIMIT_FSIZE,(1024*1024,1024*1024))
resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
def timeout(sig,frame):raise TimeoutError('SAVED_DIAGNOSIS_10_SECOND_LIMIT')
signal.signal(signal.SIGALRM,timeout);signal.alarm(10)
ROOT=Path.home()/'.local/state/hepta-research/wsp0b80-simplex-readout-v1'
OUT=ROOT/'output';DEST=ROOT/'saved_diagnosis_v1'
sha=lambda b:hashlib.sha256(b).hexdigest()
manifest_raw=(OUT/'OUTPUT_MANIFEST.json').read_bytes()
assert sha(manifest_raw)=='b8994454f3fe2454605dd7f5e2620e9916270a984986300c39491941511c2ed0'
manifest=json.loads(manifest_raw);records={r['path']:r for r in manifest['files']}
cache={}
for name,record in records.items():
 p=(OUT/name).resolve(strict=True);assert p.is_relative_to(OUT.resolve())
 b=p.read_bytes();assert len(b)==record['bytes'] and sha(b)==record['sha256'];cache[name]=b
assert len(cache)==33 and sum(map(len,cache.values()))==803052
def jr(name):return json.loads(cache[name])
def jl(name):return [json.loads(x) for x in gzip.decompress(cache[name]).splitlines()]
result=jr('RESULT.json');gap=jr('EXACT_GAP.json')
protocol=json.loads((ROOT/'PROTOCOL_FROZEN.json').read_bytes())
assert sha((ROOT/'PROTOCOL_FROZEN.json').read_bytes())=='296ad2188dcd3b3dadca3a9f32550ff05495f71954d9b4841cccf22013652fe6'
indices=[]
for key in ('train_index','audit_index'):
 item=protocol['inputs'][key];b=(ROOT/item['path']).read_bytes()
 assert len(b)==item['bytes'] and sha(b)==item['sha256'];indices+=json.loads(b)
rows=jl('ROW_METRICS.jsonl.gz')
assert len(rows)==len(indices)==512 and [r['row'] for r in rows]==list(range(512))
for row,index in zip(rows,indices):
 assert row['row_id']==index['row_id'] and row['target']==index['target_class']
variants=['analytic_F64','analytic_grid','gradient_F64','gradient_grid']
grid_names=['analytic_block','projected_gradient']
gw={k:cache[k+'.matrix.F32.words'] for k in grid_names}
gv={k:struct.unpack('<49f',v) for k,v in gw.items()}
fw={k:cache[k+'.T_f64le'] for k in grid_names}
fv={k:struct.unpack('<49d',v) for k,v in fw.items()}
for k in grid_names:
 assert gap[k]['stored_matrix_binding']['F32_words_sha256']==sha(gw[k])
 assert gap[k]['stored_matrix_binding']['artifact_sha256']==sha(cache[k+'.matrix.safetensors'])
exact={k:jl(k+'.exact_q.jsonl.gz') for k in ('analytic_grid','gradient_grid')}
assert all(len(v)==512 and [r['row'] for r in v]==list(range(512)) for v in exact.values())
groups={'train32':range(32),'exposed480':range(32,512)}
counts={g:[sum(rows[i]['target']==k for i in ids) for k in range(7)] for g,ids in groups.items()}
assert counts['train32']==[0,5,8,9,5,4,1]
pred={}
for group,ids in groups.items():
 pred[group]={}
 for a,b in [('analytic_F64','gradient_F64'),('analytic_F64','analytic_grid'),('gradient_F64','gradient_grid'),('analytic_grid','gradient_grid')]:
  pred[group][a+'_vs_'+b]=[i for i in ids if rows[i]['models'][a]['prediction']!=rows[i]['models'][b]['prediction']]
 for name in exact:
  pred[group][name+'_exact_vs_published']=[i for i in ids if exact[name][i]['prediction']!=rows[i]['models'][name]['prediction']]
infinite={}
for name in variants:
 items=[]
 for i,r in enumerate(rows):
  if not r['models'][name]['nll_infinite']:continue
  y=r['target'];word=cache[name+'.normalized_q.f64le'][i*56+8*y:i*56+8*y+8]
  assert struct.unpack('<d',word)[0]==0
  items.append({'row':i,'group':r['group'],'target':y,'row_id':r['row_id'],'input_id':indices[i]['input_id'],
                'saved_target_probability_F64_hex':word.hex(),
                'saved_exact_target_probability':exact[name][i]['q'][y] if name in exact else None})
 infinite[name]=items
prefix={}
for name in grid_names:
 values=jl(name+'.prefixes.jsonl.gz')
 assert len(values)==1025 and [v['iteration'] for v in values]==list(range(1025))
 assert all(v['arm']==name for v in values)
 prefix[name]=[{'iteration':v['iteration'],'objective':v['objective']['rounded_coefficient_objective'],
  'cpu_ns_from_arm_start':v['global_prefix']['cpu_ns_since_guard']-v['arm_start']['cpu_ns_since_guard'],
  'wall_ns_from_arm_start':v['global_prefix']['guarded_wall_ns']-v['arm_start']['guarded_wall_ns']}
  for v in values if v['iteration'] in (0,16,64,256,1024)]
ph={v['phase']:v for v in result['phases']};cost={}
for name,before,after in [('analytic_block','shared_F64_statistics_complete','analytic_1024_complete'),('projected_gradient','analytic_1024_complete','gradient_1024_complete')]:
 cost[name]={'CPU_ns_including_final_file_fsync':ph[after]['cpu_ns_since_guard']-ph[before]['cpu_ns_since_guard'],
             'wall_ns_including_final_file_fsync':ph[after]['guarded_wall_ns']-ph[before]['guarded_wall_ns']}
quality=result['F64_normalized_output_quality']
diff=max(abs(F(a)-F(b)) for a,b in zip(fv['analytic_block'],fv['projected_gradient']))
out={'schema':'hepta.simplex.saved-output-diagnosis.v1',
 'scope':'saved-byte comparisons and class-count summaries only; no new readout applications, loss scoring, gradient or optimizer',
 'source_sha256':sha(Path(__file__).read_bytes()),'output_manifest_sha256':sha(manifest_raw),
 'label_counts':counts,
 'label_frequencies_exact':{g:[str(F(n,len(groups[g]))) for n in values] for g,values in counts.items()},
 'both_grid_parameter_files_byte_identical':gw['analytic_block']==gw['projected_gradient'],
 'both_grid_safetensors_byte_identical':cache['analytic_block.matrix.safetensors']==cache['projected_gradient.matrix.safetensors'],
 'grid_matrix_word_sha256':{k:sha(v) for k,v in gw.items()},
 'grid_matrix_artifact_sha256':{k:sha(cache[k+'.matrix.safetensors']) for k in grid_names},
 'F64_parameter_word_difference_count':sum(fw['analytic_block'][8*i:8*i+8]!=fw['projected_gradient'][8*i:8*i+8] for i in range(49)),
 'F64_parameter_max_abs_difference_exact':str(diff),'F64_parameter_max_abs_difference_display':float(diff),
 'grid_row0_all_zero':{k:all(x==0 for x in v[:7]) for k,v in gv.items()},
 'F64_row0_all_zero':{k:all(x==0 for x in v[:7]) for k,v in fv.items()},
 'grid_row0_F32_words_hex':{k:v[:28].hex() for k,v in gw.items()},
 'infinite_NLL_rows':infinite,'prediction_difference_rows':pred,
 'all_512_exact_predictions_equal_published':all(not pred[g][k+'_exact_vs_published'] for g in groups for k in exact),
 'all_infinite_NLL_rows_target_class0':all(x['target']==0 for items in infinite.values() for x in items),
 'saved_metrics':quality,'prior_control':result['prior_control'],
 'grid_minus_prior_saved_Brier':{g:quality['analytic_grid'][g]['mean_brier']-quality['prior_new_F64_control'][g]['mean_brier'] for g in groups},
 'grid_minus_prior_hits':{g:quality['analytic_grid'][g]['hits']-quality['prior_new_F64_control'][g]['hits'] for g in groups},
 'gap_decimal_display_only':{k:{f:float(F(v[f])) for f in ('objective_exact','FW_gap_exact','global_optimum_lower_bound_exact','global_optimum_upper_bound_exact','saved_coefficient_minus_original_row_objective_exact')} for k,v in gap.items()},
 'repair_difference_decimal_display_only':{k:{f:float(F(v['unrepaired_F64_comparison'][f])) for f in ('repaired_minus_unrepaired_original_objective_exact','repaired_minus_unrepaired_saved_coefficient_objective_exact','repair_parameter_squared_distance_exact')} for k,v in gap.items()},
 'prefix_selected_summaries':prefix,'arm_cost_from_saved_phase_snapshots':cost,
 'all33_original_output_files_verified':True,'new_model_fit_readout_score_gradient_or_native_calls':0,
 'CPU_ns':time.process_time_ns()-CPU,'wall_ns':time.monotonic_ns()-START}
raw=(json.dumps(out,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
with (DEST/'SAVED_RESULT_ANALYSIS.json').open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
terminal={'status':'COMPLETED_SAVED_OUTPUT_DIAGNOSIS','result_bytes':len(raw),'result_sha256':sha(raw),
 'source_sha256':out['source_sha256'],'label_counts':counts,
 'both_grid_parameter_files_byte_identical':out['both_grid_parameter_files_byte_identical'],
 'grid_row0_all_zero':out['grid_row0_all_zero'],'F64_row0_all_zero':out['F64_row0_all_zero'],
 'all_512_exact_predictions_equal_published':out['all_512_exact_predictions_equal_published'],
 'all_infinite_NLL_rows_target_class0':out['all_infinite_NLL_rows_target_class0'],
 'infinite_NLL_count_per_variant':{k:len(v) for k,v in infinite.items()},
 'new_model_fit_readout_score_gradient_or_native_calls':0,'CPU_ns':time.process_time_ns()-CPU,'wall_ns':time.monotonic_ns()-START}
print(json.dumps(terminal,sort_keys=True),flush=True);signal.alarm(0)
