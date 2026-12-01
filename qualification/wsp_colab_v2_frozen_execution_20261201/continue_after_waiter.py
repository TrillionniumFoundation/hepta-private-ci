"""Recover one completed original job, then observe each remaining dispatch once."""
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import time

import controller as original

ROOT=original.ROOT
KEY=original.KEY
EXISTING='ef23756a-8c09-47a5-b5cd-f658df5d926c'


def stopped_identity(value, submitted):
    for key in ('job_id','payload_sha256','code_sha256','endpoint','kernel_id','session_id'):
        assert value[key]==submitted[key], 'Original job identity mismatch'
    receipt=value.get('cloud_receipt')
    if value.get('state') not in ('succeeded','failed','cancelled','timed_out'):
        return False
    assert isinstance(receipt,dict) and value['cloud_execution_stopped'] is True
    assert receipt['cloud_execution_stopped'] is True and receipt['cloud_process_group_alive'] is False
    for key in ('job_id','payload_sha256','endpoint','kernel_id','session_id'):
        assert receipt[key]==submitted[key]
    return True


def run_and_observe(prefix, submitted):
    step=ROOT/'steps'/(prefix+'-run-observed');step.mkdir(mode=0o700,parents=True,exist_ok=False)
    assert not (ROOT/'steps'/(prefix+'-run')).exists()
    args=['--provision-key',KEY,'run','run','--job-id',submitted['job_id']]
    original.document(step/'ADMITTED.json',{'arguments':args,'run_dispatch_attempts':1,'automatic_retry':False})
    deadline=time.monotonic()+700
    with (step/'stdout.original').open('xb') as stdout,(step/'stderr.original').open('xb') as stderr:
        process=subprocess.Popen([original.VENv,'-B',str(original.LAUNCHER),'tomas',*args],stdout=stdout,stderr=stderr,start_new_session=True)
        original.document(step/'HOST_WAITER.json',{'pid':process.pid,'host_process_group':process.pid})
        terminal=None
        for observation in range(32):
            if time.monotonic()>=deadline:break
            if observation:time.sleep(10)
            status_args=['--provision-key',KEY,'run','status','--job-id',submitted['job_id']]
            call=subprocess.run([original.VENv,'-B',str(original.LAUNCHER),'tomas',*status_args],capture_output=True,timeout=min(90,max(1,int(deadline-time.monotonic()))))
            original.publish(step/f'observe_{observation:02}.stdout.original',call.stdout)
            original.publish(step/f'observe_{observation:02}.stderr.original',call.stderr)
            original.document(step/f'observe_{observation:02}.exit.json',{'returncode':call.returncode})
            if call.returncode!=0:continue
            value=json.loads(call.stdout)
            if 'error' in value:continue
            if stopped_identity(value,submitted):terminal=value;break
        if terminal is None:
            original.document(step/'REMOTE_STATE_UNRESOLVED.json',{'original_run_replay_forbidden':True,'host_waiter_exit':process.poll()})
            raise RuntimeError('No identity-bound remote terminal proof')
        original.document(step/'REMOTE_STOP_PROOF.json',terminal)
        terminated=False
        if process.poll() is None:
            # The original remote job has already stopped. This is only our own
            # host observation process, and its original run is never repeated.
            os.killpg(process.pid,signal.SIGTERM);terminated=True
            try:process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=10)
        else:process.wait()
        stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
        original.document(step/'HOST_WAITER_FINISHED.json',{'returncode':process.returncode,'terminated_only_after_remote_stop_proof':terminated,'remote_job_id':submitted['job_id'],'remote_payload_execution_started':terminal['cloud_receipt'].get('execution_started') is True})
    print(json.dumps({'batch':prefix,'original_remote_job_terminal':terminal['state'],'host_waiter_terminated_after_remote_stop_proof':terminated}),flush=True)
    return terminal


def fetch(batch, submitted):
    prefix=f'b{batch:02}';folder=ROOT/'batches'/prefix
    folder.mkdir(mode=0o700,parents=True,exist_ok=False)
    names=['BATCH_TRANSPORT.json']+[f'part_{i:02}.bin' for i in range(8)]
    for i,name in enumerate(names):
        result=original.invoke(prefix+f'-fetch-{i:02}',['--provision-key',KEY,'run','fetch','--job-id',submitted['job_id'],'--artifact',name,'--destination',str(folder/name)])
        assert result['verified'] and result['job_id']==submitted['job_id'] and result['artifact']==name
    return original.verify_batch(batch,folder)


def main():
    os.umask(0o077)
    os.environ['XDG_RUNTIME_DIR']='/run/user/1000'
    os.environ['DBUS_SESSION_BUS_ADDRESS']='unix:path=/run/user/1000/bus'
    assert hashlib.sha256((ROOT/'controller.py').read_bytes()).hexdigest()=='819a8de6bc8a04f0b6cca07bf2dc5b5e84c3b4e7f6d410fb6df56d09cee05130'
    pins=json.loads((ROOT/'SOURCE_PINS.json').read_text())
    for name,pin in pins.items():
        raw=(ROOT/name).read_bytes();assert len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256']
    owner=json.loads((original.INPUT_ROOT/'SCIENCE_EXECUTION_OWNER.json').read_text())
    assert owner['owner']=='neuron_audit' and owner['venue']=='Colab/tomas/v2' and owner['provision_key']==KEY
    assert owner['input_sha256']==original.WHOLE_SHA and owner['seeds_sha256']==original.SEEDS_SHA
    original.document(ROOT/'CONTINUATION_STARTED_v1.json',{'existing_original_job':EXISTING,'new_allocation':False,'science_replays':0})
    b00=ROOT/'batches/b00';first=json.loads((b00/'COMPLETE_READBACK.json').read_text())
    assert first['worlds']==64 and hashlib.sha256((b00/'SCIENTIFIC_RAW.zip').read_bytes()).hexdigest()==first['raw_zip_sha256']
    submitted=json.loads((ROOT/'steps/b01-submit/stdout.original').read_text())
    assert submitted['job_id']==EXISTING
    terminal=original.invoke('b01-original-recovery-status',['--provision-key',KEY,'run','status','--job-id',EXISTING])
    assert stopped_identity(terminal,submitted)
    results=[first,fetch(1,submitted)]
    bootstrap=(ROOT/'batch_bootstrap_parts.py').read_text()
    for batch in range(2,8):
        prefix=f'b{batch:02}';job_key=f'{KEY}-{prefix}'
        code='BATCH_INDEX='+str(batch)+'\n'+bootstrap;path=ROOT/f'{prefix}.code.py'
        compile(code,str(path),'exec');original.publish(path,code.encode())
        args=['--provision-key',KEY,'run','submit','--key',job_key,'--code-file',str(path),'--wall-seconds','600']
        for name in ['BATCH_TRANSPORT.json']+[f'part_{i:02}.bin' for i in range(8)]:args+=['--artifact',name]
        submitted=original.invoke(prefix+'-submit',args)
        assert submitted['state']=='queued' and submitted['submit_attempts']==0 and submitted['code_sha256']==hashlib.sha256(code.encode()).hexdigest()
        run_and_observe(prefix,submitted)
        results.append(fetch(batch,submitted))
    original.document(ROOT/'ALL_BATCHES_COMPLETE.json',{'status':'ALL_512_FROZEN_WORLDS_FULL_RAW_READBACK','venue':'Colab/tomas/v2','input_sha256':original.WHOLE_SHA,'batches':results,'original_b01_recovered_without_replay':True})


if __name__=='__main__':
    try:main()
    except BaseException as error:
        record={'status':'CONTINUATION_STOPPED_NO_AUTOMATIC_REPLAY','error_type':type(error).__name__,'original_execution_preserved':True}
        if not (ROOT/'CONTINUATION_STOPPED_v1.json').exists():original.document(ROOT/'CONTINUATION_STOPPED_v1.json',record)
        print(json.dumps(record),flush=True);raise SystemExit(2)
