"""Bounded engineering replay of existing root-world observations only."""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import argparse,gzip,hashlib,importlib,json,os,struct,sys,time,traceback
from shared_root_forward import LABELS,RootGraph,bind_helpers,need

def wire(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def read(item):
 p=Path(item['path']);need(p.is_absolute() and p.is_file() and not p.is_symlink(),'BOUND_REGULAR_FILE');b=p.read_bytes();need(pin(b)==item['identity'],'BOUND_FILE_IDENTITY');return b
def write(path,x,raw=False):
 p=Path(path);p.parent.mkdir(parents=True,exist_ok=True);b=x if raw else wire(x)
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(b)
def subtract(after,before):return {k:v-before.get(k,0) for k,v in after.items() if v!=before.get(k,0)}

class Writer:
 def __init__(self,out,limit):self.out=out;self.limit=limit;self.nbytes=0;self.buffer=[];self.chunk=0;self.files={}
 def row(self,row):
  b=wire(row);self.nbytes+=len(b);need(self.nbytes<=self.limit,'OBSERVATION_BYTE_LIMIT');self.buffer.append(b)
  if len(self.buffer)==256:self.flush()
 def flush(self):
  if self.buffer:
   name=f'observations/{self.chunk:04d}.jsonl.gz';self.files[name]=write(self.out/name,gzip.compress(b''.join(self.buffer),mtime=0),True)
   self.buffer=[];self.chunk+=1
 def finish(self):self.flush();write(self.out/'OBSERVATIONS_MANIFEST.private.json',{'files':self.files,'uncompressed_bytes':self.nbytes})

def saved_rows(request,small=False):
 manifest=json.loads(read(request['input_manifest']))['files'];root=Path(request['input_root']);seen=0
 for chunk in range(128):
  name=f'observations/{chunk:04d}.jsonl.gz';raw=(root/name).read_bytes();need(pin(raw)==manifest[name],'SAVED_CHUNK_IDENTITY')
  lines=gzip.decompress(raw).splitlines();need(len(lines)==256,'EXACT_SAVED_CHUNK_EXTENT')
  for line in lines:
   row=json.loads(line);need(row['index']==seen,'SAVED_WORLD_ORDER');row['_saved_row_identity']=pin(line+b'\n');row['_input_kind']='completed_32768_OOD';seen+=1
   yield row
   if small and seen==64:return
 need(seen==32768,'FULL_SAVED_WORLD_COUNT')

def old_iid_rows(request):
 rows=json.loads(gzip.decompress(read(request['iid_mechanics_observations'])))
 selected=[x for x in rows if x['cohort']=='iid'];need(len(selected)==16 and [x['index'] for x in selected]==list(range(16)),'FIXED_OLD_IID_16')
 for x in selected:
  yield {'index':x['index'],'public':x['public'],'decision':x['decision'],'endpoint_f64le_hex':x['endpoint_f64le_hex'],'gains':x['gains'],'root_tail':x['tails'],
       '_saved_row_identity':pin(wire(x)),'_input_kind':'separate_old_IID_mechanics'}

def run_one(graph,row,requested,counters,core,phase):
 p=graph.p;public_before=wire(row['public'])
 need(p.fenv.observe()['controls']==p.controls,'FENV_BEFORE_GRAPH')
 cpu,wall=time.process_time_ns(),time.monotonic_ns();value=graph.forward(row['public'],requested)
 c,w=time.process_time_ns()-cpu,time.monotonic_ns()-wall
 counters['graph_CPU_ns']+=c;counters['graph_wall_ns']+=w;counters['graph_queries']+=1
 need(p.fenv.observe()['controls']==p.controls,'FENV_AFTER_GRAPH');need(wire(row['public'])==public_before,'PUBLIC_INPUT_UNCHANGED')
 old=row['decision'];need(value['scope']==old['scope'] and value['parent_action']==old['parent_action'] and value['legal']==old['legal'],'SAVED_PARENT_SCOPE_ACTION_LEGAL')
 need(wire(value['state'])==wire(old['state']),'SAVED_INITIAL_STATE')
 expected={'e6'}|(set(requested) if value['scope'] and value['parent_action'] in (4,5) else set())
 need(set(value['predictions'])==expected,'PARENT_FIRST_EXACT_CALL_SET');output={}
 for label,prediction in value['predictions'].items():
  raw=p.check.prediction_bytes(prediction)
  words={'q':raw['q6'].hex(),'belief':raw['belief'].hex(),'mass':raw['mass'].hex(),'bank':raw['bank'].hex(),'logit':raw['out4'][24:].hex()}
  need(sum(len(bytes.fromhex(v)) for v in words.values())==400,'FULL_50_WORD_OUTPUT')
  if words!=old['complete_prediction_f64le_hex'][label]:
   counters['word_difference_cases']+=1
   error=ValueError('SAVED_FULL_OUTPUT_WORD_DIFFERENCE:'+label)
   error.private_details={'index':row['index'],'input_kind':row['_input_kind'],'label':label,'computed_words':words,'saved_words':old['complete_prediction_f64le_hex'][label],'saved_row_identity':row['_saved_row_identity']}
   raise error
  output[label]=words;counters['full_output_pairs_exact']+=1;counters['F64_word_pairs_exact']+=50
 need(value['sides']=={l:old['sides'][l] for l in requested},'SAVED_PROPOSED_SIDES')
 actual_gains={};actual_tails={}
 # Saved evaluation data is consumed only after the entire policy returned.
 for law in ('learned','independent'):
  text=row['endpoint_f64le_hex'][law];prob=None if text is None else F(struct.unpack('<d',bytes.fromhex(text))[0])
  actual_gains[law]={}
  for label in requested:
   g,t=core.root_difference(value['parent_action'],value['sides'][label],prob,value['scope'])
   need(g==F(row['gains'][law][label]) and t==F(row['root_tail'][law]),'SAVED_EXACT_G_TAIL')
   actual_gains[law][label]=str(g);actual_tails[law]=str(t);counters['paired_G_tail_equalities']+=2
 if value['parent_action'] in (4,5):counters['parent_SUBMIT_queries']+=1
 else:counters['parent_non_SUBMIT_queries']+=1
 if not value['scope']:counters['scope_false_queries']+=1;need(expected=={'e6'},'SCOPE_FALSE_NO_CANDIDATE')
 return {'phase':phase,'input_kind':row['_input_kind'],'index':row['index'],'source_row':row['_saved_row_identity'],'mode':graph.mode,
         'scope':value['scope'],'parent_action':value['parent_action'],'sides':value['sides'],'complete_prediction_f64le_hex':output,
         'cache_identity':value['cache_identity'],'gains':actual_gains,'root_tail':actual_tails}

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--request',required=True);ap.add_argument('--mode',choices=('qualification','full'),required=True);ap.add_argument('--output',required=True)
 ap.add_argument('--qualification-result');ap.add_argument('--qualification-process');a=ap.parse_args()
 out=Path(a.output);out.mkdir(parents=True,exist_ok=False);begin=time.process_time();wall=time.monotonic()
 request_raw=Path(a.request).read_bytes();r=json.loads(request_raw);mode=a.mode
 sources=r['source_files'];result={'schema':'hepta.shared-root.replay-result.v1','mode':mode,'request':pin(request_raw),'completed':False,
  'new_worlds':0,'new_entropy':0,'new_endpoints':0,'new_training':0,'new_parameters':0,'new_quality_alpha':'0','universal_float_equivalence_proved':False,'outer_success_required':True}
 write(out/'STARTED.private.json',{'mode':mode,'started_unix_ns':time.time_ns(),'request':pin(request_raw)})
 controls=r['limits'][mode];writer=Writer(out,controls['uncompressed_observation_bytes']);counts=Counter();p=None;graphs={};blocks=[];failure=None
 def budget():need(time.process_time()<=controls['CPU_seconds'] and time.monotonic()-wall<=controls['wall_seconds'],'PROCESS_BUDGET')
 def check_sources():
  for item in sources.values():read(item)
 try:
  check_sources();base_raw=read(r['original_request']);original=json.loads(base_raw);freeze=json.loads(read(r['original_freeze']))
  need(freeze['request_identity']==pin(base_raw),'OLD_FREEZE_REQUEST')
  if mode=='full':
   need(a.qualification_result and a.qualification_process,'SMALL_QUALIFICATION_REQUIRED')
   qraw=Path(a.qualification_result).read_bytes();q=json.loads(qraw);pc=json.loads(Path(a.qualification_process).read_bytes())
   need(q['completed'] is True and q['request']==pin(request_raw) and q['mode']=='qualification','SMALL_QUALIFICATION_SAME_REQUEST')
   need(pc['successful_complete_process'] is True and pc['worker_result']==pin(qraw) and pc['returncode']==0,'QUALIFICATION_OUTER_SUCCESS')
   result['qualification_result']=pin(qraw);result['qualification_outer']=pin(Path(a.qualification_process).read_bytes())
  sys.path.insert(0,str(Path(r['original_request']['path']).parent))
  actor=importlib.import_module('root_scope_actor');core=importlib.import_module('root_scope_core')
  need(pin(Path(actor.__file__).read_bytes())==original['implementation']['root_scope_actor.py'],'ACTUAL_ACTOR_WRAPPER_SOURCE')
  need(pin(Path(core.__file__).read_bytes())==original['implementation']['root_scope_core.py'],'ACTUAL_ROOT_CORE_SOURCE')
  p=actor.Policies(original);need(wire(p.profile)==wire(freeze['numeric_profile']),'SAME_FROZEN_NUMERIC_PROFILE')
  helpers,ast_proof=bind_helpers(p);write(out/'AST_BINDING.public.json',ast_proof)
  graphs={kind:RootGraph(p,kind,helpers,core.public_price_scope) for kind in ('unshared','shared')}
  write(out/'SHARED_IDENTITIES.public.json',graphs['shared'].shared_identity)
  if mode=='qualification':
   subset=list(saved_rows(r,small=True));need(len(subset)==64,'FIXED_OOD_SUBSET')
   qual=Counter();before=dict(graphs['shared'].counts)
   for row in subset:
    budget();writer.row(run_one(graphs['shared'],row,LABELS,qual,core,'small_OOD'))
   need(qual['parent_SUBMIT_queries']>0 and qual['parent_non_SUBMIT_queries']>0,'BOTH_PARENT_BRANCHES_IN_SMALL_FIXED_SET')
   iid_counts=Counter()
   for row in old_iid_rows(r):
    budget();writer.row(run_one(graphs['shared'],row,LABELS,iid_counts,core,'separate_old_IID'))
   need(iid_counts['graph_queries']==16 and iid_counts['scope_false_queries']==16,'EXACT_SCOPE_FALSE_QUALIFICATION')
   result['small_OOD_checks']=dict(qual);result['separate_old_IID_checks']=dict(iid_counts)
   result['small_shared_source_counts']=subtract(graphs['shared'].counts,before)
   workloads=[(label,(label,)) for label in LABELS]+[('all_four',LABELS)]
   for name,labels in workloads:
    for block,kind in enumerate(('unshared','shared','shared','unshared')):
     graph=graphs[kind];before=dict(graph.counts);bc=Counter();cpu,wl=time.process_time(),time.monotonic()
     for repetition in range(4):
      for row in subset:budget();run_one(graph,row,labels,bc,core,'ABBA')
     blocks.append({'workload':name,'block':block,'mode':kind,'repetitions':4,'world_queries':256,
       'graph_function_timings_and_checks':dict(bc),'source_bound_counts':subtract(graph.counts,before),
       'block_CPU_including_validation':time.process_time()-cpu,'block_wall_including_validation':time.monotonic()-wl})
     write(out/f'benchmark_blocks/{name}_{block}.public.json',blocks[-1])
   need(sum(x['world_queries'] for x in blocks)==5120,'FIXED_ABBA_QUERY_TOTAL')
   result['benchmark_blocks']=blocks;result['completed_saved_world_set']='64 OOD plus 16 old IID engineering inputs; repeats counted separately'
  else:
   before=dict(graphs['shared'].counts)
   for i,row in enumerate(saved_rows(r)):
    budget();writer.row(run_one(graphs['shared'],row,LABELS,counts,core,'full_saved_shared'))
    if (i+1)%256==0:
     writer.flush();write(out/f'progress/{i+1:05d}.public.json',{'completed_saved_worlds':i+1,'checks':dict(counts),'CPU_seconds':time.process_time()-begin,'wall_seconds':time.monotonic()-wall})
     print(json.dumps({'saved_worlds':i+1,'CPU_seconds':time.process_time()-begin}),flush=True)
   need(counts['graph_queries']==32768 and counts['full_output_pairs_exact']==126264,'FULL_REPLAY_EXTENT')
   source_counts=subtract(graphs['shared'].counts,before)
   need(source_counts['representation_invocations_source_bound']==32768 and source_counts['encoder_invocations_source_bound']==56142 and source_counts['original_4x48_head_invocations_source_bound']==126264,'FULL_SHARED_COMPONENT_COUNTS')
   result['checks']=dict(counts);result['full_shared_source_counts']=source_counts
  result['original_methods_unmodified']=all(g.verify_method_identity() for g in graphs.values())
  write(out/'ACTOR_IDENTITIES_AFTER.private.json',p.verify_unchanged());result['all_models_unchanged']=True
  check_sources();budget();result['completed']=True
 except Exception as e:
  failure={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc(),'private_details':getattr(e,'private_details',None)}
  if 'row' in locals():failure['last_row']={'index':row['index'],'input_kind':row['_input_kind'],'identity':row['_saved_row_identity']}
  write(out/'FAILURE.private.json',failure)
 finally:
  writer.finish();result['sources_unchanged_at_exit']=False
  try:check_sources();result['sources_unchanged_at_exit']=True
  except Exception as e:result['completed']=False;result['late_source_failure']=str(e)
  result.update(graph_counts={k:dict(g.counts) for k,g in graphs.items()},control_counts={} if p is None else dict(p.counts),CPU_seconds=time.process_time()-begin,wall_seconds=time.monotonic()-wall,uncompressed_observation_bytes=writer.nbytes,failure=failure)
  try:budget()
  except Exception as e:result['completed']=False;result['late_budget_failure']=str(e)
  write(out/'RESULT.public.json',result)
 print(json.dumps({'completed':result['completed'],'mode':mode,'CPU_seconds':result['CPU_seconds'],'wall_seconds':result['wall_seconds'],'failure':failure}),flush=True)
 need(result['completed'],'SHARED_REPLAY_FAILED')
if __name__=='__main__':main()
