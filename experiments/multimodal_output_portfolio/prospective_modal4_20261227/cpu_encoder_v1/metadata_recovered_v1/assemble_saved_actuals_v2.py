"""Saved-byte assembly and metadata admission only; no ML/candidate execution."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE_SHA = '9279fbd4994e70a142cbbf3f79d42a672355d1223e0d7f396717ec707cae4825'
REMOTE = '/home/qian-qi/HeptaRuntimeTasks/ndu-prospective-cpu28-encoder-29c21622-v1'

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def can(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()

def keep(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == raw, str(path)
    else:
        with path.open('xb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try: os.fsync(fd)
        finally: os.close(fd)
    assert path.read_bytes() == raw
    return {'path': str(path), **pin(raw)}

def tool(value):
    if 'status' in value and 'value' in value:
        assert value['status'] == 'fulfilled'; value = value['value']
    assert not value.get('isError', False)
    return value.get('structuredContent') or json.loads(value['content'][0]['text'])

def decode(kind, destination, expected=None):
    bundle = json.loads((ROOT/'actual_readback_v1'/(kind+'.tool_bundle.json')).read_bytes())
    values=[]; chunks=[]; size=None; version=None; offset=0
    for number, row in enumerate(bundle['chunks']):
        assert row['chunk'] == number
        data=tool(row['tool']); raw=base64.b64decode(data['data_base64'], validate=True)
        if size is None: size, version=data['size'], data['version']
        assert data['size']==size and data['version']==version and data['offset']==offset
        assert pin(raw)['sha256']==data['chunk_sha256']
        offset += len(raw)
        assert data['next_offset']==offset and data['eof']==(offset==size)
        chunks.append({'offset':data['offset'],**pin(raw),'eof':data['eof']}); values.append(raw)
    raw=b''.join(values); assert len(raw)==size and chunks[-1]['eof']
    if expected is not None: assert pin(raw)==expected
    record=keep(ROOT/destination,raw)
    return raw, {'original_path':data['path'],'version':version,'chunks':chunks,'local':record}

def main():
    assert pin((ROOT/'source/SOURCE_MANIFEST.json').read_bytes())['sha256']==SOURCE_SHA
    result, result_transfer=decode('env_result','actual_environment_v1/RESULT.original.json',
        {'bytes':447399,'sha256':'2f047b4d66c7ffa7fa8c7a8cbb250cab183190df5affa3cc4fc883e780ea6264'})
    environment, environment_transfer=decode('env_environment','actual_environment_v1/ENVIRONMENT.original.json')
    archive, archive_transfer=decode('source_zip','actual_preparation_v1/SOURCE_PREPARATION.original.zip',
        {'bytes':480355,'sha256':'b902285213f53d3912fbb731650e1fa47f61f7e14df7ae7a4983d88f6930beec'})
    small=tool(json.loads((ROOT/'actual_environment_v1/SMALL_CONTROL_READBACK.tool.json').read_bytes()))
    assert not small['truncated'] and len(small['files'])==3
    for record in small['files']:
        raw=record['text'].encode(); assert record['eof'] and pin(raw)=={'bytes':record['size'],'sha256':record['sha256']}
        keep(ROOT/'actual_environment_v1'/(Path(record['path']).stem+'.original.json'),raw)
    packet_raw=(ROOT/'SOURCE_PACKET.json').read_bytes(); packet=json.loads(packet_raw)
    assert pin(packet_raw)=={'bytes':240369,'sha256':'950c4ea7859853a81bb29c8301ed56a882186fbb7c8fa02b46f9b126dcfa3032'}
    assert len(packet['files'])==30 and packet['source_manifest_sha256']==SOURCE_SHA
    for name, row in packet['files'].items():
        raw=(ROOT/'source'/name).read_bytes()
        assert raw==row['original_utf8'].encode() and pin(raw)=={k:row[k] for k in ('bytes','sha256')}
    members={}
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        assert len(z.infolist())==34 and len(set(z.namelist()))==34 and z.testzip() is None
        for entry in z.infolist():
            assert not entry.is_dir() and not entry.filename.startswith('/') and '..' not in entry.filename.split('/')
            with z.open(entry) as f:
                data=f.read(entry.file_size+1); assert len(data)==entry.file_size and f.read(1)==b''
            members[entry.filename]=pin(data)
            if entry.filename.startswith('source/'):
                assert data==(ROOT/entry.filename).read_bytes()
            elif entry.filename=='preparation_v1/SOURCE_PACKET.original.json': assert data==packet_raw
            elif entry.filename=='preparation_v1/RESULT.json':
                assert data==(ROOT/'actual_preparation_v1/RESULT.json.original').read_bytes()
            elif entry.filename=='preparation_v1/PROCESS.json':
                assert data==(ROOT/'actual_preparation_v1/PROCESS.json.original').read_bytes()
            elif entry.filename=='STATIC_FILE_MANIFEST.json':
                assert data==(ROOT/'actual_preparation_v1/STATIC_FILE_MANIFEST.json.original').read_bytes()
            else: raise AssertionError('Unexpected archive member '+entry.filename)
    assert sum(name.startswith('source/') for name in members)==30
    # These imports are source identity and saved-metadata admission only. No numerical module is imported.
    sys.path.insert(0,str(ROOT/'source'))
    from cpu_environment import source_gate
    from cpu_normal import normal, admit_environment_actual
    from cpu_lock import policy
    assert source_gate(ROOT/'source',SOURCE_SHA)['same']
    def desc(path): return {'path':str(path),**pin(path.read_bytes())}
    def controls(folder):
        return {key:desc(ROOT/folder/name) for key,name in {
            'request':'NORMAL_REQUEST.json','start':'NORMAL_START.tool.json',
            'status':'NORMAL_STATUS.tool.json','logs':'NORMAL_LOGS.tool.json'}.items()}
    prep=normal(controls('actual_preparation_v1'),expected_job='1a2b7ab4f1d-d253-3dea6',
        expected_key='ndu-prospective-cpu28-source-prepare-29c21622-v1')
    assert prep['streams']['stderr']==b'' and len(prep['streams']['stdout'])==314
    env_actual={'schema':'ndu.cpu28.environment-actual.v1','source_manifest_sha256':SOURCE_SHA,
        'job_id':'1a2b7ae7508-d253-3df0a','normal':controls('actual_environment_v1'),
        'originals':{key:desc(ROOT/'actual_environment_v1'/name) for key,name in {
            'result':'RESULT.original.json','environment':'ENVIRONMENT.original.json',
            'process':'PROCESS.original.json','source_before':'SOURCE_BEFORE.original.json',
            'source_after':'SOURCE_AFTER.original.json'}.items()}}
    admission=admit_environment_actual(env_actual,ROOT/'source',SOURCE_SHA)
    keep(ROOT/'actual_environment_v1/ENVIRONMENT_ACTUAL.local.json',can(env_actual))
    keep(ROOT/'actual_environment_v1/ENVIRONMENT_ADMISSION.local.json',can(admission))
    keep(ROOT/'metadata_recovered_v1/ENCODER_LOCK_POLICY.json',can(policy(ROOT/'source',SOURCE_SHA)))
    keep(ROOT/'actual_readback_v1/SOURCE_ARCHIVE_MEMBERS.json',can(members))
    report={'schema':'ndu.cpu28.saved-actual-readback.v1','passed':True,
        'source_manifest_sha256':SOURCE_SHA,'source_members':30,'source_zip_members':34,
        'source_zip_full_sha_crc_eof':True,'environment_actual_admission':True,
        'actual_transformers_sources':11,'actual_packages':39,'actual_assets':15,
        'source_prepare_job':prep['job_id'],'environment_job':env_actual['job_id'],
        'normal_stream_bytes':{'source':[314,0],'environment':[124,0]},
        'transfer':{'result':result_transfer,'environment':environment_transfer,'source_archive':archive_transfer},
        'source_science_replayed':False,'new_model_loads':0,'new_forwards':0,'new_targets_or_media':0,
        'environment_original':pin(environment),'result_original':pin(result),
        'scope':'Complete saved metadata and source/static originals, not actual CPU-28 scientific success.'}
    keep(ROOT/'actual_readback_v1/ACTUAL_READBACK.json',can(report))
    print(json.dumps({k:v for k,v in report.items() if k!='transfer'},sort_keys=True))

if __name__=='__main__': main()
