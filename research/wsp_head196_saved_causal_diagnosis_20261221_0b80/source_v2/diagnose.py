"""One bounded saved-artifact analysis. Requires explicit reviewed SHA; no model execution."""
from pathlib import Path
import argparse,hashlib,json,math,os,resource,signal,sys,time,traceback
import encodings.cp437
from fractions import Fraction
from bounded_arithmetic import COUNTS,Unsupported,count,sign_saved_rational
from pinned_io import Reader,Writer,jb,pin,MAX_TOTAL
from state_diagnostics import ARMS,AliasIndex,prepare_state,need
from causal_diagnostics import analyze_case,WorstFirstHit,affine_price_certificate
ROOT=Path(__file__).resolve().parent
def load_checked(path,identity):
 with Path(path).open('rb') as f:b=f.read(identity['bytes']+1)
 need(pin(b)==identity,'source/input byte identity '+str(path));return b
def fsync_dir(path):
 fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
def profile():
 ru=resource.getrusage(resource.RUSAGE_SELF)
 fds={}
 for p in Path('/proc/self/fd').iterdir():
  try:fds[p.name]=os.readlink(p)
  except FileNotFoundError:pass
 return {'python':sys.version,'executable':sys.executable,'pid':os.getpid(),'affinity':sorted(os.sched_getaffinity(0)),
  'process_CPU_seconds':time.process_time(),'maxrss_kib':ru.ru_maxrss,'fds':fds,
  'limits':{str(k):resource.getrlimit(k) for k in (resource.RLIMIT_CPU,resource.RLIMIT_AS,resource.RLIMIT_FSIZE,resource.RLIMIT_NOFILE)}}
class Scope:
 def __init__(self,archive,out,sources):
  self.archive=str(Path(archive).resolve());self.out=str(Path(out).resolve());self.sources={str(Path(x).resolve()) for x in sources};self.events=[];self.total=0
 def hook(self,event,args):
  if event in ('subprocess.Popen','os.system','os.fork','os.posix_spawn','socket.connect'):
   raise PermissionError('no process/network during saved-only diagnosis')
  if event!='open':return
  p=args[0]
  if isinstance(p,int):return
  name=os.path.abspath(os.fsdecode(p));flags=args[2] if len(args)>2 and isinstance(args[2],int) else 0
  write=bool(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
  allowed=((name==self.archive or name in self.sources) and not write) or name.startswith(self.out+os.sep) or (name==self.out and not write and bool(flags&os.O_DIRECTORY))
  if not allowed:raise PermissionError('undeclared Python open '+name)
  self.total+=1
  if len(self.events)<2048:self.events.append({'path':name,'write':write})
def summary_update(acc,case,state,causal):
 for group in ('all',case['group'],'split_'+case['split']):
  g=acc.setdefault(group,{'worlds':0,'states':0,'policies':{},'arms':{}})
  g['worlds']+=1;g['states']+=case['states']
  for p,s in state['policies'].items():
   d=g['policies'].setdefault(p,{'nonoptimal_states':0,'selected_tie_rows':0,'head_world_losses':[[],[],[],[]]})
   d['nonoptimal_states']+=s['nonoptimal_states'];d['selected_tie_rows']+=s['selected_tie_rows']
   for j,h in enumerate(s['head_residuals']):d['head_world_losses'][j].append(h['half_MSE_head_quarter_weight']['display'])
  for law,lr in causal['laws'].items():
   for arm,ar in lr['arms'].items():
    d=g['arms'].setdefault(law+'/'+arm,{'negative_roots':0,'firsthit_support_states':0,'mean_legacy_root_gain_values':[],'cvar95_worse_E6':0})
    v=ar['semantics']['legacy']['root_delta_E6']['display'];d['negative_roots']+=sign_saved_rational(ar['semantics']['legacy']['root_delta_E6']['exact'])<0
    d['mean_legacy_root_gain_values'].append(v);d['firsthit_support_states']+=ar['firsthit_support_states']
    d['cvar95_worse_E6']+=sign_saved_rational(ar['saved_risk_and_cost']['cvar95_difference']['e6']['exact'])>0
def summary_finish(acc):
 for g in acc.values():
  for d in g['policies'].values():
   a=d.pop('head_world_losses');d['display_mean_quarter_weighted_half_MSE_by_head']=[math.fsum(v)/len(v) for v in a]
  for d in g['arms'].values():
   a=d.pop('mean_legacy_root_gain_values');d['display_mean_legacy_root_gain']=math.fsum(a)/len(a)
 return {'scope':'world-equal display means, exact identities retained per world; not a new fitted objective','groups':acc}
def timeout_handler(signum,frame):raise TimeoutError('fixed CPU/wall analysis limit')
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--protocol',required=True);parser.add_argument('--protocol-sha256',required=True)
 parser.add_argument('--archive',required=True);parser.add_argument('--output',required=True)
 parser.add_argument('--execute-reviewed-once',action='store_true');args=parser.parse_args()
 need(args.execute_reviewed_once,'source preparation only unless exact review authorized')
 started=time.monotonic();cpu=time.process_time();sys.set_int_max_str_digits(50000)
 signal.signal(signal.SIGALRM,timeout_handler);signal.signal(signal.SIGXCPU,timeout_handler);signal.alarm(360)
 resource.setrlimit(resource.RLIMIT_CPU,(300,310));resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
 resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,8*1024**2));resource.setrlimit(resource.RLIMIT_NOFILE,(128,128))
 os.umask(0o077)
 protocol_path=Path(args.protocol).resolve();raw=protocol_path.read_bytes()
 need(hashlib.sha256(raw).hexdigest()==args.protocol_sha256,'reviewed protocol hash')
 protocol=json.loads(raw);need(protocol['schema']=='hepta.head196.saved-diagnosis-protocol.v1','protocol schema')
 need(protocol['resources']['CPU_soft_seconds']==300 and protocol['resources']['CPU_hard_seconds']==310 and protocol['resources']['wall_alarm_seconds']==360,'fixed resources')
 for name,identity in protocol['source_files'].items():load_checked(ROOT/name,identity)
 codec=protocol['runtime_dependencies']['cp437'];need(str(Path(encodings.cp437.__file__).resolve())==codec['path'],'preloaded codec path')
 load_checked(codec['path'],{k:codec[k] for k in ('bytes','sha256')})
 mraw=load_checked(ROOT/protocol['input_manifest']['path'],{k:protocol['input_manifest'][k] for k in ('bytes','sha256')})
 manifest=json.loads(mraw);need(manifest['schema']=='hepta.head196.saved-diagnosis-inputs.v1' and manifest['all_worlds_exposed'] is True,'manifest schema')
 need(manifest['archive']==protocol['archive'],'exact complete archive')
 need(manifest['source_git_commit']=='ee71992b317f7af6de27b6fd554d91e5303804c3','published study')
 cases=manifest['cases'];need(len(cases)==305 and sum(x['states'] for x in cases)==134211 and max(x['states'] for x in cases)==1035,'fixed worlds/count')
 outpath=Path(args.output).resolve();lock=outpath.parent/(outpath.name+'.EXECUTE_ONCE')
 with lock.open('xb') as f:f.write(jb({'protocol_sha256':args.protocol_sha256,'pid':os.getpid()}));f.flush();os.fsync(f.fileno())
 fsync_dir(lock.parent);out=Writer(outpath);out.json('START_PROFILE.json',profile())
 out.json('INPUT_BINDING.json',{'protocol':pin(raw),'manifest':pin(mraw),'archive':manifest['archive'],'all_worlds_exposed':True})
 scope=Scope(args.archive,out.root,[ROOT/n for n in protocol['source_files']]);sys.addaudithook(scope.hook)
 reader=None;completed=False;failure=None;aggregate={};aliases=AliasIndex();worst=WorstFirstHit()
 worlds=0;states=0
 try:
  reader=Reader(args.archive,manifest);top=manifest['top']
  original=reader.json(top['original_protocol']);seal=reader.json(top['action_seal']);weights=reader.json(top['parameter_seal'])
  need(seal['parameters_seal']==manifest['files'][top['parameter_seal']]==original['fit_binding']['parameters_seal'],'parameters sealed identity')
  need(seal['source_protocol_sha256']==manifest['files'][top['original_protocol']]['sha256'],'action source protocol')
  need(seal['original_fit_protocol_sha256']==weights['source_protocol_sha256'],'original fit binding')
  need(reader.json(top['application_result'])['completed'] and reader.json(top['evaluation_result'])['completed'],'original terminal scientific completion')
  for c in cases:
   for arm in ARMS:
    need(seal['actions'][c['output_name']+'/'+arm+'_ACTIONS.u8']==manifest['files'][c['candidates'][arm]['actions']],'candidate action seal')
   need(seal['actions'][c['output_name']+'/E6_BASELINE_ACTIONS.u8']==manifest['files'][c['baselines']['e6']['actions']],'parent action seal')
  for case in cases:
   reader.clear_world_cache()
   ctx=prepare_state(reader,case,aliases);causal=analyze_case(reader,out,ctx,worst)
   out.json(case['output_name']+'/STATE_METRICS.json.gz',ctx['summary'])
   out.json(case['output_name']+'/CAUSAL_IDENTITIES.json.gz',causal)
   summary_update(aggregate,case,ctx['summary'],causal);worlds+=1;states+=case['states']
   if worlds%25==0:print(json.dumps({'worlds':worlds,'states':states,'CPU_seconds':time.process_time()-cpu}),flush=True)
  required={'parent_state_rows':134211,'candidate_state_rows':939477,'alias_state_records':134211,
   'hidden_words_checked':6442128,'firsthit_identities':8540,'parent_regret_identities':610,
   'candidate_regret_identities':2135,'regret_decomposition_identities':4270}
  for k,v in required.items():need(COUNTS.get(k)==v,'exact completed count '+k)
  bounds=protocol['operation_bounds']
  for k,v in bounds.items():
   if k in COUNTS:need(COUNTS[k]<=v,'operation upper bound '+k)
  reader.assert_stable();out.json('REPRESENTATION_ALIASES.json.gz',aliases.output())
  out.json('WORST_FIRST_HIT_WITNESSES.json.gz',worst.output())
  out.json('DISPLAY_AGGREGATES.json',summary_finish(aggregate))
  out.json('AFFINE_MEAN_PRICE_CERTIFICATE.json',affine_price_certificate(reader.json(top['evaluation_result']),top['evaluation_result']))
  completed=True
 except BaseException as exc:
  failure={'type':type(exc).__name__,'message':str(exc),'traceback_frames':[{'file':f.f_code.co_filename,'function':f.f_code.co_name,'line':line} for f,line in traceback.walk_tb(exc.__traceback__)]}
  if isinstance(exc,Unsupported):failure['exact_unsupported_operation']=exc.witness
  out.json('FAILED.json',failure,failure=True)
 finally:
  if reader is not None:
   try:reader.assert_stable()
   except BaseException as exc:completed=False;failure={'type':type(exc).__name__,'message':str(exc)}
   reader.close()
 end_profile=profile();result={'completed_analysis':completed,'error':failure,'worlds':worlds,'states':states,'counts':dict(COUNTS),
  'model_Actor_calls':0,'head_or_hidden_forwards':0,'fits':0,'optimizers':0,'DP':0,'PMF':0,'new_worlds':0,
  'new_production_acceptance':False,'all_worlds_exposed':True,'original_seven_rejections_unchanged':True,
  'input_logical_files_read':len(reader.read_files) if reader else 0,'protocol_sha256':args.protocol_sha256,
  'CPU_seconds_before_final_metadata':time.process_time()-cpu,'wall_seconds_before_final_metadata':time.monotonic()-started,
  'end_profile':end_profile,'requires_exit_zero_durable_logs_and_post_fsync_resource_pass':True}
 out.json('RESULT.json',result,failure=not completed)
 out.json('PYTHON_OPEN_AUDIT.json.gz',{'total':scope.total,'first_events':scope.events.copy(),'scope':'cooperative Python audit, not adversarial OS isolation'},failure=not completed)
 output_manifest=out.finish()
 terminal={'completed_analysis':completed,'output_manifest':output_manifest,'payload_manifest_and_terminal_total_bytes':0,
  'terminal_receipt_included_in_total':True,'CPU_seconds_before_terminal_write':time.process_time()-cpu,
  'wall_seconds_before_terminal_write':time.monotonic()-started,'output_files_including_terminal':len(out.files)+1}
 for _ in range(10):
  b=jb(terminal);size=out.bytes+len(b)
  if size==terminal['payload_manifest_and_terminal_total_bytes']:break
  terminal['payload_manifest_and_terminal_total_bytes']=size
 else:raise ArithmeticError('terminal length fixed point failed')
 out.save('TERMINAL_RESOURCE_CHECK.json',b,failure=True);fsync_dir(out.root)
 post={'completed_analysis':completed,'CPU_seconds_after_fsync':time.process_time()-cpu,
  'wall_seconds_after_fsync':time.monotonic()-started,'actual_output_bytes':sum(p.stat().st_size for p in out.root.rglob('*') if p.is_file()),'budget_accounted_bytes':out.bytes,
  'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'terminal_bytes_identity':sum(p.stat().st_size for p in out.root.rglob('*') if p.is_file())==terminal['payload_manifest_and_terminal_total_bytes']}
 post['resource_pass']=post['CPU_seconds_after_fsync']<=300 and post['wall_seconds_after_fsync']<=360 and out.bytes<=MAX_TOTAL and post['terminal_bytes_identity']
 print(json.dumps({'post_fsync_terminal':post}),flush=True);signal.alarm(0)
 return 0 if completed and post['resource_pass'] else 1
if __name__=='__main__':raise SystemExit(main())
