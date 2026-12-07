"""Submit declared shards in order; stop on refusal or indeterminate effects."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time


root = Path('/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2')
source = root/'confirmation_sources/REQUESTS.json'
requests = json.loads(source.read_text())
assert requests['global_seal_sha256'] == '69dd656ae70f44e40f7d5835e717176839098a23c26c3c45a6379aa028569487'
remaining = requests['requests'][2:]
assert [row['seed'] for row in remaining] == [860209,860213,860221,860239]
output = root/'remaining_submission_v1'
output.mkdir(exist_ok=False)
cli = '/home/qian-qi/.local/bin/hepta-compute'
for row in remaining:
    assert hashlib.sha256(Path(row['source']).read_bytes()).hexdigest() == row['source_sha256']
    for phase in ['plan','execute']:
        command = [cli, phase, '--request-id',row['request_id']]
        if phase == 'plan':
            command += ['--source',row['source'], '--provider','kaggle','--account','qiqian',
                        '--accelerator','cpu','--timeout','1800',
                        '--artifact','result.json','--artifact','evidence.tar.gz']
        started = time.time()
        try:
            done = subprocess.run(command, text=True, capture_output=True, timeout=150)
        except subprocess.TimeoutExpired as error:
            record = {'seed':row['seed'], 'phase':phase, 'command':command,
                      'error':'CLI_TIMEOUT_ORIGINAL_IDENTITY_MUST_BE_INSPECTED',
                      'started_unix':started, 'ended_unix':time.time(),
                      'stdout':(error.stdout or b'').decode() if isinstance(error.stdout,bytes) else error.stdout,
                      'stderr':(error.stderr or b'').decode() if isinstance(error.stderr,bytes) else error.stderr}
            (output/f"{row['seed']}_{phase}.json").write_text(json.dumps(record,indent=2)+'\n')
            print(json.dumps({k:v for k,v in record.items() if k not in ['stdout','stderr','command']}),flush=True)
            raise SystemExit(2)
        record = {'seed':row['seed'], 'phase':phase, 'command':command, 'exit_code':done.returncode,
                  'started_unix':started, 'ended_unix':time.time(), 'stdout':done.stdout, 'stderr':done.stderr}
        (output/f"{row['seed']}_{phase}.json").write_text(json.dumps(record,indent=2)+'\n')
        try:
            value = json.loads(done.stdout)
        except json.JSONDecodeError:
            print(json.dumps({'seed':row['seed'],'phase':phase,'error':'INDETERMINATE_OUTPUT_INSPECT_ORIGINAL'}),flush=True)
            raise SystemExit(2)
        result = value.get('result',{})
        observation = result.get('receipts',{}).get('observation',{})
        print(json.dumps({'seed':row['seed'],'phase':phase,'ok':value.get('ok'),
                          'state':result.get('state'),'error':value.get('error'),
                          'provider_request_id':result.get('provider_request_id'),
                          'kernel_id':observation.get('kernel_id'),
                          'notebook_ref':observation.get('notebook_ref'),
                          'notebook_version':observation.get('notebook_version')}),flush=True)
        if done.returncode or not value.get('ok'):
            raise SystemExit(1)
        allowed = ['PLANNED'] if phase == 'plan' else ['RUNNING','REMOTE_TERMINAL']
        if result.get('state') not in allowed:
            raise SystemExit(2)
print(json.dumps({'all_four_original_requests_submitted':True}),flush=True)
