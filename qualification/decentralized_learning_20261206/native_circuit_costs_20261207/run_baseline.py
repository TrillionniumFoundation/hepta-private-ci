import pathlib,subprocess,hashlib,json,time,resource,sys
R=pathlib.Path('/Users/qianqi/hepta-native-circuit-costs-5ff3')
ORIG=pathlib.Path('/Users/qianqi/hepta-native-circuit-5ff3/runs/fit-attempt01')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def logical(x):
 if isinstance(x,dict):return {k:logical(v) for k,v in x.items() if k not in ('elapsed_nanos','complete_fit_elapsed_nanos','fit_elapsed_nanos','solver_elapsed_nanos')}
 if isinstance(x,list):return [logical(v) for v in x]
 return x
assert len(sys.argv)==3
binary=pathlib.Path(sys.argv[1]);out=pathlib.Path(sys.argv[2]);out.mkdir()
records=[]
for task,pin in [('66231','00cada4b0032a55aff2129a94ecfb612dcc8796b92e86a1230f3a3432d7d8e63'),('66323','d583b374d342269448ea0b88f6e05b4f0e66a7bf71b779074644ad7705abd60c')]:
 source=ORIG/(task+'_fit.json');reference=ORIG/('model-'+task)/'model.json'
 assert sha(source)==pin
 destination=out/('model-'+task);cmd=[str(binary),'fit',str(source),pin,str(destination)]
 before=resource.getrusage(resource.RUSAGE_CHILDREN);start=time.perf_counter_ns()
 with (out/(task+'.stdout')).open('xb') as so,(out/(task+'.stderr')).open('xb') as se:
  result=subprocess.run(cmd,stdout=so,stderr=se,close_fds=True,check=False)
 after=resource.getrusage(resource.RUSAGE_CHILDREN)
 rec={'task':task,'command':cmd,'returncode':result.returncode,'native_wall_ns':time.perf_counter_ns()-start,
  'native_user_seconds':after.ru_utime-before.ru_utime,'native_system_seconds':after.ru_stime-before.ru_stime,
  'rss_platform_units':after.ru_maxrss,'binary_sha256':sha(binary),'request_sha256':pin,
  'stdout_sha256':sha(out/(task+'.stdout')),'stderr_sha256':sha(out/(task+'.stderr')),'automatic_retry':False}
 records.append(rec);(out/'RESULT.json').write_text(json.dumps({'status':'running','records':records},indent=2)+'\n')
 assert result.returncode==0
 start=time.perf_counter_ns();original=json.loads(reference.read_text());actual=json.loads((destination/'model.json').read_text())
 rec['original_model_sha256']=sha(reference);rec['actual_model_sha256']=sha(destination/'model.json')
 rec['all_nontiming_fields_equal']=logical(original)==logical(actual)
 rec['comparison_ns']=time.perf_counter_ns()-start
 rec['native_fit_calls']=actual['native_fit_calls'];rec['training_wire']=actual['training_wire'];rec['validation_wire']=actual['validation_wire']
 rec['sum_fit_ns']=sum(c['fit_elapsed_nanos'] for x in actual['candidates'] for c in x['fit_costs'])
 rec['sum_solver_ns']=sum(c['solver_elapsed_nanos'] for x in actual['candidates'] for c in x['fit_costs'])
 (out/'RESULT.json').write_text(json.dumps({'status':'checked','records':records},indent=2)+'\n')
 assert rec['all_nontiming_fields_equal'],'release numerical/identity/selection/count mismatch'
 print(json.dumps(rec),flush=True)
(out/'RESULT.json').write_text(json.dumps({'status':'complete','records':records,'total_native_fits':336,'fresh_rows':0,'performance_replications':1,'pouw':False},indent=2)+'\n')
