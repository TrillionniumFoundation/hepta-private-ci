"""Host-only stage packet packing; no scientific modules or model execution.

Logical input JSON is a list of {logical_name, path, identity:{bytes,sha256}}.
The caller supplies the exact parent receipt identities in arguments JSON.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path,PurePosixPath
import re
import stat
import zipfile

MAX_FILE=4<<20
MAX_TOTAL=8<<20
TARGET_ZIP=3<<20


def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def canonical(value):return (json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False)+'\n').encode()
def safe_name(name):
    path=PurePosixPath(name)
    assert name and not path.is_absolute() and '..' not in path.parts and '\\' not in name
    assert str(path)==name and name!='.'
    return name
def write(path,raw):
    with path.open('xb') as stream:stream.write(raw)
    os.chmod(path,0o600)
    info=path.stat();assert stat.S_IMODE(info.st_mode)==0o600 and info.st_nlink==1
def zipped(rows):
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for name,raw in rows:
            entry=zipfile.ZipInfo(name,date_time=(2026,12,26,0,0,0));entry.compress_type=zipfile.ZIP_DEFLATED
            archive.writestr(entry,raw)
    return out.getvalue()


def prepare(args):
    os.umask(0o077);prepared=args.prepared.resolve();destination=args.destination.resolve()
    protocol_raw=(prepared/'PROTOCOL.json').read_bytes();protocol=json.loads(protocol_raw)
    receipt=json.loads((prepared/'PREPARATION_RECEIPT.json').read_bytes())
    assert pin(protocol_raw)==receipt['protocol']
    source_zip=(prepared/'sources.zip').read_bytes();assert pin(source_zip)==receipt['sources_zip']
    entry=(prepared/'source_entry.py').read_bytes()
    assert pin(entry)==receipt['source_entry']==protocol['sources']['stage_entry.py'] and len(entry)<=262144
    with zipfile.ZipFile(io.BytesIO(source_zip)) as archive:
        assert len(archive.namelist())==len(set(archive.namelist()))
        assert {name:pin(archive.read(name)) for name in archive.namelist()}==protocol['sources']
    authority=json.loads(args.authority.read_bytes())
    assert authority['protocol']==pin(protocol_raw) and authority['remote_readback_byte_equal'] is True
    assert re.fullmatch('[0-9a-f]{40}',authority['preregistered_commit'])
    assert re.fullmatch('[0-9a-f]{64}',authority['resource_readiness_receipt_sha256'])
    assert authority['route'] in ('official_colab_private_cpu60','authorized_bounded_rog_fallback')
    assert re.fullmatch('[a-z0-9-]{1,64}',args.stage_id)
    assert args.remote_directory.startswith('/') and '..' not in PurePosixPath(args.remote_directory).parts
    records=json.loads(args.logical_inputs.read_bytes());assert isinstance(records,list)
    files={};metadata={}
    for record in records:
        name=safe_name(record['logical_name']);assert name!='PROTOCOL.json' and name not in files
        path=Path(record['path']);assert path.is_file() and not path.is_symlink()
        raw=path.read_bytes();assert pin(raw)==record['identity'] and len(raw)<=MAX_FILE
        files[name]=raw;metadata[name]={'identity':pin(raw),'original_path':str(path.resolve())}
    assert files.get('MODEL.private.json.gz') is not None and pin(files['MODEL.private.json.gz'])==protocol['model']
    if args.phase in ('compile','fit','validate_train_block','merge_train','select'):
        assert not any(name in files for name in ('FULL_BASE.private.json.gz','ORIGINAL_CHECKPOINT.private.json.gz','EVALUATION_LAW.private.json'))
    destination.mkdir(parents=True,exist_ok=False);inputs=destination/'inputs';inputs.mkdir()
    write(destination/'source_entry.py',entry);write(inputs/'PROTOCOL.json',protocol_raw);write(inputs/'sources.zip',source_zip)
    bundles=[];direct=[];pending=[]
    def flush():
        nonlocal pending
        if not pending:return
        payload=zipped(pending);assert len(payload)<=MAX_FILE
        filename=f'data_{len(bundles):02d}.zip';write(inputs/filename,payload)
        bundles.append({'file':filename,'identity':pin(payload),'members':{n:pin(r) for n,r in pending}})
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            assert {n:pin(archive.read(n)) for n in archive.namelist()}==bundles[-1]['members']
        pending=[]
    for name,raw in sorted(files.items()):
        if len(raw)>TARGET_ZIP:
            flush();filename=f'direct_{len(direct):02d}.bin';write(inputs/filename,raw)
            direct.append({'file':filename,'logical_name':name,'identity':pin(raw)});continue
        candidate=pending+[(name,raw)]
        if pending and (len(zipped(candidate))>TARGET_ZIP or len(candidate)>256 or sum(len(x) for _,x in candidate)>64<<20):flush()
        pending.append((name,raw))
    flush()
    request={'schema':'hepta-safe-margin-stage-request-v6','stage_id':args.stage_id,'phase':args.phase,
        'protocol':pin(protocol_raw),'execution_authority':authority,
        'arguments':json.loads(args.arguments.read_bytes()),'bundles':bundles,'direct_files':direct}
    write(inputs/'REQUEST.json',canonical(request))
    actual=[p for p in sorted(inputs.iterdir()) if p.is_file()]
    assert 1<=len(actual)<=16 and all(p.stat().st_size<=MAX_FILE for p in actual)
    assert sum(p.stat().st_size for p in actual)<=MAX_TOTAL
    remote=args.remote_directory.rstrip('/')
    manifest_files=[{'name':p.name,'path':remote+'/inputs/'+p.name,**pin(p.read_bytes())} for p in actual]
    manifest={'schema':'hepta-private-input-manifest-v1','owning_task':args.stage_id,
        'is_private':True,'license_name':'LicenseRef-User-Authorized-Private-Research',
        'total_bytes':sum(row['bytes'] for row in manifest_files),'files':manifest_files}
    write(destination/'private-inputs.json',canonical(manifest))
    identities={str(p.relative_to(destination)):pin(p.read_bytes()) for p in sorted(destination.rglob('*')) if p.is_file()}
    result={'schema':'hepta-safe-margin-packet-preparation-v6','stage_id':args.stage_id,'phase':args.phase,
        'remote_directory':remote,'remote_source':remote+'/source_entry.py','remote_input_root':remote+'/inputs',
        'request':pin((inputs/'REQUEST.json').read_bytes()),'protocol':pin(protocol_raw),
        'input_manifest':pin((destination/'private-inputs.json').read_bytes()),'upload_files':identities,
        'logical_input_records':metadata,'input_files':len(actual),'input_bytes':manifest['total_bytes'],
        'output_artifacts':['results/STAGE_OUTPUTS.zip','results/STAGE_COMPLETE.json'],
        'scientific_execution_started':False,'host_packet_source':pin(Path(__file__).read_bytes())}
    write(destination/'PACKET_RECEIPT.json',canonical(result));print(json.dumps(result))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('prepared','destination','authority','logical-inputs','arguments'):
        parser.add_argument('--'+name,type=Path,required=True)
    for name in ('phase','stage-id','remote-directory'):parser.add_argument('--'+name,required=True)
    prepare(parser.parse_args())
