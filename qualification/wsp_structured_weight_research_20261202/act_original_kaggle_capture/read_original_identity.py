"""Read the one acknowledged Kaggle execution without changing its old ledger.

The exact SaveKernel receipt, account guard, pinned version, private source and
provider ID must all match. Only get/status business RPCs are reachable here.
"""
from pathlib import Path
import copy
import datetime
import hashlib
import json
import os
import runpy
import sys
import time


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_new(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')


started_wall, started_cpu = time.monotonic(), time.process_time()
request_id = 'root-20a6-act-f32-cloud-20261202-v1'
request_dir = Path('/home/qian-qi/.local/state/hepta-kaggle/requests') / request_id
output = Path('/home/qian-qi/.local/state/hepta-compute') / request_id / 'readonly_identity_v1'
output.mkdir(mode=0o700, exist_ok=False)
launcher = Path('/home/qian-qi/.local/share/hepta-kaggle/multiaccount-reservation-retirement-6462/account_launcher.py')
assert sha(launcher.read_bytes()) == '0b1b3c0650b81f33cc0ddcb0ea7f232e0e2004ee87ce49672b94b0ee138f8c70'
ns = runpy.run_path(str(launcher))
config = json.loads(ns['CONFIG'].read_text())
entry, _ = ns['invocation']('tomas', 'batch', [], config)
assert entry['username'] == 'braynttomas'
for key in ('KAGGLE_API_TOKEN', 'KAGGLE_USERNAME', 'KAGGLE_KEY', 'KAGGLE_CONFIG_DIR'):
    os.environ.pop(key, None)
release = Path(ns['RELEASES']['batch'])
assert sha((release / 'kaggle_jobs.py').read_bytes()) == '5d509f9dff6498aadae56527752f70aeede62388f67b5e43605ede88c5fb85ef'
sys.path.insert(0, str(release))
from kaggle_transport import KaggleTransport, AdapterError
from kaggle_jobs import KaggleAdapter, digest, status_name, scrub

KaggleTransport._load_credentials = ns['isolated_oauth_load']
transport = KaggleTransport(timeout=15, credentials_file=entry['credentials_file'], expected_username=entry['username'])
account = transport.account()
assert account['username'] == 'braynttomas' and account['user_id'] == 37790778
record_raw = (request_dir / 'request.json').read_bytes()
record = json.loads(record_raw)
assert record['request_id'] == request_id
assert record['request_nonce'] == 'c02cc5247403e8bdc7e04d1dec5d2e79'
assert record['input_digest'] == 'c59a59d8845dd89c5fe3f6f9d96d93cbd19496d704f5267cb01254931f74a912'
assert record['account']['username'] == account['username'] and record['account']['user_id'] == account['user_id']
assert record['creation_protocol'] == 'SaveKernel.targetless-new-title.v1'
assert record['intent']['is_private'] is True
assert record['intent']['source_sha256'] == '1d109a96ef711cb19bddcc5c65341427afe0d11e26f399fa49a806a4925d268c'
source_raw = (request_dir / 'source.txt').read_bytes()
assert sha(source_raw) == record['intent']['source_sha256']
ack_raw = (request_dir / 'events/000004.json').read_bytes()
ack_event = json.loads(ack_raw)
assert ack_event['kind'] == 'remote_submit_response' and ack_event['sequence'] == 4
index = [item for item in record['events'] if item['sequence'] == 4]
assert len(index) == 1 and digest(ack_event) == index[0]['sha256'] == 'a9b87364def764b03f7b086206d27d8aea66aeeb938e575255e25af92797cb71'
ack = ack_event['payload']
actual_ref = 'braynttomas/hepta-root-20a6-act-f32-c02cc5247403e8bdc7e04d1d'
expected_ref = 'braynttomas/hepta-root-20a6-act-f32--c02cc5247403e8bdc7e04d1d'
assert record['notebook_ref'] == expected_ref
assert ack == {'kernelId': 149151638, 'ref': '/code/' + actual_ref,
               'url': 'https://www.kaggle.com/code/' + actual_ref, 'versionNumber': 1}
bound = copy.deepcopy(record)
bound.update(notebook_ref=actual_ref, notebook_version=1, kernel_id=149151638)
params = KaggleAdapter.ref_params(bound)
assert params == {'user_name': 'braynttomas', 'kernel_slug': actual_ref.split('/')[1], 'version_label': 'v1'}
calls = []
result = dict(schema='hepta.original-kaggle-readonly-identity.v1', request_id=request_id,
              observed_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
              original_execution_proven=False, business_mutations=0, request_ledger_mutations=0,
              source_sha256=sha(source_raw), original_request_sha256=sha(record_raw),
              acknowledgement_bytes_sha256=sha(ack_raw), acknowledgement_event_digest=digest(ack_event),
              acknowledged_kernel_id=149151638, acknowledged_version=1,
              acknowledged_ref=actual_ref, original_expected_ref=expected_ref,
              identity_adjustment='Exact original targetless SaveKernel acknowledgement, not latest-version inference.',
              provider_calls=calls, status='STARTED')
write_new(output / 'ORIGINAL_REQUEST.private.json', record)
write_new(output / 'ORIGINAL_ACKNOWLEDGEMENT.json', ack_event)


class ReadOnlyExactVersion:
    def account(self):
        return transport.account()

    def call(self, action, values):
        assert action in {'get', 'status'} and values == params
        response = transport.call(action, values)
        calls.append({'action': action, 'params': dict(values), 'response_sha256': digest(response)})
        return response


adapter = object.__new__(KaggleAdapter)
adapter.transport = ReadOnlyExactVersion()
try:
    adapter._account_for(bound)
    response = adapter.transport.call('get', params)
    write_new(output / 'PINNED_GET.private.json', response)
    adapter._check_source_identity(bound, response)
    metadata = response['metadata']
    assert metadata.get('title') == expected_ref.split('/')[1]
    adapter._bind_explicit_session(bound, response, 'GetKernel.original_acknowledged_v1')
    state = adapter.transport.call('status', params)
    write_new(output / 'PINNED_STATUS.json', scrub(state))
    adapter._bind_explicit_session(bound, state, 'GetKernelSessionStatus.original_acknowledged_v1')
    result.update(status='PASS_ORIGINAL_ACKNOWLEDGED_IDENTITY', original_execution_proven=True,
                  account_username=account['username'], account_user_id=account['user_id'],
                  pinned_source_bytes=len(response['blob']['source'].encode()),
                  private_confirmed=True, remote_state=status_name(state),
                  kernel_session_id=bound.get('kernel_session_id'),
                  metadata={k: v for k, v in metadata.items() if k in {'ref', 'id', 'title', 'isPrivate', 'currentVersionNumber'}},
                  status_response=scrub(state))
except BaseException as error:
    result.update(status='FAILED_READONLY_IDENTITY', error=type(error).__name__ + ': ' + scrub(str(error))[:1200])
    if isinstance(error, AdapterError):
        result['adapter_error'] = error.as_dict()
finally:
    result['original_ledger_bytes_unchanged'] = (request_dir / 'request.json').read_bytes() == record_raw
    result['owner_cpu_seconds'] = time.process_time() - started_cpu
    result['wall_seconds'] = time.monotonic() - started_wall
    result['output_directory'] = str(output)
    write_new(output / 'RESULT.json', result)
    print(json.dumps(result, sort_keys=True), flush=True)
    if not result['original_execution_proven'] or not result['original_ledger_bytes_unchanged']:
        raise SystemExit(1)
