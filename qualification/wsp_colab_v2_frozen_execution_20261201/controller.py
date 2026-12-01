"""One authorized allocation, immutable parts, exclusive science venue, durable batches."""
import hashlib
import io
import json
import logging
import os
from pathlib import Path
import subprocess
import sys
import time
import zipfile

VENv = '/home/qian-qi/.local/share/hepta-colab/releases/20261107-d2d977949417/venv/bin/python'
RELEASE = Path('/home/qian-qi/.local/share/hepta-colab/releases/20261109-scoped-profiles-v4')
LAUNCHER = RELEASE/'account_launcher.py'
ROOT = Path(__file__).resolve().parent
KEY = 'neuron3fa-confirmb-colab-v2'
INPUT_ROOT = Path('/home/qian-qi/.local/share/hepta-kaggle/workloads/neuron3fa20261201confirmationb')
INPUT = INPUT_ROOT/'Hepta_Analytic_Belief_Cloud_Confirmation_Inputs_20261201.zip'
WHOLE_SHA = '8f08d17f9262fc5036a177cbb5c2b1a5b8fecc6970e7e08db79a4ec5e3c8d967'
SEEDS_SHA = 'e6ae2cd154b315312855ff83c106e814c11d52e827f418f34ec3a94514d49b67'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def publish(path, data):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    assert not path.is_symlink()
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def document(path, value):
    publish(path,(json.dumps(value,indent=2,allow_nan=False)+'\n').encode())


def invoke(step, arguments, timeout=150):
    folder=ROOT/'steps'/step;folder.mkdir(mode=0o700,parents=True,exist_ok=False)
    document(folder/'ADMITTED.json',{'step':step,'arguments':arguments,'attempts':1,'auto_retry':False})
    result=subprocess.run([VENv,'-B',str(LAUNCHER),'tomas',*arguments],capture_output=True,timeout=timeout)
    publish(folder/'stdout.original',result.stdout);publish(folder/'stderr.original',result.stderr)
    document(folder/'EXIT.json',{'returncode':result.returncode})
    assert result.returncode==0, 'Original adapter step did not complete successfully'
    value=json.loads(result.stdout)
    assert 'error' not in value
    print(json.dumps({'step':step,'recorded':True,'state':value.get('state'),'phase':value.get('phase')}),flush=True)
    return value


def verify_batch(batch, folder):
    receipt=json.loads((folder/'BATCH_TRANSPORT.json').read_text())
    assert receipt['batch']==batch and receipt['input_sha256']==WHOLE_SHA
    assert receipt['execution_key']==f'{KEY}-b{batch:02}'
    assert receipt['scientific_request_id']==f'neuron3fa20261201b{batch:02}'
    assert len(receipt['parts'])==8
    parts=[]
    for i,part in enumerate(receipt['parts']):
        assert part['path']==f'part_{i:02}.bin' and part['bytes']<=16*1024*1024
        raw=(folder/part['path']).read_bytes()
        assert len(raw)==part['bytes'] and digest(raw)==part['sha256'];parts.append(raw)
    raw=b''.join(parts)
    assert len(raw)==receipt['archive_bytes'] and digest(raw)==receipt['archive_sha256']
    publish(folder/'SCIENTIFIC_RAW.zip',raw)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        assert archive.testzip() is None
        manifest=json.loads(archive.read('MANIFEST.json'))
        assert manifest['schema']=='hepta-artifact-manifest-v1' and manifest['request_id']==f'neuron3fa20261201b{batch:02}'
        expected=set()
        for member in manifest['files']:
            name=member['path']; p=Path(name)
            assert not p.is_absolute() and '..' not in p.parts and name not in expected
            expected.add(name);payload=archive.read(name)
            assert len(payload)==member['bytes'] and digest(payload)==member['sha256']
        assert set(archive.namelist())==expected|{'MANIFEST.json'}
        assert 'FAILURE.json' not in expected and 'TRANSPORT_FAILURE.json' not in expected
        status=json.loads(archive.read('BATCH_STATUS.json'))
        assert status['status']=='COMPLETE_FROZEN_CLOUD_BATCH' and status['worlds']==64 and status['batch']==batch
        assert status['all_state_structural_gate'] and status['native_matches_oracle_sign_all_words']
        assert status['request_id']==f'neuron3fa20261201b{batch:02}'
        document(folder/'BATCH_STATUS.readback.json',status)
    assert receipt['scientific_success'] is True
    verified={'schema':'hepta-cloud-batch-H-durable-readback-v1','batch':batch,'worlds':64,'files':len(expected),'raw_zip_bytes':len(raw),'raw_zip_sha256':digest(raw),'input_sha256':WHOLE_SHA,'venue':'Colab/tomas/v2','scientific_success':True}
    document(folder/'COMPLETE_READBACK.json',verified)
    print(json.dumps(verified),flush=True)
    return verified


def main():
    os.umask(0o077);logging.disable(logging.CRITICAL)
    os.environ['XDG_RUNTIME_DIR']='/run/user/1000'
    os.environ['DBUS_SESSION_BUS_ADDRESS']='unix:path=/run/user/1000/bus'
    sys.dont_write_bytecode=True
    pins=json.loads((ROOT/'SOURCE_PINS.json').read_text())
    for name,pin in pins.items():
        raw=(ROOT/name).read_bytes();assert len(raw)==pin['bytes'] and digest(raw)==pin['sha256']
    for name,sha in [('account_launcher.py','f4e8a546f22534c1622078b33a4b7114bd77e6a6aa4bcd703f1d0bc721ab5dff'),('manage_colab.py','d6049978a29e03596715174a66c561c5cde94d939ff39688b406aaf517a51cbb'),('hepta_colab.py','df65c50a3e34100c4b24225c2687c656a953ff2752da5a1cf4de3508e93d2a2e')]:
        assert digest((RELEASE/name).read_bytes())==sha
    raw=INPUT.read_bytes();assert len(raw)==2677399 and digest(raw)==WHOLE_SHA
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        assert digest(archive.read('SEEDS.private.bin'))==SEEDS_SHA
    document(ROOT/'CONTROLLER_STARTED.json',{'key':KEY,'input_sha256':WHOLE_SHA,'seeds_sha256':SEEDS_SHA,'scientific_worlds_at_start':0})
    ready=invoke('00-readiness',['manage','readiness'])
    assert ready['authorized'] and ready['can_create']
    created=invoke('01-create',['manage','create','--key',KEY,'--kind','cpu','--shape','standard'])
    assert created['key']==KEY and created['phase']=='runtime_ready' and created['runtime_submit_attempts']==1
    bound=invoke('02-bind',['--provision-key',KEY,'manage','bind','--key',KEY])
    assert bound['key']==KEY and bound['phase']=='bound' and bound['kernel_submit_attempts']==1
    assert bound['endpoint']==created['endpoint'] and bound['owned_kernel'] and bound['owned_runtime']
    # The copied original helper changes only KEY, and resolves ROOT to this v2 directory.
    sys.path.insert(0,str(ROOT))
    import input_transfer_parts
    input_transfer_parts.run()
    verified=json.loads((ROOT/'PARTS_TRANSFER_VERIFIED.json').read_text())
    assert verified['status']=='ALL_41_PARTS_FULL_READBACK_VERIFIED' and len(verified['parts'])==41
    assert verified['archive_sha256']==WHOLE_SHA and verified['scientific_executions']==0
    assert verified['profile_hash']==bound['profile_hash']
    owner={'schema':'hepta-single-scientific-execution-owner-v1','experiment_id':'hepta-native-belief-confirm-20261201-3fa9-cloud-b','owner':'neuron_audit','venue':'Colab/tomas/v2','provision_key':KEY,'input_sha256':WHOLE_SHA,'seeds_sha256':SEEDS_SHA,'profile_hash':bound['profile_hash'],'all_512_presealed':True,'late_carrier_science_forbidden':True}
    document(INPUT_ROOT/'SCIENCE_EXECUTION_OWNER.json',owner)
    results=[]
    bootstrap=(ROOT/'batch_bootstrap_parts.py').read_text()
    for batch in range(8):
        prefix=f'b{batch:02}';job_key=f'{KEY}-{prefix}'
        code='BATCH_INDEX='+str(batch)+'\n'+bootstrap
        code_path=ROOT/f'{prefix}.code.py';publish(code_path,code.encode());compile(code,str(code_path),'exec')
        artifacts=['BATCH_TRANSPORT.json']+[f'part_{i:02}.bin' for i in range(8)]
        arguments=['--provision-key',KEY,'run','submit','--key',job_key,'--code-file',str(code_path),'--wall-seconds','600']
        for artifact in artifacts:arguments+=['--artifact',artifact]
        submitted=invoke(prefix+'-submit',arguments)
        assert submitted['state']=='queued' and submitted['submit_attempts']==0 and submitted['code_sha256']==digest(code.encode())
        job_id=submitted['job_id']
        outcome=invoke(prefix+'-run',['--provision-key',KEY,'run','run','--job-id',job_id],timeout=720)
        assert outcome['state'] in ('succeeded','failed','cancelled','timed_out') and outcome['cloud_execution_stopped']
        folder=ROOT/'batches'/prefix;folder.mkdir(mode=0o700,parents=True,exist_ok=False)
        for i,artifact in enumerate(artifacts):
            fetched=invoke(prefix+f'-fetch-{i:02}',['--provision-key',KEY,'run','fetch','--job-id',job_id,'--artifact',artifact,'--destination',str(folder/artifact)])
            assert fetched['verified'] and fetched['artifact']==artifact and fetched['job_id']==job_id
        results.append(verify_batch(batch,folder))
    document(ROOT/'ALL_BATCHES_COMPLETE.json',{'status':'ALL_512_FROZEN_WORLDS_FULL_RAW_READBACK','venue':'Colab/tomas/v2','input_sha256':WHOLE_SHA,'batches':results})


if __name__=='__main__':
    try:main()
    except BaseException as error:
        # Never print provider exception messages or tracebacks containing credential URLs.
        failure={'status':'CONTROLLER_STOPPED_NO_AUTOMATIC_REPLAY','error_type':type(error).__name__,'venue_claim_exists':(INPUT_ROOT/'SCIENCE_EXECUTION_OWNER.json').exists(),'scientific_result_requires_readback':True}
        if not (ROOT/'CONTROLLER_STOPPED.json').exists():document(ROOT/'CONTROLLER_STOPPED.json',failure)
        print(json.dumps(failure),flush=True)
        raise SystemExit(2)
