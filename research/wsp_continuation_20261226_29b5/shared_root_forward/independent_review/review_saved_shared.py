"""Read saved replay bytes and receipts only; import no execution component."""
import argparse,gzip,hashlib,json,time
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
LABELS=('b17','ball_direct','ball_adam','full_mlp_adam')
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def need(v,m):
 if not v:raise ValueError(m)
def read(p):return json.loads(p.read_bytes())
def outer_gate(raw,pc,rp,mode,cpu,wall):
 need(pc['worker_result']==pin(raw) and pc['request']==rp and pc['mode']==mode,'OUTER_BINDING')
 need(pc['attempt_count']==1 and pc['worker_started'] is True and pc['returncode']==0 and pc['failure'] is None and pc['wall_timeout'] is False and pc['successful_complete_process'] is True,'OUTER_COMPLETE')
 need(pc['worker_CPU_including_import_and_exit']<=cpu and pc['wall_seconds']<=wall and pc['hard_child_RLIMIT_CPU_seconds']==cpu and pc['subprocess_wall_timeout_seconds']==wall,'OUTER_BUDGET')
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--new',required=True);ap.add_argument('--old',required=True);ap.add_argument('--request',required=True);ap.add_argument('--output',required=True);a=ap.parse_args()
 start=time.process_time();wall=time.monotonic();nr,orr,out=Path(a.new),Path(a.old),Path(a.output);out.mkdir(parents=True,exist_ok=False)
 rr=Path(a.request).read_bytes();r=json.loads(rr);rp=pin(rr)
 for n,it in r['source_files'].items():need(pin(Path(it['path']).read_bytes())==it['identity'],'SOURCE '+n)
 omraw=(orr/'OUTPUT_MANIFEST.private.json').read_bytes();need(pin(omraw)==r['input_manifest']['identity'],'ORIGINAL_MANIFEST');om=json.loads(omraw)['files']
 nm=read(nr/'full_saved_v1/OBSERVATIONS_MANIFEST.private.json');need(len(nm['files'])==128,'NEW128');counts=Counter();chunks=[];first64=[];nbytes=0
 for chunk in range(128):
  name=f'observations/{chunk:04d}.jsonl.gz';ob=(orr/name).read_bytes();nb=(nr/'full_saved_v1'/name).read_bytes();need(pin(ob)==om[name] and pin(nb)==nm['files'][name],'CHUNK_BYTES')
  ol,nl=gzip.decompress(ob).splitlines(),gzip.decompress(nb).splitlines();need(len(ol)==len(nl)==256,'CHUNK256')
  for offset,(oldline,newline) in enumerate(zip(ol,nl)):
   old,new=json.loads(oldline),json.loads(newline);d=old['decision'];need(old['index']==new['index']==chunk*256+offset,'ORDER')
   need(new['source_row']==pin(oldline+b'\n') and new['mode']=='shared' and new['phase']=='full_saved_shared' and new['input_kind']=='completed_32768_OOD','ROW_BINDING')
   need(new['scope']==d['scope'] and new['parent_action']==d['parent_action'] and new['sides']==d['sides'],'ACTIONS_SCOPE')
   want={'e6'}|(set(LABELS) if d['scope'] and d['parent_action'] in (4,5) else set())
   need(set(new['complete_prediction_f64le_hex'])==set(d['complete_prediction_f64le_hex'])==want,'PARENT_FIRST_CALL_SET')
   for label in want:
    aa,bb=new['complete_prediction_f64le_hex'][label],d['complete_prediction_f64le_hex'][label];sizes={'q':48,'belief':8,'mass':264,'bank':72,'logit':8};need(set(aa)==set(bb)==set(sizes),'FIELDS')
    for k,size in sizes.items():
     x,y=bytes.fromhex(aa[k]),bytes.fromhex(bb[k]);need(len(x)==len(y)==size and x==y,'F64_WORDS')
    counts['prediction_pairs']+=1;counts['F64_word_pairs']+=50
   for law in ('learned','independent'):
    need(set(new['gains'][law])==set(LABELS),'GAIN_LABELS')
    for label in LABELS:need(F(new['gains'][law][label])==F(old['gains'][law][label]),'GAIN');counts['gain_pairs']+=1
    need(F(new['root_tail'][law])==F(old['root_tail'][law]),'TAIL');counts['tail_pairs']+=1
   need(new['cache_identity']['bytes']==1064 and len(new['cache_identity']['sha256'])==64,'CACHE_ID_SHAPE')
   counts['worlds']+=1;counts['parent_SUBMIT']+=d['parent_action'] in (4,5);counts['scope_false']+=not d['scope'];nbytes+=len(newline)+1
   if len(first64)<64:first64.append(old)
  chunks.append({'chunk':chunk,'old':pin(ob),'new':pin(nb)})
 need(counts['worlds']==32768 and counts['prediction_pairs']==126264 and counts['F64_word_pairs']==6313200,'EXTENT')
 rb=(nr/'full_saved_v1/RESULT.public.json').read_bytes();result=json.loads(rb);pc=read(nr/'full_saved_process_v1/PROCESS_COST.public.json')
 need(result['request']==rp and result['mode']=='full' and result['completed'] is True and result['failure'] is None,'RESULT_BINDING');outer_gate(rb,pc,rp,'full',300,900)
 need(all(result[k] is True for k in ['all_models_unchanged','sources_unchanged_at_exit','original_methods_unmodified']),'UNCHANGED')
 need(all(result[k]==0 for k in ['new_worlds','new_entropy','new_endpoints','new_training','new_parameters']) and result['new_quality_alpha']=='0' and result['universal_float_equivalence_proved'] is False,'LIMITED_SCOPE')
 need(nbytes==result['uncompressed_observation_bytes']==nm['uncompressed_bytes'],'BYTE_ACCOUNTING')
 n,t=counts['worlds'],counts['parent_SUBMIT'];sc=result['full_shared_source_counts'];expected={'representation_invocations_source_bound':n,'encoder_invocations_source_bound':n+t,'original_4x48_head_invocations_source_bound':n+4*t,'full_prediction_outputs':n+4*t,'graph_queries':n,'parent_SUBMIT_queries':t,'parent_non_SUBMIT_queries':n-t}
 for k,v in expected.items():need(sc[k]==v,'COMPONENT '+k)
 for label in ('e6',*LABELS):need(sc['shared_'+label+'_returns']==sc['shared_'+label+'_attempts']==(n if label=='e6' else t),'ROLE_COUNTS')
 need(result['graph_counts']['shared']==sc and result['graph_counts']['unshared']=={},'ONLY_SHARED_FULL')
 qb=(nr/'qualification_v1/RESULT.public.json').read_bytes();q=json.loads(qb);qpb=(nr/'qualification_process_v1/PROCESS_COST.public.json').read_bytes();qpc=json.loads(qpb)
 need(result['qualification_result']==pin(qb) and result['qualification_outer']==pin(qpb) and q['request']==rp and q['completed'] is True and q['failure'] is None,'SAME_REQUEST_QUALIFICATION');outer_gate(qb,qpc,rp,'qualification',120,300)
 need(q['separate_old_IID_checks']['graph_queries']==q['separate_old_IID_checks']['scope_false_queries']==16,'IID_NO_CANDIDATE_SCOPE')
 t64=sum(x['decision']['parent_action'] in (4,5) for x in first64);cost=[];total=0
 for label in (*LABELS,'all_four'):
  sums={'unshared':Counter(),'shared':Counter()}
  for i,mode in enumerate(('unshared','shared','shared','unshared')):
   b=read(nr/'qualification_v1/benchmark_blocks'/f'{label}_{i}.public.json');need(b==next(x for x in q['benchmark_blocks'] if x['workload']==label and x['block']==i),'BLOCK_RESULT')
   need(b['mode']==mode and b['world_queries']==256 and b['repetitions']==4,'FIXED_ABBA');s=b['source_bound_counts'];c=b['graph_function_timings_and_checks'];outputs=256+4*t64*(4 if label=='all_four' else 1)
   need(s['full_prediction_outputs']==c['full_output_pairs_exact']==outputs and c['F64_word_pairs_exact']==50*outputs and c['graph_queries']==256,'SAME_OUTPUT_WORK')
   need(s['encoder_invocations_source_bound']==(outputs if mode=='unshared' else 256+4*t64*(label in ('all_four','full_mlp_adam'))),'ABBA_ENCODERS')
   need(s['representation_invocations_source_bound']==(outputs if mode=='unshared' else 256) and s['original_4x48_head_invocations_source_bound']==outputs,'ABBA_REP_HEAD')
   sums[mode]['graph_CPU_ns']+=c['graph_CPU_ns'];sums[mode]['graph_wall_ns']+=c['graph_wall_ns'];sums[mode]['block_CPU']+=b['block_CPU_including_validation'];total+=256
  cost.append({'workload':label,'queries_per_mode':512,'timings':{k:dict(v) for k,v in sums.items()},'unshared_over_shared_graph_CPU':sums['unshared']['graph_CPU_ns']/sums['shared']['graph_CPU_ns']})
 need(total==5120,'TOTAL_ABBA')
 report={'schema':'hepta.shared-root.completed-independent-review.v1','conclusion':'all_saved_outputs_and_bound_cost_scope_match','request':rp,'result':pin(rb),'comparisons':dict(counts),'uncompressed_new_observation_bytes':nbytes,'source_component_counts_checked':expected,'ABBA_cost':cost,'full_process_CPU_including_import_exit':pc['worker_CPU_including_import_and_exit'],'full_process_wall':pc['wall_seconds'],'small_complete_process_CPU':qpc['worker_CPU_including_import_and_exit'],'small_complete_process_wall':qpc['wall_seconds'],'new_model_calls':0,'new_native_calls':0,'new_worlds':0,'new_endpoint_calls':0,'producer_imports':0,'review_CPU_seconds':time.process_time()-start,'review_wall_seconds':time.monotonic()-wall,'limitations':['Saved bytes and source-bound counts, not hardware tracing.','Finite input equivalence, not universal BLAS proof.','Function/graph/block/process times are nested; do not add.','No ratio to the earlier 221-second scientific run with different workload.','Retain the B17 slowdown and fixed nonrandom ABBA scope.','No new model quality, data, alpha, training or pure-weight claim.']}
 (out/'REVIEW.public.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n');(out/'CHUNK_IDENTITIES.private.json').write_text(json.dumps(chunks,sort_keys=True,indent=2)+'\n');print(json.dumps({'passed':True,'review':pin((out/'REVIEW.public.json').read_bytes()),'CPU_seconds':report['review_CPU_seconds']}))
if __name__=='__main__':main()
