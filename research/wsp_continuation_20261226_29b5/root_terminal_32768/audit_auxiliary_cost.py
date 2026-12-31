"""Read existing complete-study receipts and stored model words; run no Actor.
Usage: script FINAL_REQUEST RESULT PROCESS_COST OUTPUT
"""
from fractions import Fraction as F
from pathlib import Path
import gzip,hashlib,json,struct,sys,time

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def wire(obj):return (json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def words(value):
    if isinstance(value,list):return b''.join(words(v) for v in value)
    return struct.pack('<d',value)
def main():
    cpu=time.process_time();req_path,result_path,process_path,out_path=map(Path,sys.argv[1:])
    req_raw=req_path.read_bytes();result_raw=result_path.read_bytes();proc_raw=process_path.read_bytes()
    req,r,process=map(json.loads,(req_raw,result_raw,proc_raw))
    assert r['completed'] and process['successful_complete_process'] and process['returncode']==0
    models={};identity={}
    for label,item in req['models'].items():
        raw=Path(item['path']).read_bytes();assert pin(raw)==item['identity'];obj=json.loads(gzip.decompress(raw));assert hashlib.sha256(wire(obj)).hexdigest()==item['canonical_sha256']
        models[label]=obj;identity[label]=pin(raw)
    parent=models['e6'];n=r['counts']['worlds_complete'];roots=r['counts']['root_submit_worlds'];rows=[]
    stats=json.loads((result_path.parent/'STATISTICS.public.json').read_bytes())
    coords={(x['law'],x['coordinate']):x for x in stats['coordinates']}
    baseline_encoder=words(parent['network']['w1'])+words(parent['network']['b1'])
    baseline_physics=wire({k:v for k,v in parent.items() if k!='network'})
    baseline_q=words(parent['network']['w2'][:3])+words(parent['network']['b2'][:3])
    for label in req['labels']:
        if label=='e6':continue
        obj=models[label];net=obj['network'];aux_ns=r['Actor_counts'][label+'_predict_CPU_ns'];aux=F(aux_ns,10**9);perworld=aux/n
        encode_same=(words(net['w1'])+words(net['b1'])==baseline_encoder)
        physical_same=wire({k:v for k,v in obj.items() if k!='network'})==baseline_physics
        q_same=words(net['w2'][:3])+words(net['b2'][:3])==baseline_q
        assert physical_same and r['Actor_counts'][label+'_predict_returns']==roots
        assert encode_same==(label!='full_mlp_adam') and q_same==(label!='full_mlp_adam')
        empirical={}
        for law in req['laws']:
            gain=F(coords[(law,label)]['empirical_mean'])
            empirical[law]={'gain_exact':str(gain),'utility_per_CPU_second_break_even':float(gain/perworld) if gain>0 else None,
               'break_even_exact':str(gain/perworld) if gain>0 else None,
               'nonnegative_price_possible_from_empirical_mean':gain>0}
        beta_applicable=next(q['conditional_model_quality_pass'] for q in stats['quality'] if q['proposal']==label)
        rows.append({'label':label,'whole_child_predict_CPU_seconds':float(aux),'complete_child_predict_returns':roots,
             'child_predict_CPU_per_OOD_world_exact':str(perworld),'child_predict_CPU_microseconds_per_OOD_world':float(perworld*10**6),
             'child_predict_CPU_microseconds_per_invoked_prediction':float(aux/roots*10**6),
             'child_predict_wall_seconds':r['Actor_counts'][label+'_predict_wall_ns']/1e9,
             'non_network_artifact_bytes_identical_to_parent':physical_same,'encoder_words_identical_to_parent':encode_same,
             'three_continuation_head_rows_identical_to_parent':q_same,
             'empirical_gain_break_even':empirical,
             'registered_beta_lower_applicable':beta_applicable,
             'conditional_beta_break_even_if_measured_cost_is_a_valid_upper_bound':float(F(1,10000)/perworld) if beta_applicable else None,
             'conditional_beta_break_even_exact':str(F(1,10000)/perworld) if beta_applicable else None,
             'this_is_not_a_population_compute_upper_bound':True})
    total=n+len(rows)*roots;assert total==sum(v for k,v in r['Actor_counts'].items() if k.endswith('_predict_returns'))
    out={'schema':'hepta.root-scope.auxiliary-cost-readback.v1','completed':True,'new_Actor_calls':0,'new_endpoints':0,'new_worlds':0,'new_entropy':0,
       'source_bound_call_count_not_hardware_BLAS_trace':True,
       'observed_n':n,'observed_root_SUBMIT_count':roots,'rows':rows,
       'count_only_shared_schedule':{'original_complete_represent_calls':total,'original_encoder_calls':total,'original_4x48_head_calls':total,
           'all_five_output_if_shared_represent_calls':n,'all_five_output_if_shared_encoder_calls':n+roots,
           'all_five_output_if_preserving_full_4x48_head_calls':total,'represent_calls_avoided':len(rows)*roots,'encoder_calls_avoided':3*roots,
           'one_child_unguarded_complete_calls':n+roots,'one_child_belief_shared_encoder_calls':n,'one_child_full_MLP_encoder_calls':n+roots,
           'new_shared_implementation_or_word_equivalence_qualification_performed':False,'runtime_speedup_predicted_from_counts':False},
       'control_cost_exclusions':['guard selection outside timed predict','read-only FENV/audit checks outside timed predict','data validation and shared serialization','deployment runtime scheduling','new shared-forward functional qualification'],
       'offline_research_costs':{'whole_worker_CPU_including_import_and_exit':process['worker_CPU_including_import_and_exit'],'whole_wall':process['wall_seconds'],
          'endpoint_CPU_seconds':sum(v for k,v in r['evaluation_counts'].items() if k.endswith('_CPU_ns'))/1e9,
          'statistics_CPU_seconds':r['counts']['statistics_CPU_ns']/1e9,'serialization_CPU_seconds':r['counts']['observation_serialization_CPU_ns']/1e9},
       'paired_IID_candidate_predict_cost_difference':'0 by frozen public scope; no candidate is called on declared IID support',
       'paired_IID_total_control_cost_proved_zero':False,
       'pooled_gain_and_auxiliary_predict_cost_half_OOD_so_ratio_unchanged':True,
       'no_registered_method_superiority_or_compute_adjusted_population_test':True,
       'sources':{'request':pin(req_raw),'worker':pin(result_raw),'process':pin(proc_raw),'models':identity},
       'postprocessing_CPU_seconds':time.process_time()-cpu}
    out_path.write_text(json.dumps(out,sort_keys=True,indent=2)+'\n');print(json.dumps({'identity':pin(out_path.read_bytes()),'CPU':out['postprocessing_CPU_seconds'],'rows':rows,'schedule':out['count_only_shared_schedule']}))
if __name__=='__main__':main()
