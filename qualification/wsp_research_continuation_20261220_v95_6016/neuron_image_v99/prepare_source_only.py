"""Extract fixed source literals; never import the diagnostic or its dependencies."""
import ast
import hashlib
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.parent/'neuron_reduced_joint_v98'
KEY = 'wsp601614-v98-image-identity-diagnostic-v99'
REMOTE = '/home/qian-qi/.local/hepta-research-wsp601614-image-diagnostic-v99'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def write(name, raw):
    if not isinstance(raw, bytes):
        raw = (json.dumps(raw, ensure_ascii=False, sort_keys=True, indent=2)+'\n').encode()
    with (HERE/name).open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    return pin(raw)


def main():
    old = (OLD/'CLOUD_A_REDUCED_FROZEN.py').read_bytes()
    assert pin(old) == {'bytes':214913,'sha256':'7ca1e9fe0acabd3a042dbbde304dca4a5022aa582890825200d0028dd5a9b435'}
    literals = {n.targets[0].id: ast.literal_eval(n.value) for n in ast.parse(old).body
                if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
                and n.targets[0].id == 'SOURCE'}
    sources = literals['SOURCE']; assert len(sources) == 22
    expected = json.loads((OLD/'SOURCE_CLOSURE_FROZEN.json').read_bytes())['source_modules']
    for name, (raw, size, digest) in sources.items():
        assert pin(raw) == {'bytes':size,'sha256':digest} == expected[name]
        ast.parse(raw)
    diagnostic = (HERE/'diagnose_images.py').read_bytes(); diag_pin = pin(diagnostic)
    template = (HERE/'CLOUD_TEMPLATE.py').read_text()
    assert template.count('SOURCE = None') == template.count('DIAGNOSTIC = None') == template.count('ORIGINAL_V98 = None') == 1
    cloud = template.replace('SOURCE = None', 'SOURCE = '+repr(sources)).replace(
        'DIAGNOSTIC = None', 'DIAGNOSTIC = '+repr((diagnostic, len(diagnostic), diag_pin['sha256']))).replace(
        'ORIGINAL_V98 = None', 'ORIGINAL_V98 = '+repr(pin(old))).encode()
    ast.parse(cloud)
    closure = {name: pin(raw) for name,(raw,size,digest) in sources.items()}
    write('CLOUD_DIAGNOSTIC_FROZEN.py', cloud)
    receipts = ['actual_originals/artifacts/wsp601614-q147-retained-joint-20261220-v98-a/RESULT.json',
                'actual_collect/COLLECT_STDOUT.json', 'actual_decoded_v2/OFFICIAL_RECEIPT_BINDING.json',
                'after_only_export/LOCAL_BYTE_CLOSURE_RESULT.json']
    bindings = {str((OLD/name).resolve()): pin((OLD/name).read_bytes()) for name in receipts}
    names = ('BOOT.json','RESOURCE_LIMITS.json','IMPORT_ORDER.json','ORIGINAL_MAPS.txt',
             'MODULE_ORIGINS.json','ORIGINAL_INVENTORY_RESULT.json','MAP_RECORDS.jsonl',
             'MAPS_AFTER.txt','KERNEL_CONTEXT.json','MOUNTINFO.txt','RESULT.json','FINALIZATION.json')
    control = {'host':'rog','executable':'/home/qian-qi/.local/bin/hepta-compute',
               'cwd':'/home/qian-qi','cpu_quota_percent':100,'memory_max_bytes':805306368,'nice':15}
    args = ['plan','--request-id',KEY,'--source',REMOTE+'/CLOUD_DIAGNOSTIC_FROZEN.py',
            '--provider','colab','--account','sunfo','--accelerator','cpu','--timeout','60']
    for name in names: args += ['--artifact', KEY+'/'+name]
    write('PLAN_REQUEST_SOURCE_ONLY.json', dict(control,args=args,timeout_seconds=300,
                                               idempotency_key=KEY+'-plan-once'))
    write('EXECUTE_REQUEST_AWAIT_REVIEW.json', dict(control,args=['execute','--request-id',KEY],
                timeout_seconds=1500,idempotency_key=KEY+'-execute-once'))
    write('COLLECT_REQUEST_AFTER_TERMINAL.json', dict(control,
        args=['collect','--request-id',KEY,'--max-bytes',str(32<<20)],timeout_seconds=1500,
        idempotency_key=KEY+'-collect-once'))
    write('SOURCE_CLOSURE.json', {'schema':'v99-runtime-identity-diagnostic-closure-v1',
        'original_V98_cloud':pin(old),'original22_modules':closure,'diagnostic':diag_pin,
        'cloud':pin(cloud),'failure_source_bindings':bindings,
        'scientific_input_files':0,'private_input_manifest':None,'imports_only_no_worker_run':True,
        'original_inventory_function_unchanged':True,'original_inventory_calls_planned':1,
        'trace_observes_original_locals_no_monkeypatch':True,
        'new_runtime_not_historical_reconstruction':True,
        'self_resource_limits':{'CPU':[10,11],'AS':1<<30,'FSIZE':4<<20,'NOFILE':64,
            'affinity_count':1,'nice_min':15,'outer_cloud_wall':60,'alarm_initial':30,
            'cooperative_CPU':8,'cooperative_child_wall':25,'final_CPU':9.5,'final_child_wall':28},
        'artifacts':list(names),'artifact_per_file_max':4<<20,'artifact_total_max':16<<20,
        'collect_max_bytes':32<<20,'maps_max_bytes':1<<20,'maps_max_rows':8192,
        'original_inventory_file_hash_limits':{'one':256<<20,'total':768<<20},
        'no_execution_performed':True})
    files = []
    for name in ['diagnose_images.py','CLOUD_TEMPLATE.py','prepare_source_only.py','CLOUD_DIAGNOSTIC_FROZEN.py',
                 'PLAN_REQUEST_SOURCE_ONLY.json','EXECUTE_REQUEST_AWAIT_REVIEW.json',
                 'COLLECT_REQUEST_AFTER_TERMINAL.json','SOURCE_CLOSURE.json','PROTOCOL_ZH.md']:
        raw = (HERE/name).read_bytes();files.append({'name':name,**pin(raw)})
    write('SOURCE_FREEZE.json', {'schema':'v99-zero-science-runtime-diagnostic-source-freeze-v1',
                               'files':files,'total_bytes':sum(x['bytes'] for x in files),
                               'actual_dispatch':False})
    print(json.dumps({'source':pin(cloud),'files':len(files),'actual_dispatch':False},sort_keys=True))


if __name__ == '__main__': main()
