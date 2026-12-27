"""Audit both existing checkpoints once in the original Actor environment."""
from pathlib import Path
import datetime,hashlib,json,os,resource,subprocess,sys,time,zipfile
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,msg):
    if not ok:raise ValueError(msg)
def raw_json(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()+b'\n'
def put(path,b):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def read_pin(path,pin):
    b=Path(path).read_bytes();need((len(b),sha(b))==(pin['bytes'],pin['sha256']),str(path)+' exact pin');return b
def main():
    need(len(sys.argv)==3,'review manifest and SHA')
    raw=Path(sys.argv[1]).read_bytes();need(sha(raw)==sys.argv[2],'frozen review manifest')
    m=json.loads(raw);root=Path(m['execution_root']);read_pin(__file__,m['launcher'])
    for name,pin in m['files'].items():read_pin(root/name,pin)
    need(m['arms']==['direct','autograd2048'],'both fixed endpoints')
    put(root/'LAUNCH_CLAIM.json',raw_json({'manifest_sha256':sys.argv[2],'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'prior_desktop_planning':'PAUSED_DO_NOT_RUN'}))
    env=os.environ.copy()
    for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):env[k]='1'
    env['PYTHONDONTWRITEBYTECODE']='1'
    observed=json.loads(read_pin(root/'OBSERVED_RESULTS_RECOVERY.json',m['files']['OBSERVED_RESULTS_RECOVERY.json']))
    receipts=[]
    for mode in m['arms']:
        arm=root/mode;binding=m['bindings'][mode];protocol_path=arm/'AUDIT_PROTOCOL_FROZEN.json'
        protocol_raw=read_pin(protocol_path,m['files'][mode+'/AUDIT_PROTOCOL_FROZEN.json']);p=json.loads(protocol_raw)
        need(p['execution_stage']=='original_platform_fixed_endpoint_audit_only','audit-only protocol')
        need(p['execution_root']==str(arm),'exact execution root')
        original=read_pin(arm/'imported_planning/ORIGINAL_PROTOCOL_FROZEN.json',m['files'][mode+'/imported_planning/ORIGINAL_PROTOCOL_FROZEN.json'])
        need(sha(original)==binding['original_planning_protocol_sha256'],'original planning protocol')
        plan_raw=read_pin(arm/'imported_planning/OBSERVED_PLAN_RESULT_RESERIALIZED.json',m['files'][mode+'/imported_planning/OBSERVED_PLAN_RESULT_RESERIALIZED.json'])
        plan=json.loads(plan_raw);need(plan==observed[mode]['PLAN_RESULT'],'full observed original result content')
        need(plan['mode']==mode and plan['candidate_sha256']==binding['candidate_sha256'] and plan['protocol_sha256']==binding['original_planning_protocol_sha256'],'frozen candidate and plan')
        need(plan['planning_gate'] is (mode=='autograd2048'),'permanent original gates')
        candidate=read_pin(arm/'imported_planning/CANDIDATE_FROZEN.safetensors',m['files'][mode+'/imported_planning/CANDIDATE_FROZEN.safetensors'])
        freeze=read_pin(arm/'imported_planning/CANDIDATE_FREEZE.json',m['files'][mode+'/imported_planning/CANDIDATE_FREEZE.json'])
        need(sha(candidate)==binding['candidate_sha256'] and json.loads(freeze)['sha256']==sha(candidate),'candidate/freeze binding')
        out=arm/'output';out.mkdir(exist_ok=False)
        put(out/'CANDIDATE_FROZEN.safetensors',candidate);put(out/'CANDIDATE_FREEZE.json',freeze);put(out/'PLAN_RESULT.json',plan_raw)
        put(arm/'PLAN_PROVENANCE.json',raw_json({'original_result_source':'OBSERVED_RESULTS_RECOVERY.json; full parsed content observed before first workspace loss, reserialized for unchanged auditor interface',
            'original_result_bytes_recovered':False,'original_planning_gate':plan['planning_gate'],'candidate_bytes_exact_original_SHA':True,
            'new_planning_run':False,'original_timing_and_trajectory_not_restored_by_replay':True}))
        for name,pin in p['source_pins'].items():read_pin(arm/name,pin)
        def limits():
            n=p['limits']['audit_cpu_seconds'];resource.setrlimit(resource.RLIMIT_CPU,(n,n))
            n=p['limits']['address_space_bytes'];resource.setrlimit(resource.RLIMIT_AS,(n,n))
        cmd=[p['python_executable'],'-B',str(arm/'source/verify_full161.py'),'--protocol',str(protocol_path),'--protocol-sha256',sha(protocol_raw)]
        start=time.monotonic();utc=datetime.datetime.now(datetime.timezone.utc).isoformat()
        with (arm/'AUDIT_STDOUT.log').open('xb') as log:
            proc=subprocess.Popen(cmd,cwd=arm,env=env,stdout=log,stderr=subprocess.STDOUT,preexec_fn=limits)
            try:code=proc.wait(timeout=p['limits']['audit_supervisor_wall_seconds']);state='exited'
            except subprocess.TimeoutExpired:proc.kill();code=proc.wait();state='wall_timeout'
        receipt={'mode':mode,'state':state,'exit_code':code,'started_utc':utc,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
                 'wall_seconds':time.monotonic()-start,'command':cmd,'limits':{'CPU_soft_hard':[p['limits']['audit_cpu_seconds']]*2,
                 'wall':p['limits']['audit_supervisor_wall_seconds'],'AS':p['limits']['address_space_bytes']},'new_solver':0,'new_backward':0,
                 'permanent_original_planning_gate':plan['planning_gate']}
        put(arm/'AUDIT_EXECUTION_RECEIPT.json',raw_json(receipt));receipts.append(receipt)
        manifest={'files':[{'path':str(f.relative_to(arm)),'bytes':f.stat().st_size,'sha256':sha(f.read_bytes())}
            for f in sorted(arm.rglob('*')) if f.is_file()]}
        put(arm/'AUDIT_COMPLETE_MANIFEST.json',raw_json(manifest))
        critical=arm/'AUDIT_CRITICAL.private.zip'
        with zipfile.ZipFile(critical,'x',compression=zipfile.ZIP_DEFLATED) as z:
            names=['AUDIT_PROTOCOL_FROZEN.json','AUDIT_EXECUTION_RECEIPT.json','AUDIT_COMPLETE_MANIFEST.json','AUDIT_STDOUT.log','PLAN_PROVENANCE.json',
                   'output/RESULT.json','output/FULL_ACTOR_FINITE_GRAPH_RESULT.json','output/AUDIT_NUMERIC_PROFILE.json','output/AUDIT_READ_LEDGER.json',
                   'output/CANDIDATE_FREEZE.json','output/PLAN_RESULT.json','output/AUDIT_PROGRESS.jsonl','OUTPUT_MANIFEST.json']
            for name in names:
                if (arm/name).is_file():z.write(arm/name,name)
        blob=critical.read_bytes()
        summary={'mode':mode,'receipt':receipt,'critical_archive':{'path':str(critical),'bytes':len(blob),'sha256':sha(blob)}}
        if (out/'RESULT.json').is_file():summary['result']=json.loads((out/'RESULT.json').read_bytes())
        print(json.dumps(summary,sort_keys=True),flush=True)
    put(root/'PAIR_AUDIT_EXECUTION_RECEIPTS.json',raw_json({'receipts':receipts,'new_solver':0,'new_backward':0,'new_worlds':0,
       'scope':'Exposed design161 only; two laws paired within world; no new holdout generated or read.'}))
    return 0
if __name__=='__main__':sys.exit(main())
