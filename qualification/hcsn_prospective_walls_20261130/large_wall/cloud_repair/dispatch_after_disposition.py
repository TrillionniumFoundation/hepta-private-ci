"""One dependent, single-owner HeptaRuntime workflow. Never starts another request if effects are uncertain."""
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

STATE=Path('/home/qian-qi/.local/state')
ROUTER='/home/qian-qi/.local/bin/hepta-compute'
OLD='hcsn-037661-wikitext-four-layer-strict-wall10m'
NEW='hcsn-037661-wikitext-wall10m-four-arm-files-v2'
JOB='edce70ea-881c-42f5-85f1-4d89f50f9650'
SOURCE=STATE/'hcsn-037661-wall10m-four-arm-files-v2.py'
SOURCE_SHA='94f342a43ed5b4beb7071c6c9c5f622124e58767be1f4ae8fff0d7da349a41a4'
STEPS=STATE/'hcsn-037661-wall10m-v2-control'
OUTPUTS=('result.json','full.pt','transformer.pt','off.pt','lif.pt')

def put(name,value):
    out=STEPS/(name+'.json');temp=out.with_suffix('.tmp')
    temp.write_text(json.dumps(value,indent=2)+'\n');temp.replace(out)

def run(label,*args):
    cmd=[ROUTER,*args]
    put(label+'-intent',dict(utc=datetime.now(timezone.utc).isoformat(),argv=cmd))
    proc=subprocess.run(cmd,capture_output=True,text=True)
    try: value=json.loads(proc.stdout)
    except ValueError: value={'ok':False,'error':{'code':'NON_JSON_ROUTER_STDOUT'}}
    put(label+'-response',value)
    data=value.get('result',{});code=(value.get('error') or {}).get('code')
    print(label,value.get('ok'),data.get('state'),code,flush=True)
    return data,code

def timepoint(x):return datetime.fromisoformat(x).timestamp()

def original_terminal(row):
    return (row.get('request_id')==OLD and row.get('adapter_job_id')==JOB and
            row.get('outcome',{}).get('compute_succeeded') is False and
            row.get('receipts',{}).get('observation',{}).get('cloud_execution_stopped') is True and
            row.get('outputs',{}).get('missing_expected_artifacts')==['result.json'])

def disposed(row):
    d=row.get('reservation_retirement',{})
    return original_terminal(row) and ((d.get('original_request_must_not_be_replayed') is True and
           d.get('evidence',{}).get('execution_history')=='previously_terminal_outputs_retained') or
           (row.get('state')=='COLLECTED' and row.get('effects',{}).get('release',{}).get('status')=='confirmed'))

def main():
    os.umask(0o077);STEPS.mkdir(mode=0o700,exist_ok=True)
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==SOURCE_SHA
    # Never create a second plan or execute intent if a prior invocation may have dispatched.
    assert not (STEPS/'plan-intent.json').exists()
    row,err=run('inspect-original','inspect','--request-id',OLD)
    if not original_terminal(row):raise RuntimeError('Original outcome and retained artifacts are not verified: '+str(err))
    if not disposed(row):
        effects=row['effects'];eligible_at=max(max(timepoint(v['at']) for v in effects.values())+3600,
                                              timepoint(effects['run']['at'])+row['intent']['timeout']+3600)+12
        print('awaiting official absence-retirement window at',datetime.fromtimestamp(eligible_at,timezone.utc).isoformat(),flush=True)
        while eligible_at>time.time():time.sleep(min(55,eligible_at-time.time()))
        for trial in range(3):
            row,err=run('retire-original-'+str(trial),'inspect','--request-id',OLD)
            if disposed(row):break
            row,err=run('collect-original-'+str(trial),'collect','--request-id',OLD,'--max-bytes','67108864')
            if disposed(row):break
            if trial<2:time.sleep(45)
    if not disposed(row):raise RuntimeError('Original resource disposition unconfirmed; new plan withheld')
    assessment,err=run('capacity','evaluate','--accelerator','T4','--timeout','600','--json')
    options=[c for c in assessment.get('candidates',[]) if c['provider']=='colab' and c['ready'] and c.get('active_runtime_count')==0]
    if not options:raise RuntimeError('No independently ready empty Colab profile for the new four-arm protocol')
    original_account=row['account'];selected=next((c for c in options if c['account']==original_account),options[0])
    # This is the only initial provider selection or reservation for the corrected source.
    args=['plan','--request-id',NEW,'--source',str(SOURCE),'--provider','colab','--account',selected['account'],'--accelerator','T4','--timeout','600']
    for name in OUTPUTS:args+=['--artifact',name]
    plan,err=run('plan',*args)
    if plan.get('request_id')!=NEW or plan.get('intent',{}).get('source_sha256')!=SOURCE_SHA:raise RuntimeError('Fresh plan failed to bind the intended source: '+str(err))
    if plan.get('state') not in ('PLANNED','RESERVED'):raise RuntimeError('Plan not executable: '+str(plan.get('state')))
    run('execute','execute','--request-id',NEW)
    # A response requiring reconciliation must retain the same identity and owner; the active investigator resumes it.
    row,err=run('inspect-after-execute','inspect','--request-id',NEW)
    if row.get('state')=='REMOTE_TERMINAL':run('collect-corrected','collect','--request-id',NEW,'--max-bytes','100663296')

if __name__=='__main__':main()
