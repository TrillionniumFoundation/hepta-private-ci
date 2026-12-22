"""Source/byte preparation only. Does not import or run either diagnostic."""
from pathlib import Path
import ast
import hashlib
import json
import os

HERE = Path(__file__).resolve().parent
OLD = HERE.parent/'neuron_mapped_image_diagnostic_v99'
KEY = 'wsp601614-mapped-fd-identity-diagnostic-v101'
OLD_KEY = 'wsp601614-v98-image-identity-diagnostic-v99'
REMOTE = '/home/qian-qi/.local/hepta-research-wsp601614-mapped-fd-v101'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def write(name, value):
    raw = value if type(value) is bytes else (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False)+'\n').encode()
    with (HERE/name).open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    assert (HERE/name).read_bytes() == raw
    return pin(raw)


def main():
    old = (OLD/'CLOUD_DIAGNOSTIC_FROZEN.py').read_bytes()
    assert pin(old) == {'bytes': 202004, 'sha256': 'd6d71bc8bc73ce1ca766d85d2fc2c54916368775902413fe87cb38790c2aa69d'}
    literals = {}
    for n in ast.parse(old).body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            if n.targets[0].id in ('SOURCE', 'DIAGNOSTIC', 'ORIGINAL_V98'):
                literals[n.targets[0].id] = ast.literal_eval(n.value)
    assert len(literals['SOURCE']) == 22
    old_closure = json.loads((OLD/'SOURCE_CLOSURE.json').read_bytes())
    for name, (raw, size, sha) in literals['SOURCE'].items():
        assert pin(raw) == {'bytes': size, 'sha256': sha} == old_closure['original22_modules'][name]
        ast.parse(raw)
    diag, size, sha = literals['DIAGNOSTIC']
    assert diag == (OLD/'diagnose_images.py').read_bytes() and pin(diag) == {'bytes': size, 'sha256': sha}
    probe = (HERE/'probe_image_fds.py').read_bytes(); ast.parse(probe)
    template = (HERE/'CLOUD_TEMPLATE.py').read_text()
    for key in ('SOURCE', 'DIAGNOSTIC', 'ORIGINAL_V98'):
        assert template.count(key+' = None') == 1
        template = template.replace(key+' = None', key+' = '+repr(literals[key]))
    assert template.count('PROBE = None') == 1
    template = template.replace('PROBE = None', 'PROBE = '+repr((probe, len(probe), pin(probe)['sha256'])))
    cloud = template.encode(); ast.parse(cloud)
    assert len(cloud) < 256 << 10
    write('CLOUD_DIAGNOSTIC_FROZEN.py', cloud)
    old_names = ('BOOT.json','RESOURCE_LIMITS.json','IMPORT_ORDER.json','ORIGINAL_MAPS.txt',
                 'MODULE_ORIGINS.json','ORIGINAL_INVENTORY_RESULT.json','MAP_RECORDS.jsonl',
                 'MAPS_AFTER.txt','KERNEL_CONTEXT.json','MOUNTINFO.txt','RESULT.json','FINALIZATION.json')
    new_names = ('BOOT.json','FD_RECORDS.jsonl','RESULT.json','FINALIZATION.json')
    artifacts = [OLD_KEY+'/'+n for n in old_names]+[KEY+'/'+n for n in new_names]
    base = {'host': 'rog', 'executable': '/home/qian-qi/.local/bin/hepta-compute',
            'cwd': '/home/qian-qi', 'cpu_quota_percent': 100, 'memory_max_bytes': 805306368, 'nice': 15}
    args = ['plan','--request-id',KEY,'--source',REMOTE+'/CLOUD_DIAGNOSTIC_FROZEN.py',
            '--provider','colab','--account','sunfo','--accelerator','cpu','--timeout','60']
    for name in artifacts: args += ['--artifact', name]
    write('PLAN_REQUEST_SOURCE_ONLY.json', dict(base, args=args, timeout_seconds=300,
                                               idempotency_key=KEY+'-plan-once'))
    write('EXECUTE_REQUEST_AWAIT_REVIEW.json', dict(base, args=['execute','--request-id',KEY],
        timeout_seconds=1500, idempotency_key=KEY+'-execute-once'))
    write('COLLECT_REQUEST_AFTER_TERMINAL.json', dict(base,
        args=['collect','--request-id',KEY,'--max-bytes',str(32 << 20)],
        timeout_seconds=1500,idempotency_key=KEY+'-collect-once'))
    bindings = {}
    for name in ('actual_small_originals/RESULT.json','actual_collect/COLLECT_STDOUT.json',
                 'after_only_export/LOCAL_BYTE_CLOSURE_RESULT.json','PUBLIC_ACTUAL_SUMMARY.json'):
        p = OLD/name; bindings[str(p.resolve())] = pin(p.read_bytes())
    closure = {'schema':'v101-normal-kernel-fd-diagnostic-source-closure-v1',
        'original_V99_cloud':pin(old),'original_V99_diagnostic':pin(diag),
        'original22_modules':old_closure['original22_modules'],
        'probe':pin(probe),'cloud':pin(cloud),'actual_V99_bindings':bindings,
        'original_inventory_calls':1,'original_inventory_changed':False,
        'new_runtime_observation_not_replay_of_V98_or_recovery_of_V99_runtime':True,
        'scientific_inputs':0,'LP_calls':0,'Actor_calls':0,'private_input_manifest':None,
        'self_resource_limits':old_closure['self_resource_limits'],
        'new_fd_full_stream_caps':{'one_file':256 << 20,'both_streams_aggregate':768 << 20,
            'proc_self_exe_targets':1,'first_distinct_non_deleted_map_paths':16},
        'old_inventory_hash_caps':{'one_file':256 << 20,'aggregate':768 << 20},
        'permission_denial_policy':'stop subsequent probes, preserve errno, no privilege changes',
        'artifacts':artifacts,'artifact_total_cap':20 << 20,'artifact_each_cap':4 << 20,
        'collect_max_bytes':32 << 20,'full_runtime_image_qualification':False,
        'execution_performed':False}
    write('SOURCE_CLOSURE.json',closure)
    names = ('probe_image_fds.py','CLOUD_TEMPLATE.py','prepare_source_only.py','PROTOCOL_ZH.md',
             'CLOUD_DIAGNOSTIC_FROZEN.py','PLAN_REQUEST_SOURCE_ONLY.json',
             'EXECUTE_REQUEST_AWAIT_REVIEW.json','COLLECT_REQUEST_AFTER_TERMINAL.json','SOURCE_CLOSURE.json')
    files = [{'name':n,**pin((HERE/n).read_bytes())} for n in names]
    write('SOURCE_FREEZE.json',{'schema':'v101-frozen-source-only-v1','files':files,
                              'total_bytes':sum(r['bytes'] for r in files),'actual_dispatch':False})
    print(json.dumps({'files':len(files),'cloud':pin(cloud),'source_only':True},sort_keys=True))


if __name__ == '__main__': main()
