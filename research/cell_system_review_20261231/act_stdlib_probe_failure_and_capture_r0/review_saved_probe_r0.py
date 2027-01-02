"""Read the failed original probe without importing or rerunning its controls."""
from pathlib import Path
import hashlib, io, json, math, os, resource, signal, stat, sys, time, zipfile
START=time.monotonic(); CHECKS=0
def need(value,label):
    global CHECKS
    CHECKS+=1
    if not value: raise ValueError(label)
def pin(data): return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
def api(value): return json.loads(value['structuredContent']['content'])
def read(path,cap):
    info=path.lstat();need(stat.S_ISREG(info.st_mode) and info.st_size<=cap,'bounded regular saved input')
    with path.open('rb') as f: data=f.read(cap+1)
    need(len(data)==info.st_size and len(data)<=cap,'whole saved input');return data
def save(path,value):
    data=(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    with path.open('xb') as f: f.write(data);f.flush();os.fsync(f.fileno())
    return pin(data)
resource.setrlimit(resource.RLIMIT_CPU,(15,20));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.signal(signal.SIGXCPU,signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU});signal.alarm(25)
need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,'isolated reader')
root=Path(__file__).parent;out=root/'saved_reader_r0';out.mkdir(mode=0o700)
paths=[root/'ORIGINAL_API_RECEIPTS.private.json',root/'FULL_API_AUTHORITY.private.json',root/'Hepta_ACT_Stdlib_Probe_R0_Original.zip',root/'original_job.log',Path(__file__)]
inputs={p.name:read(p,2<<20) for p in paths}
save(out/'INTENT.private.json',{'inputs':{k:pin(v) for k,v in inputs.items()},'new_probe_calls':0,'automatic_retries':0,'CPU_seconds':[15,20],'AS_bytes':256<<20,'alarm_seconds':25})
authority=json.loads(inputs['FULL_API_AUTHORITY.private.json']);run=api(authority['run']);jobs=api(authority['jobs_full']);artifacts=api(authority['artifacts_full'])
head='4ef693bc37ca94730c9626cc913f6c5f910d0e20'
need(run['id']==53319279721 and run['run_attempt']==1 and run['head_sha']==head and run['event']=='push' and run['head_branch']=='main' and run['status']=='completed' and run['conclusion']=='failure','original first failed main-push run')
need(jobs['total_count']==len(jobs['jobs'])==1 and artifacts['total_count']==len(artifacts['artifacts'])==1,'complete original job/artifact APIs')
job=jobs['jobs'][0];artifact=artifacts['artifacts'][0]
need(job['id']==165124023832 and job['run_id']==run['id'] and job['run_attempt']==1 and job['head_sha']==head and job['status']=='completed' and job['conclusion']=='failure','original job identity')
raw=inputs['Hepta_ACT_Stdlib_Probe_R0_Original.zip'];outer_pin=pin(raw)
need(outer_pin=={'bytes':118047,'sha256':'d048b15bde0f8c242152ec59728f9f4e319d8c990987d6bfe29ed1b54516fe89'},'exact original outer archive')
need(artifact['id']==18475995080 and artifact['size_in_bytes']==len(raw) and artifact['digest']=='sha256:'+outer_pin['sha256'] and artifact['workflow_run']['id']==run['id'] and artifact['workflow_run']['head_sha']==head,'original artifact provenance')
files={}
with zipfile.ZipFile(io.BytesIO(raw)) as archive:
    rows=archive.infolist();need(len(rows)==len({x.filename for x in rows})==37,'all 37 original members')
    need(sum(x.file_size for x in rows)<2<<20,'bounded namespace')
    for row in rows:
        p=Path(row.filename);need(not p.is_absolute() and '..' not in p.parts and '\\' not in row.filename and not row.is_dir(),'canonical regular member')
        need(stat.S_IFMT(row.external_attr>>16) in (0,stat.S_IFREG) and row.file_size<=1<<20,'bounded regular member')
        data=archive.read(row);need(len(data)==row.file_size,'complete CRC-checked member');files[row.filename]=data
prefix='hepta-act-stdlib-environment-probe-r0-53319279721-1/';boot='hepta-act-stdlib-environment-probe-r0-53319279721-1-bootstrap/'
need(all(k.startswith(prefix) or k.startswith(boot) for k in files),'closed original outer roots')
members={k[len(prefix):]:v for k,v in files.items() if k.startswith(prefix)}
status=json.loads(files[boot+'STATUS_BEFORE_UPLOAD.json'])
need(status=={'ORIGINAL_OUTCOME':'success','CHECKOUT_OUTCOME':'success','ADMIT_OUTCOME':'success','OBSERVE_OUTCOME':'failure','COLLECT_OUTCOME':'failure'},'actual step outcomes despite continue-on-error')
need(all(x['status']=='completed' for x in job['steps']),'terminal original steps')
need(next(x for x in job['steps'] if x['name']=='Preserve actual guard outcome')['conclusion']=='failure','overall failure preserved')
manifest_raw=members['evidence/original_inputs/CAPSULE_MANIFEST.json'];manifest=json.loads(manifest_raw)
need(pin(manifest_raw)=={'bytes':2082,'sha256':'0bece1d40c538c4953a2fbeb7ac10c33b44bca98ba20f38a3ca2a23999e07f2c'},'reviewed R70 capsule')
need(len(manifest['files'])==9,'complete frozen input list')
for row in manifest['files']:
    name=row['path'];data=members['evidence/original_inputs/'+name]
    need(pin(data)=={k:row[k] for k in ('bytes','sha256')},'whole frozen source '+name)
    published=Path('/tmp/hepta-a77714-r35/public_payloads/research/cell_system_review_20261231/act_stdlib_environment_probe_r0')/name
    need(published.read_bytes()==data,'source equals full R70 remote readback '+name)
environment=json.loads(members['evidence/ENVIRONMENT_BEFORE.private.json']);failure=json.loads(members['evidence/STDLIB_INVENTORY_FAILURE.private.json']);result=json.loads(members['evidence/PROBE_RESULT.json'])
need(environment['actions']['GITHUB_SHA']==head and environment['actions']['GITHUB_RUN_ID']==str(run['id']) and environment['actions']['GITHUB_RUN_ATTEMPT']=='1','observation identity')
need(environment['python_resolved']=='/usr/bin/python3.12' and environment['python_version'].startswith('3.12.3 ') and environment['stdlib_roots']==['/usr/lib/python3.12'],'actual system interpreter')
need(failure['qualification_accepted'] is False and failure['phase']=='environment_only_new_observation','rejected new observation')
trigger=failure['trigger'];seen=failure['complete_prefix']
need(trigger['error_code']=='FILE_NOT_REGULAR' and trigger['operation']=='ordinary_file_guard' and trigger['path']=='/usr/lib/python3.12/sitecustomize.py','precise original rejection')
need(trigger['lstat_before']['file_type']=='symlink' and stat.S_ISLNK(trigger['lstat_before']['mode']) and trigger['lstat_before']['size']==32 and trigger['opened_fd'] is None and trigger['bytes_read']==0,'unfollowed original symlink')
need(len(seen)==failure['complete_prefix_count']==21 and sum(x['bytes'] for x in seen)==failure['used_bytes']==555371,'complete original scanned prefix')
need(failure['remaining_bytes']==201326592-555371 and failure['limits']=={'aggregate_bytes':201326592,'files':4096,'follow_links':False,'ordinary_files_only':True},'unchanged limit and remaining capacity')
need(result['guard_accepted'] is False and result['source_after_equal'] is True and result['old_run_cause_proved'] is False and result['failure']['message']=='bounded ordinary file','observed original guard result')
need(all(result[k]==0 for k in ('candidate_calls','official_functions','Rust','native','owner')),'zero candidate and owner entries reported')
need(type(result['elapsed_seconds']) is float and math.isfinite(result['elapsed_seconds']) and 0<=result['elapsed_seconds']<45,'bounded original elapsed')
missing=('PROBE_EXIT_CODE.txt','STDLIB_PROBE_RAW.zip','STDLIB_PROBE_CLOSED.json','evidence/COLLECTION_STATE.json','evidence/original_streams/PROBE_EXIT_CODE.txt')
need(all(k not in members for k in missing),'missing original closure outputs preserved')
log=inputs['original_job.log'].decode()
need('shell: /usr/bin/bash --noprofile --norc -e -o pipefail {0}' in log and 'Run set -uo pipefail' in log,'actual inherited errexit mode')
need('ValueError: guard rejection is not a successful process' in log and log.count('Process completed with exit code 1.')>=3,'original rejection and collector failure')
need(members['probe.stdout']==members['evidence/original_streams/probe.stdout'] and members['probe.stderr']==members['evidence/original_streams/probe.stderr']==b'','original full streams')
need(json.loads(members['probe.stdout'])=={'guard_accepted':False,'rows':None,'new_observation':True},'original stdout result')
for p in paths: need(p.read_bytes()==inputs[p.name],'unchanged saved input')
report={'schema':'hepta.act.failed-stdlib-probe.saved-review.r0','saved_evidence_review':'passed','original_guard_accepted':False,'original_collector_complete':False,'original_workflow_conclusion':'failure','run_id':run['id'],'job_id':job['id'],'artifact_id':artifact['id'],'head':head,'outer_archive':outer_pin,'original_outer_members':37,'original_input_files':9,'actual_outcomes':status,'trigger':{'path':trigger['path'],'type':'symlink','link_stat_bytes':32,'link_target_unobserved':True,'error_code':trigger['error_code'],'bytes_read':0},'scanned_prefix_files':21,'scanned_prefix_bytes':555371,'guard_capacity_bytes':201326592,'guard_remaining_bytes':failure['remaining_bytes'],'original_observation_wall_seconds':result['elapsed_seconds'],'missing_original_collector_outputs':list(missing),'old_R1_cause_proved':False,'new_probe_native_owner_or_reference_calls':0,'checks_before_report':CHECKS,'reader_wall_seconds':time.monotonic()-START,'reader_CPU_seconds':time.process_time(),'reader_peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
result_pin=save(out/'RESULT.json',report)
save(out/'CLOSED.json',{'result':result_pin,'reader':pin(inputs[Path(__file__).name]),'original_failed_execution_unchanged':True,'new_probe_calls':0})
print(json.dumps({'saved_review':'passed','checks':CHECKS,'original_guard_accepted':False,'original_collector_complete':False,'result':result_pin},sort_keys=True))
