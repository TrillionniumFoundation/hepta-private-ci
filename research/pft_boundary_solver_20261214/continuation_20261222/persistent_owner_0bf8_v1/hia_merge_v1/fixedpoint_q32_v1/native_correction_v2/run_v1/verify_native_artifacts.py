import ast,hashlib,io,json,math,statistics,sys,tarfile,time
from pathlib import Path
START=time.perf_counter();CPU=time.process_time()
BASE=Path('/home/qian/HeptaRuntimeTasks/pft-q32-c365e1a1-native-export-v1')
ARCHIVE_SHA='1dd29573b287d46b20bc739ba84c5e0dfe26974fddfe17860ba5ae92fea63f81'
PREPARE_SHA='49535db3bfde4378414a01d3b1c9de6b32d4592d54612ec44c46c9292f447e7b'
NATIVE_SHA='5611dcb92cebacab7574e122756b3d0a0486e1f64e1a1cdd2a366c86888321bf'
CORE_SHA='fcfad6fd604a0010e1ee3e591cd1a95e9503cf052733d775c8ecaa0a50a9ec2d'
raw=(BASE/'NATIVE_ARTIFACTS.tar.gz').read_bytes();assert hashlib.sha256(raw).hexdigest()==ARCHIVE_SHA
prepare=(BASE/'FROZEN_PREPARE_WORKLOAD.py').read_bytes();assert hashlib.sha256(prepare).hexdigest()==PREPARE_SHA
tree=ast.parse(prepare);nodes=[]
for node in tree.body:
    if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name) and node.targets[0].id in {'Q','S','INVALID'}:nodes.append(node)
    elif isinstance(node,ast.FunctionDef) and node.name in {'oracle','boundary_inputs'}:nodes.append(node)
scope={};exec(compile(ast.Module(body=nodes,type_ignores=[]),'frozen-oracle-only','exec'),scope)
assert scope['Q']==1<<32 and scope['S']==2643056798 and scope['INVALID']==-(1<<63)
with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as t:
    manifest=json.loads(t.extractfile('ARTIFACT_MANIFEST.json').read())
    payload={}
    for row in manifest['rows']:
        sha=row['ref']['sha256']
        if sha not in payload:
            b=t.extractfile('artifacts/'+sha+'.bin').read()
            assert len(b)==row['bytes'] and hashlib.sha256(b).hexdigest()==sha
            payload[sha]=b
mapping={r['name']:r for r in manifest['rows']}
def obj(name):return json.loads(payload[mapping[name]['ref']['sha256']])
failures=[];rows=[];cases_all=[];times=[];total_native=0;total_vm=0;bad_expected=0;bad_native=0;bad_vm=0
costs=[];builds=[]
for i,n in enumerate([512,512,512,512,277]):
    root='batch_'+str(i)+'/'
    workload=obj(root+'workload');m=obj(root+'measurements');ev=obj(root+'evaluation_receipt');cost=obj(root+'full_cost_ledger');build=obj(root+'build_receipt')
    cases=workload['cases'];assert len(cases)==n and workload['repetitions']==1 and workload['warmup_iterations']==0
    assert m['planned_cases']==n and m['planned_workload_complete'] is True and m['outcome']=='unchanged'
    assert m['workload']==mapping[root+'workload']['ref']
    assert m['baseline_artifact']['sha256']==NATIVE_SHA and m['candidate_artifact']['sha256']==NATIVE_SHA
    assert m['universal_equivalence_or_native_refinement_proved'] is False
    expected=[];guard=0
    for j,c in enumerate(cases):
        args=c['arguments'];assert c['function']=='merge_q32' and len(args)==3 and all(type(v)is int and -(1<<63)<=v<(1<<63) for v in args)
        y=scope['oracle'](*args);expected.append(y);guard+=int(y==scope['INVALID']);cases_all.append(tuple(args))
        if c['expected']!={'status':'returned','values':[y]}:
            bad_expected+=1;failures.append({'batch':i,'case':j,'kind':'frozen_expected'})
    native={};vm={}
    for role in ['baseline','candidate']:
        z=m['native_runs'][role]['normal'];report=z['report']
        assert report['artifact_sha256']==NATIVE_SHA and report['complete'] is True
        assert report['planned_cases']==n and report['completed_cases']==n and report['measured_calls']==n
        assert report['repetitions']==1 and report['warmup']==0 and len(report['observations'])==n
        elapsed=[];bad=0;traps=0
        for j,(obs,y) in enumerate(zip(report['observations'],expected)):
            total_native+=1;traps+=int(obs['status']!='returned')
            good=obs['status']=='returned' and obs['values']==[y] and all(type(v)is int for v in obs['values']) and obs['mismatch'] is False
            if not good:bad+=1;bad_native+=1;failures.append({'batch':i,'case':j,'role':role,'kind':'native','actual':obs,'expected':y})
            elapsed.append(int(obs['elapsed_ns']))
        assert sum(elapsed)==int(report['total_native_ns'])
        times.extend(elapsed)
        native[role]={'calls':n,'mismatches':bad,'nonreturn_traps':traps,'guard_refusal_returns':guard,'total_ffi_inclusive_native_ns':sum(elapsed),'process_receipt':{k:v for k,v in z.items() if k not in {'report','stdout_hex','stderr_hex'}}}
        z=m['reference_runs'][role];report=z['report']
        assert report['artifact_sha256']==CORE_SHA and report['complete'] is True and report['native_code_executed'] is False
        assert report['completed_cases']==n and len(report['observations'])==n
        bad=0
        for j,(obs,y) in enumerate(zip(report['observations'],expected)):
            total_vm+=1
            good=obs['status']=='returned' and obs['values']==[y] and all(type(v)is int for v in obs['values'])
            if not good:bad+=1;bad_vm+=1;failures.append({'batch':i,'case':j,'role':role,'kind':'vm','actual':obs,'expected':y})
        vm[role]={'calls':n,'mismatches':bad,'guard_refusal_returns':guard,'process_receipt':{k:v for k,v in z.items() if k not in {'report','stdout_hex','stderr_hex'}}}
    rows.append({'batch':i,'positions':n,'guard_refusal_positions':guard,'native':native,'vm':vm,'evaluation_receipt':ev,'reference_wall_ns':m.get('reference_wall_ns')})
    costs.append({'batch':i,'context':m['context'],'ledger_scalars':{k:v for k,v in cost.items() if k!='entries'},'context_entries':[e for e in cost.get('entries',[]) if e.get('context_id')==m['context']['id']]})
    builds.append({'batch':i,'native_bytes':build['native_build']['artifact_bytes'],'machine_text_bytes':build['native_build']['machine_text_bytes'],'object_sha256':build['object_sha256'],'claims':build['native_build']['claims'],'signatures':build['signatures']})
assert cases_all[:21]==scope['boundary_inputs']()
assert len(cases_all)==2325 and total_native==4650 and total_vm==4650
refusals=sum(scope['oracle'](*args)==scope['INVALID'] for args in cases_all)
summary={'schema':'pft.hia.q32.independent-native-audit.v1','passed':not failures,'frozen_prepare_sha256':PREPARE_SHA,'oracle_execution':'Only the frozen AST definitions Q,S,INVALID,oracle,boundary_inputs are executed. No NumPy imports, gradient calculation, model execution or trajectory preparation is performed.','artifact_archive_sha256':ARCHIVE_SHA,'verified_unique_artifacts':len(payload),'positions':len(cases_all),'distinct_argument_tuples':len(set(cases_all)),'boundary_positions':21,'trajectory_positions':2304,'guard_refusal_positions':refusals,'expected_mismatches':bad_expected,'native_calls':total_native,'native_mismatches':bad_native,'vm_calls':total_vm,'vm_mismatches':bad_vm,'native_total_ffi_inclusive_ns':sum(times),'native_mean_ffi_inclusive_ns':sum(times)/len(times),'native_median_ffi_inclusive_ns':statistics.median(times),'native_p95_ffi_inclusive_ns':sorted(times)[math.ceil(.95*len(times))-1],'native_min_ffi_inclusive_ns':min(times),'native_max_ffi_inclusive_ns':max(times),'warmup':0,'repetitions':1,'baseline_and_candidate_same_bytes':True,'speedup_claim':False,'universal_backend_refinement_claim':False,'full_f64_native_claim':False,'closed_loop_native_training_claim':False,'rows':rows,'costs':costs,'builds':builds,'failures':failures}
summary['audit_wall_seconds']=time.perf_counter()-START;summary['audit_cpu_seconds']=time.process_time()-CPU
summary_raw=(json.dumps(summary,indent=2,sort_keys=True)+'\n').encode();dest=BASE/'INDEPENDENT_NATIVE_AUDIT.json';dest.write_bytes(summary_raw)
brief={k:v for k,v in summary.items() if k not in {'rows','costs','builds','failures'}}
brief['audit_path']=str(dest);brief['audit_sha256']=hashlib.sha256(summary_raw).hexdigest();brief['audit_bytes']=len(summary_raw);brief['cost_summaries']=costs
print(json.dumps(brief))
assert summary['passed']
