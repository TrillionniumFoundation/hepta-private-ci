"""Deterministic source-only proposal builder; no bank semantics or science run."""
import argparse
import ast
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import zlib

import bank_archive as bank
import cloud_contract as contract
import proposal_binding as proposal

ADAPTER = ('zip_volumes.py','bank_archive.py','cloud_contract.py',
           'identity_retention.py','proposal_binding.py','cloud_runner.py')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def source_read(path, cap):
    """Public source may be 0644; private input originals use bank.read instead."""
    path = Path(path).absolute()
    if path.resolve() != path:
        raise ValueError('Source symlinks are not admitted')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not 0 <= before.st_size <= cap:
            raise ValueError('Bounded single-link regular source required')
        raw = stream.read(cap+1)
        after = os.fstat(stream.fileno())
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_mode', 'st_nlink')
    if len(raw) != before.st_size or any(getattr(before, k) != getattr(after, k)
            or getattr(before, k) != getattr(path.lstat(), k) for k in fields):
        raise ValueError('Source changed during bounded read')
    return raw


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
if set(payload)!={'schema','files','config'} or payload['schema']!='natural-proposal-private600-source-payload-v1':
    raise ValueError('Exact source-only envelope required')
root=Path.cwd()/'source-proposal-v1'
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


def declaration(path, mode):
    raw = bank.read(Path(path), 131072)
    value = bank.parse(raw)
    names = ['natural-bank.zip'] if mode == 'qualify-only' else [
        'loss-qualification.json', 'natural-bank.zip']
    if (not isinstance(value, dict) or set(value) != {'schema', 'owning_task',
            'is_private', 'license_name', 'total_bytes', 'files'}
            or value['schema'] != 'hepta-private-input-manifest-v1'
            or value['is_private'] is not True
            or not isinstance(value['owning_task'], str) or not value['owning_task']
            or not isinstance(value['license_name'], str)
            or not re.fullmatch('[A-Za-z0-9_.-]{1,80}', value['license_name'])
            or not isinstance(value['files'], list)
            or len(value['files']) != len(names)):
        raise ValueError('Explicit one/two-file private input declaration required')
    for row in value['files']:
        if (not isinstance(row, dict) or set(row) != {'name', 'path', 'bytes', 'sha256'}
                or not isinstance(row['path'], str) or not Path(row['path']).is_absolute()
                or type(row['bytes']) is not int or not 0 < row['bytes'] <= 4194304
                or not contract.digest(row['sha256'])):
            raise ValueError('Exact private original input descriptor required')
    if ([row['name'] for row in value['files']] != names
            or type(value['total_bytes']) is not int
            or value['total_bytes'] != sum(row['bytes'] for row in value['files'])):
        raise ValueError('Sorted exact input namespace and total bytes required')
    return raw, value


def build(core_root, proposal_root, proposal_manifest_path, reader_manifest_path,
          environment_path, private_manifest_path, output, mode,
          loss_admission_original=None):
    if mode not in contract.MODES:
        raise ValueError('Explicit qualify-only/capability-train required')
    here = Path(__file__).resolve().parent
    core_root, proposal_root, output = Path(core_root), Path(proposal_root), Path(output)
    snapshot_raw = source_read(core_root/'SOURCE_ONLY_SNAPSHOT.json', 65536)
    if sha(snapshot_raw) != contract.CORE_SNAPSHOT_SHA:
        raise ValueError('Original reviewed 21-file source snapshot differs')
    snapshot = bank.parse(snapshot_raw)
    if snapshot['files_count'] != 21 or snapshot['bytes'] != 182756:
        raise ValueError('Original 21 scientific source count/size differs')
    environment = bank.parse(source_read(Path(environment_path), 16384))
    contract.validate_environment(environment)
    source_raw = source_read(Path(proposal_manifest_path), 65536)
    source_manifest = proposal.manifest(source_raw)
    reader_raw = source_read(Path(reader_manifest_path), 65536)
    if not isinstance(bank.parse(reader_raw), dict):
        raise ValueError('Frozen independent-reader source manifest required')
    private_raw, declared = declaration(private_manifest_path, mode)
    rows = {row['name']: {k: row[k] for k in ('name', 'bytes', 'sha256')}
            for row in declared['files']}
    bodies = {}
    for name, descriptor in snapshot['files'].items():
        raw = source_read(core_root/'source'/name, 262144)
        if proposal.identity(raw) != descriptor:
            raise ValueError('Original scientific source bytes changed: '+name)
        bodies['core/'+name] = raw
    core_manifest = canonical(dict(schema='natural-phase-source-closure-v1',
        environment={k: environment[k] for k in ('python', 'packages')}, files=snapshot['files']))
    bodies['core/SOURCE_MANIFEST.json'] = core_manifest
    bodies['adapter/CORE_SOURCE_SNAPSHOT.json'] = snapshot_raw
    bodies['proposal/'+proposal.MANIFEST_NAME] = source_raw
    for name, descriptor in source_manifest['files'].items():
        raw = source_read(proposal_root/name, 262144)
        if proposal.identity(raw) != descriptor:
            raise ValueError('Frozen new scientific source bytes changed: '+name)
        bodies['proposal/'+name] = raw
    proposal.implementation_link(source_manifest,
        bodies['proposal/IMPLEMENTATION_SOURCE_MANIFEST.json'])
    for name in ADAPTER:
        bodies['adapter/'+name] = source_read(here/name, 262144)
    for name, raw in bodies.items():
        if name.endswith('.py'):
            ast.parse(raw.decode('utf-8'), filename=name)
    config = dict(schema='natural-proposal-private600-execution-v1',
        owning_task=declared['owning_task'], mode=mode, arm='phase_trainable',
        cooperative_seconds=576, resource_profile=contract.PROFILE,
        resource_contract_sha256=contract.CONTRACT_SHA,
        input_manifest_sha256=sha(private_raw), bank_input=rows['natural-bank.zip'],
        core_manifest_sha256=sha(core_manifest), environment=environment,
        expected_initial_sha256=contract.INITIAL_SHA, expected_base_sha256=contract.BASE_SHA,
        proposal_source_manifest_sha256=sha(source_raw),
        proposal_protocol_sha256=contract.PARENT_PROTOCOL_SHA,
        numerical_protocol_sha256=contract.NUMERICAL_PROTOCOL_SHA,
        independent_reader_manifest_sha256=sha(reader_raw),
        loss_qualification_input=rows.get('loss-qualification.json'))
    contract.validate_config(config)
    if mode == 'capability-train':
        if loss_admission_original is None:
            raise ValueError('Training source build requires the actual pinned derived admission')
        raw = bank.read(Path(loss_admission_original), 16384)
        proposal.verify_loss_admission(raw, config,
            bodies['proposal/NUMERICAL_QUALIFICATION_PROTOCOL.json'])
    elif loss_admission_original is not None:
        raise ValueError('Qualification cannot bind a previous qualification receipt')
    identities = {name: proposal.identity(raw) for name, raw in bodies.items()}
    packed = canonical(dict(schema='natural-proposal-private600-source-payload-v1', config=config,
        files={name: dict(**identities[name], text=raw.decode('utf-8'))
               for name, raw in bodies.items()}))
    if (not 1 <= len(bodies) <= 48 or len(packed) > 524288
            or sum(map(len, bodies.values())) > 524288):
        raise ValueError('Original private600 source count/envelope budget exceeded')
    code = entry(zlib.compress(packed, 9))
    ast.parse(code.decode('utf-8'), filename='private600_proposal_entry.py')
    if len(code) > 262144:
        raise ValueError('Original native entry source cap exceeded')
    artifacts = dict(schema='natural-proposal-private600-artifact-declaration-v1',
        names=contract.ARTIFACTS, max_file_bytes=4194304,
        aggregate_including_logs_bytes=100663296, collect_max_bytes=100663296,
        complete_precollect_integrity_gate_required=True,
        ordinary_collect_for_incomplete_prefix_forbidden=True,
        manual_declarations=contract.ARTIFACTS[:26],
        native_automatic_declarations=contract.ARTIFACTS[26:])
    receipt = dict(schema='natural-proposal-private600-source-build-v1',
        entry=proposal.identity(code), core_snapshot_sha256=contract.CORE_SNAPSHOT_SHA,
        core_manifest_sha256=sha(core_manifest), proposal_source_manifest_sha256=sha(source_raw),
        numerical_protocol_sha256=contract.NUMERICAL_PROTOCOL_SHA,
        independent_reader_manifest_sha256=sha(reader_raw),
        source_files=len(bodies), source_bytes=sum(map(len, bodies.values())),
        source_envelope_bytes=len(packed), sources=identities,
        config_sha256=sha(canonical(config)), private_input_manifest_sha256=sha(private_raw),
        mode=mode, scientific_worker='proposal_worker.run',
        original_actual_generator_source_unchanged=True,
        original_scientific_worker_unchanged=False,
        environment_qualification=environment['qualification'],
        loss_qualification_input=config['loss_qualification_input'],
        environment_qualification_executed_by_builder=False,
        bank_payload_read=False, scientific_code_executed=False, remote_write=False,
        process_request_created=False, execution_authorized=False)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    outputs = {'private600_proposal_entry.py': code,
        'EXECUTION_CONFIG.private.json': canonical(config),
        'SOURCE_IDENTITIES.json': canonical(identities),
        'ARTIFACT_DECLARATION.json': canonical(artifacts),
        'BUILD_RECEIPT.json': canonical(receipt)}
    for name, raw in outputs.items():
        bank.put(output/name, raw)
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for flag in ('core-snapshot', 'proposal-root', 'proposal-source-manifest',
                 'independent-reader-manifest', 'environment', 'private-input-manifest', 'output'):
        parser.add_argument('--'+flag, required=True)
    parser.add_argument('--mode', choices=contract.MODES, required=True)
    parser.add_argument('--loss-admission-original')
    args = parser.parse_args()
    value = build(args.core_snapshot, args.proposal_root, args.proposal_source_manifest,
        args.independent_reader_manifest, args.environment, args.private_input_manifest,
        args.output, args.mode, args.loss_admission_original)
    print(json.dumps({k: v for k, v in value.items() if k != 'sources'}, sort_keys=True))
