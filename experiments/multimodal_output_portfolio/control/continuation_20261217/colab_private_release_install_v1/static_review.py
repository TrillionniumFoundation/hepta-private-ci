"""Pure byte/JSON/syntax checks. No prepared target is imported or run."""
import ast
import base64
import hashlib
import json
from pathlib import Path

B = Path('/workspace/scratch/722d298732ac/.audit_tmp/colab_private_release_install_v1')
F = Path('/workspace/scratch/722d298732ac/.audit_tmp/colab_private_inputs_v1')
checks = []
sha = lambda raw: hashlib.sha256(raw).hexdigest()
canonical = lambda x: json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False).encode() + b'\n'
load = lambda name: json.loads((B / name).read_bytes())


def ck(name, passed):
    checks.append({'name': name, 'passed': bool(passed)})
    if not passed:
        raise AssertionError(name)


for row in json.loads((F / 'DELIVERY.json').read_bytes())['payloads']:
    raw = (F / row['name']).read_bytes()
    ck('frozen74a unchanged ' + row['name'], len(raw) == row['bytes'] and sha(raw) == row['sha256'])
config = load('INSTALL_INPUT.json')
raw = (B / 'INSTALL_INPUT.json').read_bytes()
ck('canonical stdin bounded', canonical(config) == raw and len(raw) <= 1048576)
ck('exact49 copies', config['copies'] == json.loads((F / 'INSTALL_COPY_PLAN.json').read_bytes())['copies']
   and len(config['copies']) == 49)
for root, count in zip(config['release_roots'], (15, 12, 18, 1)):
    ck('root inventory ' + root, sum(r['destination'].startswith(root + '/') for r in config['copies']) == count)
ck('31 remote sources', len({r['source'] for r in config['copies']
   if r['source_kind'] == 'unchanged_deployed_file_with_required_hash'}) == 31)
for row in config['copies']:
    if row['source_kind'] == 'prepared_local_postimage':
        blob = config['blobs'][row['sha256']]
        body = base64.b64decode(blob['data_base64'], validate=True)
        ck('postimage ' + row['destination'], len(body) == blob['bytes'] and sha(body) == row['sha256']
           and body == Path(row['source']).read_bytes())
for row in config['preimages']:
    body = (F / 'preimage' / Path(row['path']).name).read_bytes()
    ck('preimage ' + row['path'], len(body) == row['bytes'] and sha(body) == row['sha256']
       and hashlib.sha1(b'blob ' + str(len(body)).encode() + b'\0' + body).hexdigest() == row['published_git_blob'])
for name in ('install_release.py', 'render_activation_requests.py', 'private_roundtrip_probe.py'):
    tree = ast.parse((B / name).read_bytes(), filename=name)
    ck('AST syntax ' + name, isinstance(tree, ast.Module))
    calls = {ast.unparse(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    imports = [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
    imports += [n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
    ck('stdlib-only import closure ' + name, all(x in {'base64','contextlib','hashlib','json','os',
       'pathlib','pwd','resource','signal','stat','sys','time'} for x in imports))
    ck('no subprocess/network/cloud calls ' + name, not any(
       x.startswith(('subprocess.', 'socket.', 'urllib.', 'tools.')) or x in
       ('exec', 'eval', 'compile', '__import__', 'os.system', 'os.fork', 'os.execv', 'os.execve') for x in calls))
old = (F / 'preimage/release_dispatcher.py').read_text()
new = (F / 'postimage/release_dispatcher.py').read_text()
def defs(text):
    return {n.name: ''.join(text.splitlines(keepends=True)[n.lineno-1:n.end_lineno])
            for n in ast.parse(text).body if isinstance(n, ast.FunctionDef)}
for name in ('_routing_map', '_release_map'):
    ck('dispatcher old-map function unchanged ' + name, defs(old)[name] == defs(new)[name])
oldmap = json.loads((F / 'preimage/release-map.json').read_bytes())
newmap = json.loads((F / 'postimage/release-map.proposed.json').read_bytes())
for key, value in oldmap['job_registry']['releases'].items():
    ck('retained historical mapping ' + key, newmap['job_registry']['releases'][key] == value)
source = (B / 'install_release.py').read_bytes()
process = load('INSTALL_PROCESS.json')
ck('SOURCE stdin argv identities', process['args'] == ['-I','-S','-B','-u',
   '/home/qian-qi/HeptaRuntimeTasks/ndu-colab-private-release-install-v1.py', sha(source), sha(raw)]
   and process['stdin'].encode() == raw)
ck('normal ROG interpreter and resource request', process['host'] == 'rog'
   and process['executable'] == '/usr/bin/python3.14' and process['timeout_seconds'] == 60
   and process['memory_max_bytes'] == 268435456 and process['cpu_quota_percent'] == 100)
for name, target in [('INSTALL_CREATE.json', 'install_release.py'),
                     ('PROBE_CREATE_SOURCE.json', 'private_roundtrip_probe.py'),
                     ('PROBE_CREATE_INPUT.json', 'probe_input.bin'),
                     ('PROBE_CREATE_MANIFEST.json', 'PROBE_PRIVATE_MANIFEST.json')]:
    request = load(name)
    ck('current CREATE schema ' + name, set(request) == {'host','path','expected_version','data_base64'}
       and request['host'] == 'rog' and request['expected_version'] == 'absent'
       and base64.b64decode(request['data_base64'], validate=True) == (B / target).read_bytes())
binding = load('ACTIVATION_BINDING.json')
ck('activation exact installer source/input', binding['installer_source_sha256'] == sha(source)
   and binding['installer_input_sha256'] == sha(raw))
ck('activation cannot dispatch with invented versions', load('ACTIVATION_STATUS.json')['requests_dispatchable'] is False
   and all(r['mode'] is None and r['version'] is None for r in load('ACTIVATION_OBSERVATIONS.template.json')['files']))
manifest = load('PROBE_PRIVATE_MANIFEST.json')
fixture = (B / 'probe_input.bin').read_bytes()
ck('single exact 4096-byte PRIVATE declaration', manifest['is_private'] is True
   and manifest['total_bytes'] == len(fixture) == 4096 and len(manifest['files']) == 1
   and manifest['files'][0]['sha256'] == sha(fixture))
probe = (B / 'private_roundtrip_probe.py').read_text()
ck('probe binds raw fixture and manifest hashes', sha(fixture) in probe
   and sha((B / 'PROBE_PRIVATE_MANIFEST.json').read_bytes()) in probe)
for phase in ('PLAN','EXECUTE','INSPECT','COLLECT'):
    request = load('PROBE_' + phase + '_PROCESS.json')
    ck('normal declared CLI ' + phase, request['host'] == 'rog'
       and request['executable'] == '/home/qian-qi/.local/bin/hepta-compute'
       and request['args'][0] == phase.lower() and request['args'][request['args'].index('--request-id')+1]
       == 'ndu-colab-private-roundtrip-v1')
args = load('PROBE_PLAN_PROCESS.json')['args']
ck('explicit new CPU/private/60 profile', '--colab-private-inputs-v1' in args
   and args[args.index('--accelerator')+1] == 'cpu' and args[args.index('--timeout')+1] == '60'
   and args[args.index('--provider')+1] == 'colab' and args[args.index('--account')+1] == 'sunfo')
report = {'schema':'hepta-colab-private-install-static-review-v1','passed':True,
          'checks':checks,'check_count':len(checks),'target_source_imports_or_runs':0,
          'H_or_cloud_calls':0,'frozen74a_payloads_unchanged':23,
          'new_syntax_parsed_targets':3,'old_dispatcher_syntax_only':True,
          'actual_install_and_cloud_probe_result':None,
          'reader_correction':{'previous_reader':'static_review.attempt1.py',
             'failure':'The local list requests.append was mistakenly matched as a requests HTTP call.',
             'resolution':'Exact stdlib import allowlist plus execution-call checks; target sources unchanged.',
             'target_execution_in_failed_or_corrected_reader':False}}
(B / 'STATIC_REVIEW.json').write_bytes(canonical(report))
budget = {'schema':'hepta-colab-private-install-budget-v1',
          'installer':{'normal_request_wall_seconds':60,'requested_MemoryMax_bytes':268435456,
            'requested_CPUQuota_percent':100,'requested_nice':15,
            'self_hard_exit_seconds':50,'RLIMIT_CPU':[40,41],'RLIMIT_AS':268435456,
            'RLIMIT_FSIZE':4194304,'RLIMIT_NOFILE':64,'RLIMIT_CORE':0,'subprocesses':0,
            'release_roots':4,'release_files':46,'staged_switch_files':3,'live_switch_writes':0,
            'distinct_reused_remote_paths':31,'stdin_bytes':len(raw),'stdin_cap':1048576,
            'fixed_49_payload_bytes_cap':16777216,'input_original_cap':1048576,
            'manifest_cap':262144,'receipt_cap':262144,'success_total_cap':18350080,
            'actual_reused_source_lengths':None,'actual_H_cgroup':None},
          'activation':{'normal_expected_version_writes':3,'fresh_versions_observed':False,
            'multi_file_atomicity':False,'automatic_retry_or_rollback':False},
          'probe':{'private_input_bytes':4096,'source_bytes':len(probe.encode()),
            'declared_manifest_bytes':(B / 'PROBE_PRIVATE_MANIFEST.json').stat().st_size,
            'single_scientific_child_dispatch':1,'model_calls':0,'subprocesses_from_probe':0,
            'profile':'private-cpu-process-60-v1','wall_seconds':60,'CPU':[45,46],'AS_bytes':1073741824,
            'FSIZE':4194304,'NOFILE':64,'CORE':0,'affinity_count':1,'nice_at_least':15,
            'cgroup_enforced':False,'aggregate_memory_or_cpu_claimed':False,
            'application_caps':{'PROBE.json':65536,'roundtrip.bin':4096},
            'reserved_receipt_caps':{'hepta-input-attestation.json':65536,'hepta-process-resources.json':65536},
            'normal_collection_max_bytes':1048576,
            'local_control_timeouts_seconds':{'plan':180,'execute':600,'inspect':90,'collect':180},
            'actual_cloud_result':None}}
(B / 'BUDGET.json').write_bytes(canonical(budget))
print(json.dumps({'passed':True,'checks':len(checks),'target_runs':0,'remote_calls':0},sort_keys=True))
