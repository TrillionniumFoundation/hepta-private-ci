"""Source-only fixed-pair build; no checkpoint floats, model or evaluation."""
import argparse
import ast
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import zipfile
import zlib

import bank_archive as bank
import cloud_contract as contract
import eval_binding as binding
import heldout_checkpoints as cp
import source_assembly as assembly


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
if set(payload)!={'schema','files','config'} or payload['schema']!='fixed-pair-eval-private600-source-payload-v1':
    raise ValueError('Exact source-only envelope required')
root=Path.cwd()/'source-fixed-pair-eval-v1'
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



def declaration(path):
    raw = bank.read(Path(path),131072)
    value = bank.parse(raw)
    if (type(value) is not dict or set(value) != {'schema','owning_task','is_private',
            'license_name','total_bytes','files'}
            or value['schema'] != 'hepta-private-input-manifest-v1'
            or value['is_private'] is not True or type(value['owning_task']) is not str
            or not 0 < len(value['owning_task']) <= 256
            or type(value['license_name']) is not str
            or not re.fullmatch('[A-Za-z0-9_.-]{1,80}',value['license_name'])
            or type(value['files']) is not list or len(value['files']) != 6):
        raise ValueError('Exact six-file native private declaration')
    for row in value['files']:
        if (type(row) is not dict or set(row) != {'name','path','bytes','sha256'}
                or type(row['path']) is not str or not Path(row['path']).is_absolute()
                or type(row['bytes']) is not int or not 0 < row['bytes'] <= 4194304
                or not contract.digest(row['sha256'])):
            raise ValueError('Bounded native input descriptor')
    if (tuple(row['name'] for row in value['files']) != cp.INPUT_NAMES
            or type(value['total_bytes']) is not int
            or value['total_bytes'] != sum(row['bytes'] for row in value['files'])
            or value['total_bytes'] > 8388608):
        raise ValueError('Sorted six-file namespace and actual total')
    return raw,value


def full_input_check(private, preparation):
    rows = private['files']
    raw = {r['name']:bank.read(Path(r['path']),r['bytes']) for r in rows}
    expected = {r['name']:{k:r[k] for k in ('name','bytes','sha256')} for r in rows}
    if any(dict(name=name,**cp.identity(value)) != expected[name] for name,value in raw.items()):
        raise ValueError('Every opaque native input must match its declaration')
    if (preparation.get('schema') != 'fixed-pair-byte-only-input-preparation-v1'
            or preparation.get('completed') is not True
            or preparation.get('input_files') != expected
            or preparation.get('complete_original_non_span_bytes_compared') is not True
            or preparation.get('full_reconstructed_bytes_equal') is not True
            or preparation.get('postcheck_failures') != []
            or preparation.get('original_byte_identities_before') !=
                {'archive':cp.ARCHIVE,'bank':{k:contract.BANK_INPUT[k] for k in ('bytes','sha256')}}
            or preparation.get('original_byte_identities_after') != preparation['original_byte_identities_before']):
        raise ValueError('Complete original full-checkpoint preparation/postcheck required')
    rebuilt,_ = cp.reconstruct(raw['initial.f32le'],raw['head8-head0-span.f32le'],
                              raw['initial.layout.json'],raw['head8.layout.json'])
    desc = bank.parse(raw['checkpoint-reconstruction.json'])
    span = dict(offset=cp.OFFSET,bytes=cp.LENGTH,end_exclusive=cp.END,blocks=cp.BLOCKS,
                sha256=sha(raw['head8-head0-span.f32le']))
    required = dict(schema='lossless-initial-plus-fixed-head0-span-v1',
        original_archive=cp.ARCHIVE,initial=cp.INITIAL,head8=cp.HEAD8,layouts=cp.LAYOUTS,span=span,
        non_span_original_bytes_equal=True,all_layout_metadata_except_sha_equal=True)
    if desc != required or preparation.get('transport_descriptor') != required:
        raise ValueError('Original whole-checkpoint lossless descriptor differs')
    cp.need(cp.identity(rebuilt) == cp.HEAD8,'Complete head8 SHA before any model import')
    return raw


def native_bundle(private_raw, rows):
    """Byte-identical format of pinned 1c300 pack_declared, not an actual plan."""
    memory = io.BytesIO()
    with zipfile.ZipFile(memory,'w',compression=zipfile.ZIP_STORED,allowZip64=False) as z:
        for name,body in [('manifest.json',private_raw)]+list(rows.items()):
            info = zipfile.ZipInfo(name,(1980,1,1,0,0,0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG|0o600)<<16
            z.writestr(info,body)
    raw = memory.getvalue()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if z.testzip() is not None or z.namelist() != ['manifest.json']+list(rows):
            raise ValueError('Prospective native bundle namespace/CRC')
    return raw


def build(runtime_root, reader_path, reader_sha, environment_path,
          private_path, preparation_path, output):
    cp.no_ml_imported()
    runtime_root,output = Path(runtime_root),Path(output)
    if not output.is_absolute() or output.parent.resolve()!=output.parent or output.exists() or output.is_symlink():
        raise ValueError('Fresh canonical build output required')
    bodies = assembly.load_runtime(runtime_root)
    reader_raw = assembly.read(Path(reader_path),65536)
    reader = bank.parse(reader_raw)
    if (sha(reader_raw) != reader_sha or not contract.digest(reader_sha)
            or type(reader) is not dict or not isinstance(reader.get('files'),dict)
            or not reader['files']):
        raise ValueError('Externally frozen new independent-reader manifest required')
    environment_raw = assembly.read(Path(environment_path),16384)
    environment = bank.parse(environment_raw)
    private_raw,private = declaration(private_path)
    preparation_raw = bank.read(Path(preparation_path),262144)
    preparation = bank.parse(preparation_raw)
    protected = [runtime_root,Path(__file__).resolve().parent,Path(reader_path).parent]
    protected += [Path(row['path']).parent for row in private['files']]
    if any(output==p or p in output.parents or output in p.parents for p in protected):
        raise ValueError('Build output must not overlap input or source trees')
    original_inputs = full_input_check(private,preparation)
    rows = [{k:r[k] for k in ('name','bytes','sha256')} for r in private['files']]
    producer_raw = bodies[assembly.MANIFEST]
    config = dict(schema='fixed-pair-eval-private600-execution-v1',
        owning_task=private['owning_task'],mode='fixed-checkpoint-eval',arm='phase_trainable',
        cooperative_seconds=576,resource_profile=contract.PROFILE,
        resource_contract_sha256=contract.CONTRACT_SHA,
        input_manifest_sha256=sha(private_raw),private_input_files=rows,
        core_manifest_sha256=contract.CORE_MANIFEST_SHA,environment=environment,
        source_manifest_sha256=sha(producer_raw),protocol_sha256=contract.PROTOCOL_SHA,
        independent_reader_manifest_sha256=reader_sha)
    contract.validate_config(config)
    identities = {name:cp.identity(raw) for name,raw in bodies.items()}
    binding.validate_sources(runtime_root,config,identities)
    packed = canonical(dict(schema='fixed-pair-eval-private600-source-payload-v1',config=config,
        files={name:dict(**identities[name],text=raw.decode('utf-8'))
               for name,raw in bodies.items()}))
    config_raw = canonical(config)
    if len(config_raw)>16384 or len(packed)>524288 or len(bodies)!=35:
        raise ValueError('Exact config/envelope/source count budget')
    for name,raw in bodies.items():
        if name.endswith('.py'):
            ast.parse(raw.decode('utf-8'),filename=name)
    code = entry(zlib.compress(packed,9))
    ast.parse(code.decode(),filename='private600_fixed_eval_entry.py')
    if len(code)>262144:
        raise ValueError('Native entry source cap exceeded')
    bundle = native_bundle(private_raw,original_inputs)
    overhead = len(bundle)-len(private_raw)-sum(map(len,original_inputs.values()))
    accounting = dict(private_input_file_bytes=sum(map(len,original_inputs.values())),
        private_manifest_bytes=len(private_raw),private_stored_bundle_header_bytes=overhead,
        private_stored_bundle_bytes=len(bundle),entry_source_bytes=len(code),
        embedded_configuration_bytes=len(config_raw),expanded_source_closure_bytes=sum(map(len,bodies.values())),
        source_envelope_bytes=len(packed),source_file_count=len(bodies),
        native_8MiB_counter='sum of six declared private input files',
        native_9MiB_counter='ZIP_STORED six inputs plus manifest and headers',
        entry_already_contains_config_and_sources=True,
        conservative_sum_intentionally_double_counts_entry_components=True)
    conservative = sum(accounting[k] for k in ('private_input_file_bytes','private_manifest_bytes',
        'private_stored_bundle_header_bytes','entry_source_bytes','embedded_configuration_bytes',
        'expanded_source_closure_bytes'))
    accounting.update(conservative_sum_excluding_duplicate_whole_input_zip=conservative,
        conservative_limit=8388608,conservative_headroom_bytes=8388608-conservative)
    if (len(bundle)>9437184 or not 0<=overhead<=2048 or conservative>8388608
            or sum(map(len,bodies.values()))>524288):
        raise ValueError('All native and conservative prospective byte limits')
    if full_input_check(private,preparation) != original_inputs:
        raise ValueError('Opaque private input bytes changed during build')
    if (assembly.load_runtime(runtime_root) != bodies
            or assembly.read(Path(reader_path),65536) != reader_raw
            or assembly.read(Path(environment_path),16384) != environment_raw
            or bank.read(Path(private_path),131072) != private_raw
            or bank.read(Path(preparation_path),262144) != preparation_raw):
        raise ValueError('Source/metadata originals changed during build')
    cp.no_ml_imported()
    receipt = dict(schema='fixed-pair-eval-private600-source-build-v1',
        entry=cp.identity(code),sources=identities,source_files=len(bodies),
        source_bytes=sum(map(len,bodies.values())),source_envelope_bytes=len(packed),
        source_manifest_sha256=sha(producer_raw),protocol_sha256=contract.PROTOCOL_SHA,
        core_snapshot_sha256=contract.CORE_SNAPSHOT_SHA,core_manifest_sha256=contract.CORE_MANIFEST_SHA,
        independent_reader_manifest_sha256=reader_sha,config_sha256=sha(config_raw),
        private_input_manifest_sha256=sha(private_raw),byte_preparation=cp.identity(preparation_raw),
        prospective_native_bundle=cp.identity(bundle),accounting=accounting,
        scientific_worker='heldout_worker.run',mode='fixed-checkpoint-eval',arm='phase_trainable',
        original_actual_generator_source_unchanged=True,
        original_training_or_proposal_worker_run_called=False,
        environment_qualification=environment['qualification'],
        complete_checkpoint_bytes_reconstructed=True,checkpoint_floats_decoded=False,
        bank_payload_semantics_read=False,ML_imported=False,model_or_evaluation_executed=False,
        remote_write=False,process_request_created=False,execution_authorized=False)
    artifacts = dict(schema='fixed-pair-eval-private600-artifact-declaration-v1',
        names=contract.ARTIFACTS,manual_declarations=contract.ARTIFACTS[:26],
        native_automatic_declarations=contract.ARTIFACTS[26:],provider_logs=['stdout','stderr'],
        max_file_bytes=4194304,aggregate_including_logs_bytes=100663296,
        complete_precollect_integrity_gate_required=True,
        two_durable_copies_required_before_ordinary_collect=True,
        ordinary_collect_for_incomplete_prefix_forbidden=True)
    output.mkdir(mode=0o700,exist_ok=False)
    outputs={'private600_fixed_eval_entry.py':code,'EXECUTION_CONFIG.private.json':config_raw,
        'SOURCE_IDENTITIES.json':canonical(identities),'ARTIFACT_DECLARATION.json':canonical(artifacts),
        'BUILD_RECEIPT.json':canonical(receipt)}
    for name,raw in outputs.items():
        bank.put(output/name,raw)
    return receipt


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    for name in ('runtime-root','independent-reader-manifest','independent-reader-manifest-sha256',
                 'environment','private-input-manifest','byte-preparation','output'):
        ap.add_argument('--'+name,required=True)
    args=ap.parse_args()
    os.umask(0o077)
    result=build(args.runtime_root,args.independent_reader_manifest,args.independent_reader_manifest_sha256,
        args.environment,args.private_input_manifest,args.byte_preparation,args.output)
    print(json.dumps({k:v for k,v in result.items() if k!='sources'},sort_keys=True))
