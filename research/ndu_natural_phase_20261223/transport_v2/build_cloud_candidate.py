"""Source-only deterministic private600 builder; no bank read or model execution."""
import argparse
import ast
import base64
import hashlib
import json
from pathlib import Path
import re
import zlib

import cloud_contract as contract

SNAPSHOT_SHA = 'cae065951c9e915448a5077bee0fd6491c6d45ccbf73d6da6e1ddb9327d55a64'
ADAPTER = ('zip_volumes.py','bounded_store.py','bank_archive.py','cloud_contract.py',
           'identity_retention.py','cloud_runner.py')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def entry(compressed):
    # The native runtime sets resource limits before runpy reaches this source.
    return ("""import time
STARTED=time.monotonic()
import base64,hashlib,json,os
from pathlib import Path
import sys,zlib
sys.dont_write_bytecode=True
""" + 'BLOB='+repr(base64.b64encode(compressed).decode())+'\n'
        + 'BLOB_SHA='+repr(sha(compressed))+'\n' + """
packed=base64.b64decode(BLOB,validate=True)
if hashlib.sha256(packed).hexdigest()!=BLOB_SHA:
    raise ValueError('Embedded source archive identity differs')
reader=zlib.decompressobj()
raw=reader.decompress(packed,524289)
if len(raw)>524288 or not reader.eof or reader.unused_data or reader.unconsumed_tail:
    raise ValueError('Bounded embedded source archive required')
payload=json.loads(raw)
if set(payload)!={'schema','files','config'} or payload['schema']!='natural-private600-source-payload-v2':
    raise ValueError('Exact source-only envelope required')
root=Path.cwd()/'source-v2'
root.mkdir(mode=0o700,exist_ok=False)
identities={}
if not 1<=len(payload['files'])<=48:
    raise ValueError('Source file count exceeded')
total=0
for name,item in sorted(payload['files'].items()):
    if (not name.isascii() or len(name)>192 or name.startswith('/')
            or any(p in ('','.','..') for p in name.split('/'))
            or set(item)!={'bytes','sha256','text'}):
        raise ValueError('Source namespace differs')
    body=item['text'].encode('utf-8')
    if len(body)!=item['bytes'] or len(body)>262144 or hashlib.sha256(body).hexdigest()!=item['sha256']:
        raise ValueError('Source file identity differs')
    total+=len(body)
    if total>524288:
        raise ValueError('Source byte budget exceeded')
    path=root/name
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as output:
        output.write(body)
        output.flush()
        os.fsync(output.fileno())
    identities[name]={'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
sys.path.insert(0,str(root/'adapter'))
from cloud_runner import main
raise SystemExit(main(payload['config'],root,Path(__file__).resolve(),STARTED,identities))
""").encode()


def build(core_root, environment_path, private_manifest_path, output, mode, arm, seals):
    here = Path(__file__).resolve().parent
    core_root, output = Path(core_root),Path(output)
    snapshot_raw = (core_root/'SOURCE_ONLY_SNAPSHOT.json').read_bytes()
    if sha(snapshot_raw) != SNAPSHOT_SHA:
        raise ValueError('Reviewed 21-file frozen core snapshot differs')
    snapshot = json.loads(snapshot_raw)
    if snapshot['files_count'] != 21 or snapshot['bytes'] != 182756:
        raise ValueError('Frozen scientific source count/size differs')
    environment = json.loads(Path(environment_path).read_bytes())
    contract.validate_environment(environment)
    manifest_raw = Path(private_manifest_path).read_bytes()
    if len(manifest_raw)>131072:
        raise ValueError('Bounded private declaration required')
    declared = json.loads(manifest_raw)
    if (set(declared) != {'schema','owning_task','is_private','license_name','total_bytes','files'}
            or declared['schema'] != 'hepta-private-input-manifest-v1'
            or declared['is_private'] is not True
            or not isinstance(declared['owning_task'],str) or not declared['owning_task']
            or not isinstance(declared['license_name'],str)
            or not re.fullmatch('[A-Za-z0-9_.-]{1,80}',declared['license_name'])
            or len(declared['files']) != 1):
        raise ValueError('Actual private input manifest with source-grounded license label required')
    row = declared['files'][0]
    if (set(row) != {'name','path','bytes','sha256'} or not Path(row['path']).is_absolute()
            or declared['total_bytes'] != row['bytes']):
        raise ValueError('Private input declaration differs')
    bodies = {}
    for name,item in snapshot['files'].items():
        raw = (core_root/'source'/name).read_bytes()
        if len(raw) != item['bytes'] or sha(raw) != item['sha256']:
            raise ValueError('Frozen scientific core bytes changed: '+name)
        bodies['core/'+name] = raw
    core_manifest = canonical(dict(schema='natural-phase-source-closure-v1',
        environment={k:environment[k] for k in ('python','packages')},files=snapshot['files']))
    bodies['core/SOURCE_MANIFEST.json'] = core_manifest
    for name in ADAPTER:
        bodies['adapter/'+name] = (here/name).read_bytes()
    bodies['adapter/CORE_SOURCE_SNAPSHOT.json'] = snapshot_raw
    for name,raw in bodies.items():
        if name.endswith('.py'):
            ast.parse(raw.decode('utf-8'),filename=name)
    config = dict(schema='natural-private600-execution-v2',owning_task=declared['owning_task'],
        mode=mode,arm=arm,cooperative_seconds=576,resource_profile=contract.PROFILE,
        resource_contract_sha256=contract.CONTRACT_SHA,input_manifest_sha256=sha(manifest_raw),
        bank_input={k:row[k] for k in ('name','bytes','sha256')},
        core_manifest_sha256=sha(core_manifest),environment=environment,
        expected_initial_sha256=seals['expected_initial_sha256'],
        expected_base_sha256=seals['expected_base_sha256'])
    contract.validate_config(config)
    identities={n:dict(bytes=len(b),sha256=sha(b)) for n,b in bodies.items()}
    packed = canonical(dict(schema='natural-private600-source-payload-v2',config=config,
        files={n:dict(**identities[n],text=b.decode('utf-8')) for n,b in bodies.items()}))
    if len(packed)>524288 or sum(map(len,bodies.values()))>524288:
        raise ValueError('Source envelope budget exceeded')
    code = entry(zlib.compress(packed,9))
    ast.parse(code.decode('utf-8'),filename='private600_entry.py')
    if len(code)>262144:
        raise ValueError('Native private600 entry source cap exceeded')
    output.mkdir(mode=0o700,parents=True,exist_ok=False)
    artifacts = canonical(dict(schema='natural-private600-artifact-declaration-v2',
        names=contract.ARTIFACTS,max_file_bytes=4194304,
        aggregate_including_logs_bytes=100663296,collect_max_bytes=100663296,
        complete_precollect_integrity_gate_required=True,
        ordinary_collect_for_incomplete_prefix_forbidden=True))
    receipt = canonical(dict(schema='natural-private600-source-build-v2',
        entry=dict(bytes=len(code),sha256=sha(code)),
        core_snapshot_sha256=SNAPSHOT_SHA,core_manifest_sha256=sha(core_manifest),
        source_files=len(bodies),source_bytes=sum(map(len,bodies.values())),sources=identities,
        config_sha256=sha(canonical(config)),private_input_manifest_sha256=sha(manifest_raw),
        environment_qualification=environment['qualification'],environment_qualification_executed_by_builder=False,
        bank_payload_read=False,scientific_code_executed=False,remote_write=False,
        process_request_created=False,execution_authorized=False))
    outputs = {'private600_entry.py':code,'EXECUTION_CONFIG.private.json':canonical(config),
        'SOURCE_IDENTITIES.json':canonical(identities),'ARTIFACT_DECLARATION.json':artifacts,
        'BUILD_RECEIPT.json':receipt}
    for name,raw in outputs.items():
        path=output/name
        with path.open('xb') as stream:
            path.chmod(0o600)
            stream.write(raw)
    return json.loads(receipt)


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    for flag in ('core-snapshot','environment','private-input-manifest','output'):
        parser.add_argument('--'+flag,required=True)
    parser.add_argument('--mode',choices=('pilot','train'),default='pilot')
    parser.add_argument('--arm',choices=('plain','phase_fixed','phase_trainable'),default='phase_trainable')
    parser.add_argument('--initialization-seals')
    args=parser.parse_args()
    seals=dict(expected_initial_sha256=None,expected_base_sha256=None)
    if args.initialization_seals:
        seals=json.loads(Path(args.initialization_seals).read_bytes())
        if set(seals)!=set(('expected_initial_sha256','expected_base_sha256')):
            raise ValueError('Only the two explicit initialization seals are accepted')
    result=build(args.core_snapshot,args.environment,args.private_input_manifest,args.output,
                 args.mode,args.arm,seals)
    print(json.dumps({k:v for k,v in result.items() if k!='sources'},sort_keys=True))
