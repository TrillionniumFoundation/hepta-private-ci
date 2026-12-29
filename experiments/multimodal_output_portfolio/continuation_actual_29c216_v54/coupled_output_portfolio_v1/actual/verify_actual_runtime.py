"""Original bytes and runtime identity only; no solver, training, or saved-reader execution."""
from pathlib import Path
import ast,gzip,hashlib,json,zipfile

ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent
BACK=ROOT/'readback'
WHOLE=BACK/'whole_originals'
SMALL=BACK/'cloud_small_originals'
DELIVERY=BASE/'repo_audit/coupled_output_portfolio_v1_delivery'
MATH=BASE/'repo_audit/coupled_output_portfolio_v1'
labels=[]
def need(ok,label):
    if not ok:raise AssertionError(label)
    labels.append(label)
def obj(path):return json.loads(path.read_bytes())
def pin(path):
    b=path.read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def original(role, kind):
    v=obj(ROOT/(role+'_ORIGINALS.json'))[kind]
    need(not v.get('isError',False),role+' '+kind+' no MCP error')
    return json.loads(next(x['text'] for x in v['content'] if x['type']=='text'))

review=obj(ROOT/'ROOT_REVIEW.pre_execution.json')
source_review=obj(ROOT/'ROOT_SOURCE_REVIEW.json')
need(review['passed'] is True and source_review['passed'] is True,'Completed frozen math, reader, carrier and normal review')
plan=json.loads(original('PLAN','read')['stdout']['text'])['result']
need(review['intent']==plan['intent'] and review['plan_digest']==plan['digest'],'Admitted complete actual plan identity')
jobs={}
for role,jid in [('EXECUTE','1a2c3d4d0c2-49c7-1a7e6'),('COLLECT','1a2c3d74773-49c7-1a828')]:
    normal=obj(DELIVERY/(role+'_NORMAL.json'))
    start=original(role,'start');status=original(role,'status');logs=original(role,'read')
    need(start['job']['id']==status['job_id']==logs['job_id']==jid,role+' one original durable process')
    need(start['job']['host']=='rog' and start['launch']['ok'] is True and start['reused'] is False,role+' original launch')
    for key in ('args','cwd','executable','idempotency_key'):need(start['job'][key]==normal[key],role+' normal '+key)
    need(status['exit_code']==0 and status['state']=='succeeded',role+' terminal success')
    for key in ('output_complete','output_durable','terminal_publication_confirmed'):need(status[key] is True,role+' '+key)
    for key in ('cancelled','timed_out','automatic_retry'):need(status[key] is False,role+' no '+key)
    for stream in ('stdout','stderr'):
        row=logs[stream];b=bytes.fromhex(row['bytes_hex'])
        need(b==row['text'].encode() and row['offset']==0 and row['eof'] is True and row['next_offset']==row['size']==len(b),role+' complete original '+stream)
        need(status['log_bytes'][stream]=={'seen':len(b),'stored':len(b)} and status['log_synced'][stream] is True and status['log_truncated'][stream] is False and status['log_errors'][stream] is None,role+' durable '+stream)
    need(logs['stderr']['size']==0,role+' empty stderr')
    payload=json.loads(logs['stdout']['text']);need(payload['ok'] is True,role+' router result')
    job=payload['result'];jobs[role]=job
    for key in ('digest','intent','account','account_identity_sha256','provider','request_id','provider_request_id','provision_key'):need(job[key]==plan[key],role+' plan '+key)
    need(job['outcome']['compute_succeeded'] is True and job['outcome']['provider_terminal_state']=='succeeded',role+' original cloud outcome')
run,collected=jobs['EXECUTE'],jobs['COLLECT'];receipts=collected['receipts'];binding=receipts['bind'];release=receipts['release']
need(run['state']=='REMOTE_TERMINAL' and collected['state']=='COLLECTED','Complete observed lifecycle')
need(run['adapter_job_id']==collected['adapter_job_id']=='36c53428-0830-44b3-8512-f062e264939e','One original cloud job')
need(binding['owned_runtime'] is True and binding['owned_kernel'] is True and binding['runtime_submit_attempts']==1 and binding['kernel_submit_attempts']==1,'One task-owned runtime and kernel')
need(release['phase']=='released' and release['release_submit_attempts']==1,'Owned runtime release completed')
for key in ('endpoint','kernel_id','key','profile_hash','bound_resource_contract_sha256','resource_contract','owned_kernel','owned_runtime'):need(release[key]==binding[key],'Release original '+key)
need(binding['key']==plan['provision_key'],'Original provision key')
for role in ('run','observation'):
    r=receipts[role]
    need(r['job_id']==collected['adapter_job_id'] and r['endpoint']==binding['endpoint'] and r['kernel_id']==binding['kernel_id'],role+' runtime identity')
    need(r['cloud_execution_stopped'] is True and r['state']=='succeeded' and r['error_code'] is None and r['submit_attempts']==1,role+' one completed submission')
    need(r['private_inputs'] is None and r['resource_contract']==plan['intent']['colab_resource_contract'],role+' exact public-input resource contract')
    need(r['code_sha256']==source_review['carrier']['sha256']==plan['intent']['source_sha256'],role+' reviewed whole carrier')
need(collected['outputs']['missing_expected_artifacts']==[],'All expected artifacts retained')
local={'CP_BUNDLE.zip':BACK/'CP_BUNDLE.zip','CP_STATE.json':SMALL/'CP_STATE.json'}
for row in collected['outputs']['files']:
    p=pin(local[row['name']]);need(p=={k:row[k] for k in ('bytes','sha256')},'Whole collected '+row['name'])
    need(collected['artifact_manifest'][row['name']]=={'size':p['bytes'],'sha256':p['sha256']},'Cloud manifest '+row['name'])
for stream,row in collected['outputs']['logs'].items():need(row['complete'] is True and pin(SMALL/(stream+'.log'))=={k:row[k] for k in ('bytes','sha256')},'Whole cloud log '+stream)
manifest=obj(WHOLE/'BUNDLE_MANIFEST.json')
with zipfile.ZipFile(BACK/'CP_BUNDLE.zip') as z:
    names=z.namelist();need(len(names)==len(set(names))==24 and z.testzip() is None,'Whole 24-member archive CRC')
    need(set(names)==set(manifest['files'])|{'BUNDLE_MANIFEST.json'},'Complete exact archive namespace')
    for name in names:
        need(z.read(name)==(WHOLE/name).read_bytes(),'Whole transported original '+name)
        if name in manifest['files']:need(pin(WHOLE/name)==manifest['files'][name],'Complete manifest original '+name)
need(gzip.decompress((WHOLE/'math/COUPLED_ACTUAL.json.gz').read_bytes())==(BACK/'COUPLED_ACTUAL.json').read_bytes(),'Entire logical result from original gzip')
for name in ('RUN_SOURCE.py','SAVED_READER.py'):need((WHOLE/'source'/name).read_bytes()==(MATH/name).read_bytes(),'Original execution source '+name)
need(obj(WHOLE/'SOURCE_BEFORE.json')==obj(WHOLE/'SOURCE_AFTER.json'),'Exact science-source before/after bytes and tokens')
need(obj(WHOLE/'CARRIER_SOURCE_BEFORE.json')==obj(WHOLE/'CARRIER_SOURCE_AFTER.json'),'Exact carrier before/after bytes and tokens')
need(obj(WHOLE/'CARRIER_SOURCE_BEFORE.json')['pin']==source_review['carrier'],'Executed outer source identity')
state=obj(SMALL/'CP_STATE.json');status=obj(WHOLE/'RUN_STATUS.json')
need(state['passed'] is True and state['completed_children']==2 and state['error'] is None and state['preservation_errors']==[],'Complete successful carrier state')
need(status['passed'] is True and status['error'] is None and status['preservation_errors']==[],'Complete successful owned-prefix status')
need(state['absolute_close_deadline_monotonic']-state['absolute_work_deadline_monotonic']==30 and state['elapsed_seconds']<590,'Declared absolute work/close limits')
limits=obj(WHOLE/'CARRIER_RESOURCES.json')
need(limits['nice']==15 and len(limits['affinity'])==1 and limits['rlimits']=={'CPU':[540,550],'AS':[536870912,536870912],'FSIZE':[33554432,33554432],'NOFILE':[64,64],'CORE':[0,0]},'Actual finite carrier limits')
need(limits['aggregate_memory_or_CPU_quota_claimed'] is False,'No false aggregate cgroup claim')
template=(DELIVERY/'carrier.template.py').read_text()
bootstrap=next(ast.literal_eval(n.value) for n in ast.parse(template).body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='BOOTSTRAP' for t in n.targets))
for role,name,wall in [('math','RUN_SOURCE.py',285),('reader','SAVED_READER.py',265)]:
    proc=obj(WHOLE/role/'PROCESS.json');start=obj(WHOLE/role/'START.json');res=obj(WHOLE/role/'CHILD_RESOURCES.json')
    need(proc['pid']==start['pid']==res['pid'] and proc['source']==start['source']==res['source'] and proc['source'].endswith('/CP_RUN/source/'+name),role+' exact child identity')
    need(proc['exit_code']==0 and proc['failure_reason'] is None and proc['complete_eof']=={'stdout':True,'stderr':True},role+' complete child')
    need(proc['absolute_task_work_deadline_monotonic']==state['absolute_work_deadline_monotonic'] and proc['absolute_child_deadline_monotonic']<=state['absolute_work_deadline_monotonic'] and start['wall_limit_seconds']==wall,role+' bounded common absolute deadline')
    need(proc['bootstrap_sha256']==start['bootstrap_sha256']==hashlib.sha256(bootstrap.encode()).hexdigest(),role+' exact reviewed bootstrap')
    need(res['limits']=={'CPU':[270,280],'AS':[536870912,536870912],'FSIZE':[16777216,16777216],'NOFILE':[48,48],'CORE':[0,0]} and res['nice']==15 and res['affinity']==limits['affinity'],role+' actual child limits')
    for stream in ('stdout','stderr'):need(pin(WHOLE/role/(stream+'.log'))==proc[stream]['pin'],role+' whole '+stream)
science=obj(BACK/'COUPLED_ACTUAL.json')
reader=obj(WHOLE/'reader/CP_SAVED_READER_RESULT.json')
process=obj(WHOLE/'math/CP_PROCESS.json')
need(science['passed'] is True and reader['passed'] is True and reader['error'] is None and process['passed'] is True,'Actual producer and independent reader passed')
need(reader['checked_relations']==1072940 and reader['parsed_nodes']==336253,'Independent full saved graph workload')
need(reader['model_solver_training_FD_calls']==0 and reader['new_sqrt_or_native_calls']==0 and reader['producer_imported_or_executed'] is False,'Independent reader did not replay scientific operations')
a=reader['admission']
for key in ('all_registered_comparisons_retained','all_scalar_records_one_use','complete_saved_graph_checked','own_policy_children_checked','sqrt_squared_inequalities_checked'):
    need(a[key] is True,'Actual independent reader '+key)
need(a['policy_iteration_replayed'] is False and a['sqrt_algorithm_replayed'] is False,'Saved relations only')
need(science['counts']==a['counts']==process['counts'],'Complete scientific counters joined')
need(science['counts']=={'dynamic_nodes':1147,'dynamic_root_requests':35,'g_point_calls':5392,'joint_scenarios':3848,'one_step_options':108,'output_component_values':7696,'rejection_controls':5},'Actual registered workload counts')
need(science['counts']['g_point_calls']<=5772<6000,'Actual call count within structural and hard bounds')
for key,p in [('source',WHOLE/'source/RUN_SOURCE.py'),('result',WHOLE/'math/COUPLED_ACTUAL.json.gz'),('process',WHOLE/'math/CP_PROCESS.json'),('progress',WHOLE/'math/CP_PROGRESS.jsonl')]:
    need(a['inputs'][key]['pin']==pin(p),'Reader consumed complete original '+key)
need(process['logical_result']==pin(BACK/'COUPLED_ACTUAL.json'),'Exact complete logical result')
need({k:process['artifact'][k] for k in ('bytes','sha256')}==pin(WHOLE/'math/COUPLED_ACTUAL.json.gz'),'Exact original compressed result')
need(process['source_before']==process['source_after'],'Producer source stable across execution')
need((WHOLE/'math/CP_PROCESS.json').read_bytes()==(WHOLE/'math/stdout.log').read_bytes(),'Producer stdout exact original result')
need((WHOLE/'reader/CP_SAVED_READER_RESULT.json').read_bytes()==(WHOLE/'reader/stdout.log').read_bytes(),'Reader stdout exact original result')

from fractions import Fraction as F
def f(x):
    need(set(x)=={'n','d'},'Canonical saved rational keys')
    q=F(int(x['n']),int(x['d']))
    need(str(q.numerator)==x['n'] and str(q.denominator)==x['d'],'Canonical saved rational word')
    return q
def interval(x):
    lo,hi=map(f,x)
    need(lo<=hi,'Ordered saved interval')
    return lo,hi
def fmt(x):return str(x)

for row,share,value,decision in zip(a['one_step'],[F(1,2),F(1,2),F(7,8)],[F(0),F(1,25),F(2,25)],['HOLD','ACCEPT_LOCAL_FINITE_PROFILE','ACCEPT_LOCAL_FINITE_PROFILE']):
    need(f(row['best_share'])==share and interval(row['paid_interval'])==(value,value) and row['decision']==decision,'One-step original paid value and decision '+row['name'])
views=a['root_views']
need(set(views)=={'full_shared','equal_shared','pure0_shared','pure1_shared','vertices_shared','wrong_independent','no_risk_shared'},'All seven declared variants retained')
v=interval(views['full_shared']['main']['deployed_interval'])
deltas={}
for name in ['equal_shared','pure0_shared','pure1_shared','vertices_shared']:
    w=interval(views[name]['main']['optimal_interval'])
    d=(v[0]-w[1],v[1]-w[0])
    need(d[0]>0,'Full feasible original-objective policy strictly exceeds '+name+' optimum')
    deltas[name]=list(map(fmt,d))
need(interval(views['full_shared']['reset_affordable']['deployed_interval'])==(F(27,400),F(27,400)),'Affordable reset analytic value')
for name in ['reset_rank_zero','reset_cash_insufficient','terminal_reset_forbidden']:
    need(views['full_shared'][name]['selected_action']=='stop' and interval(views['full_shared'][name]['optimal_interval'])==(F(0),F(0)),'Correctly constrained Stop '+name)
need(state['ordinary_paid_J_adoption'] is False and state['real_encoder_abstraction_admission'] is None,'Finite synthetic scope retained')
result={'schema':'ndu.coupled-output.root-actual-admission.v1','passed':True,'checks':len(labels),'check_labels':labels,'source_manifest':source_review['source_manifest'],'carrier':source_review['carrier'],'bundle':pin(BACK/'CP_BUNDLE.zip'),'logical_result':pin(BACK/'COUPLED_ACTUAL.json'),'provider':'colab','account':plan['account'],'account_identity_sha256':plan['account_identity_sha256'],'plan_digest':plan['digest'],'adapter_job_id':collected['adapter_job_id'],'binding':{k:binding[k] for k in ('endpoint','kernel_id','key','owned_kernel','owned_runtime')},'runtime_released':True,'independent_reader_checks':reader['checked_relations'],'actual_counts':science['counts'],'elapsed_cloud_seconds':state['elapsed_seconds'],'main_full_shared_deployed_interval':list(map(fmt,v)),'main_full_shared_minus_same_objective_baselines':deltas,'wrong_independent_and_no_risk_values_are_different_objectives':True,'ordinary_paid_J_adoption':False,'real_multimodal_encoder_decoder':None,'global_continuous_portfolio_optimum':False,'new_scientific_calls_in_this_review':0}
with (ROOT/'ROOT_ACTUAL_ADMISSION.json').open('x') as out:
    json.dump(result,out,indent=2,ensure_ascii=False);out.write('\n')
print(json.dumps({k:v for k,v in result.items() if k!='check_labels'},sort_keys=True))
