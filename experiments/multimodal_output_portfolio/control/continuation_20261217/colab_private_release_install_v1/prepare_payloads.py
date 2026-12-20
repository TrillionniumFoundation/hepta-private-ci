"""Pure byte/JSON preparation of reviewed requests; does not invoke their executables."""
import base64
import hashlib
import json
import re
from pathlib import Path

BASE = Path('/workspace/scratch/722d298732ac/.audit_tmp/colab_private_inputs_v1')
OUT = Path('/workspace/scratch/722d298732ac/.audit_tmp/colab_private_release_install_v1')
HOME = '/home/qian-qi'
TASK = HOME + '/HeptaRuntimeTasks/ndu-colab-private-release-install-v1'
PROBE = HOME + '/HeptaRuntimeTasks/ndu-colab-private-roundtrip-v1'
PYTHON = '/usr/bin/python3.14'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode() + b'\n'


def save(name, value):
    raw = value if isinstance(value, bytes) else canonical(value)
    (OUT / name).write_bytes(raw)
    return raw


def identity(raw):
    return {'bytes': len(raw), 'sha256': sha(raw),
            'git_blob_computed_not_yet_published': hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()}


plan_raw = (BASE / 'INSTALL_COPY_PLAN.json').read_bytes()
plan = json.loads(plan_raw)
rows = plan['copies']
roots = [HOME + '/.hepta-colab-releases/private-inputs-process-v1',
         HOME + '/.hepta-colab-releases/private-inputs-process-control-v1',
         HOME + '/.hepta-kaggle-adoption-releases/v14-colab-private-inputs-process-v1',
         HOME + '/.hepta-colab-releases/private-inputs-process-dispatch-v1']
live = [HOME + '/.local/bin/hepta-colab-account', HOME + '/.config/hepta-colab/release-map.json',
        HOME + '/.local/bin/hepta-compute']
blobs = {}
for row in rows:
    if row['source_kind'] == 'prepared_local_postimage':
        raw = Path(row['source']).read_bytes()
        assert sha(raw) == row['sha256']
        blobs[row['sha256']] = {'bytes': len(raw), 'data_base64': base64.b64encode(raw).decode()}
preimages = []
preimage_files = [('hepta-colab-account', live[0], False, '94fc7230dac4c835ec0f92427bfddeab02802c6f'),
                 ('release-map.json', live[1], True, 'c86124f03985e015d412ba2013eb2315c965ae28'),
                 ('hepta-compute', live[2], False, '8f6a2a547da5c005a1fb036445a429c502c1ee3f'),
                 ('runtime-files.json', HOME + '/.hepta-kaggle-adoption-releases/v13-colab-collection-decoupled-7201/runtime-files.json', False,
                  '62f08c2f9fbf58779b4181c2eb985003c5ab80ea')]
for name, path, private, git_blob in preimage_files:
    raw = (BASE / 'preimage' / name).read_bytes()
    assert identity(raw)['git_blob_computed_not_yet_published'] == git_blob
    preimages.append({'path': path, 'private': private, 'bytes': len(raw), 'sha256': sha(raw), 'published_git_blob': git_blob})
config = {'schema': 'hepta-colab-private-release-install-v1',
          'frozen_package_git_blob': '74a4871feadf3584ee14bcf3b920feefa710d03b',
          'copy_plan_sha256': sha(plan_raw), 'release_roots': roots, 'out_root': TASK,
          'activation_order': live, 'copies': rows, 'blobs': blobs, 'preimages': preimages,
          'dispatcher_sha256': sha((BASE / 'postimage/release_dispatcher.py').read_bytes())}
config_raw = save('INSTALL_INPUT.json', config)
assert len(config_raw) < 1 << 20
installer = (OUT / 'install_release.py').read_bytes()
save('INSTALL_CREATE.json', {'host': 'rog', 'path': TASK + '.py', 'expected_version': 'absent',
                             'data_base64': base64.b64encode(installer).decode()})
process = {'host': 'rog', 'executable': PYTHON,
           'args': ['-I', '-S', '-B', '-u', TASK + '.py', sha(installer), sha(config_raw)],
           'cwd': HOME + '/HeptaRuntimeTasks', 'idempotency_key': 'ndu-colab-private-release-install-v1',
           'timeout_seconds': 60, 'memory_max_bytes': 256 << 20, 'cpu_quota_percent': 100,
           'nice': 15, 'stdin': config_raw.decode()}
save('INSTALL_PROCESS.json', process)
switches = []
for index, path in enumerate(live, 1):
    row = next(r for r in rows if r['destination'] == path)
    old = next(r for r in preimages if r['path'] == path)
    new = dict(blobs[row['sha256']], sha256=row['sha256'])
    switches.append({'path': path, 'old': old, 'new': new,
                     'staged_path': TASK + '/activation_candidates/' + str(index) + '-' + Path(path).name})
binding = {'schema': 'hepta-colab-private-activation-binding-v1', 'host': 'rog',
           'installer_source_sha256': sha(installer), 'installer_input_sha256': sha(config_raw),
           'switches': switches,
           'execution_authority': 'ROOT only after complete normal installer result and live preimage review'}
save('ACTIVATION_BINDING.json', binding)
save('ACTIVATION_FILE_INFO_REQUESTS.json', [{'host': 'rog', 'path': path} for path in live])
save('ACTIVATION_OBSERVATIONS.template.json', {
    'schema': 'hepta-colab-private-activation-file-info-v1', 'host': 'rog',
    'origin': 'normal h_file_info; fields copied without version synthesis',
    'files': [{'path': r['path'], 'bytes': r['old']['bytes'], 'sha256': r['old']['sha256'],
               'mode': None, 'version': None} for r in switches]})
save('ACTIVATION_STATUS.json', {'schema': 'hepta-colab-private-activation-status-v1',
     'requests_dispatchable': False, 'reason': 'Fresh normal file_info version/mode and actual successful install receipt are not yet available.',
     'renderer': 'render_activation_requests.py', 'normal_switch_calls_made': 0,
     'historical_versions_not_used_for_dispatch': {
        live[2]: '66306:27741440:468:1797491272618452530:1797491272619452530',
        live[1]: '66306:35603264:12509:1797457497396770214:1797457497399457274'},
     'account_launcher_historical_version': None})

fixture = (b'Hepta declared private roundtrip fixture; synthetic owned bytes.\n' * 66)[:4096]
if len(fixture) < 4096:
    fixture += b'.' * (4096 - len(fixture))
assert len(fixture) == 4096
save('probe_input.bin', fixture)
manifest = {'schema': 'hepta-private-input-manifest-v1', 'owning_task': 'ndu-colab-private-roundtrip-v1',
            'is_private': True, 'license_name': 'synthetic-owned-fixture', 'total_bytes': len(fixture),
            'files': [{'name': 'payload.bin', 'path': PROBE + '.input.bin',
                       'bytes': len(fixture), 'sha256': sha(fixture)}]}
manifest_raw = save('PROBE_PRIVATE_MANIFEST.json', manifest)
probe_path = OUT / 'private_roundtrip_probe.py'
probe_text = probe_path.read_text()
probe_text, n = re.subn(r"^EXPECTED_INPUT_SHA = '[^']+'$", "EXPECTED_INPUT_SHA = '" + sha(fixture) + "'", probe_text, flags=re.M)
assert n == 1
probe_text, n = re.subn(r"^EXPECTED_MANIFEST_SHA = '[^']+'$", "EXPECTED_MANIFEST_SHA = '" + sha(manifest_raw) + "'", probe_text, flags=re.M)
assert n == 1
probe_raw = probe_text.encode()
save('private_roundtrip_probe.py', probe_raw)
for label, path, raw in [('SOURCE', PROBE + '.py', probe_raw), ('INPUT', PROBE + '.input.bin', fixture),
                          ('MANIFEST', PROBE + '.manifest.json', manifest_raw)]:
    save('PROBE_CREATE_' + label + '.json', {'host': 'rog', 'path': path, 'expected_version': 'absent',
                                           'data_base64': base64.b64encode(raw).decode()})
save('PROBE_FILE_INFO_REQUESTS.json', [{'host': 'rog', 'path': p} for p in
                                    [PROBE + '.py', PROBE + '.input.bin', PROBE + '.manifest.json']])
common = {'host': 'rog', 'executable': HOME + '/.local/bin/hepta-compute',
          'cwd': HOME + '/HeptaRuntimeTasks', 'memory_max_bytes': 256 << 20,
          'cpu_quota_percent': 100, 'nice': 15}
args = {'PLAN': ['plan', '--provider', 'colab', '--account', 'sunfo', '--accelerator', 'cpu',
                 '--timeout', '60', '--request-id', 'ndu-colab-private-roundtrip-v1',
                 '--source', PROBE + '.py', '--private-input-manifest', PROBE + '.manifest.json',
                 '--colab-private-inputs-v1', '--artifact', 'PROBE.json', '--artifact', 'roundtrip.bin'],
        'EXECUTE': ['execute', '--request-id', 'ndu-colab-private-roundtrip-v1'],
        'INSPECT': ['inspect', '--request-id', 'ndu-colab-private-roundtrip-v1'],
        'COLLECT': ['collect', '--request-id', 'ndu-colab-private-roundtrip-v1', '--max-bytes', '1048576']}
for phase, values in args.items():
    save('PROBE_' + phase + '_PROCESS.json', common | {'args': values,
         'idempotency_key': 'ndu-colab-private-roundtrip-v1-' + phase.lower(),
         'timeout_seconds': {'PLAN': 180, 'EXECUTE': 600, 'INSPECT': 90, 'COLLECT': 180}[phase]})
save('SOURCE_BINDINGS.json', {'schema': 'hepta-colab-private-install-and-probe-prepared-v1',
     'frozen_release_unchanged': True, 'installer': identity(installer), 'input': identity(config_raw),
     'probe': identity(probe_raw), 'private_fixture': identity(fixture), 'private_manifest': identity(manifest_raw),
     'remote_read_or_write_calls_made': 0, 'cloud_allocation_calls_made': 0,
     'old_context_config_and_credentials_not_packaged': True,
     'sdk_upload_signature_source_not_observed': True})
print(json.dumps({'install_source': identity(installer), 'install_input': identity(config_raw),
                  'probe_source': identity(probe_raw), 'release_files': 46, 'switches': 3,
                  'unchanged_remote_source_paths': len({r['source'] for r in rows if r['source_kind'].startswith('unchanged_')})}, sort_keys=True))
