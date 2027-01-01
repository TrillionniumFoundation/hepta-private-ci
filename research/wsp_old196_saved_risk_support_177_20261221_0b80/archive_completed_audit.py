"""Opaque complete-input/output archive of an already-durable successful audit."""
from pathlib import Path
import encodings.cp437
import hashlib
import json
import os
import resource
import signal
import stat
import sys
import time
import zipfile

ROOT = Path('/home/qian-qi/wsp0b80-old196-development177-risk-support-audit-v1')
OUT = ROOT / 'audit_once'
NAME = 'Hepta_Old196_Development177_Risk_Support_Audit_Complete_20261221_0b80.private.zip'


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def checked(path, expected):
    path=Path(path)
    assert path.is_absolute() and '..' not in path.parts
    for part in (path,*path.parents):assert not part.is_symlink()
    assert type(expected['bytes']) is int and 0<=expected['bytes']<=4<<20
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        assert stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==expected['bytes']
        chunks=[];left=before.st_size
        while left:
            chunk=os.read(fd,min(left,65536));assert chunk
            chunks.append(chunk);left-=len(chunk)
        after=os.fstat(fd)
        assert (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(
                after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)
    finally:os.close(fd)
    raw=b''.join(chunks)
    assert pin(raw)=={k:expected[k] for k in ('bytes','sha256')}
    return raw


def unwrap(value):
    return value.get('structuredContent') or json.loads(next(
        x['text'] for x in value['content'] if x['type']=='text'))


def main():
    wall=time.monotonic();os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU,(30,31));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(48<<20,48<<20));resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});signal.alarm(45)
    incoming=sys.stdin.buffer.read((1<<20)+1);assert len(incoming)<=1<<20
    spec=json.loads(incoming);attachments=spec['attachments']
    assert type(attachments) is list and len(attachments)<=80
    attachment_map={row['name']:row for row in attachments};assert len(attachment_map)==len(attachments)
    for row in attachments:
        assert '..' not in Path(row['name']).parts and not row['name'].startswith('/')
        assert pin(row['text'].encode())=={k:row[k] for k in ('bytes','sha256')}
    start=unwrap(json.loads(attachment_map['receipts/ORIGINAL_AUDIT_START.json']['text']))
    status=unwrap(json.loads(attachment_map['receipts/ORIGINAL_AUDIT_STATUS_01.json']['text']))
    logs=unwrap(json.loads(attachment_map['receipts/ORIGINAL_AUDIT_LOG_READ_01.json']['text']))
    assert start['job']['id']==status['job_id']==logs['job_id']=='1a29d12c076-d253-92e6'
    assert status['state']=='succeeded' and status['exit_code']==0 and status['output_durable'] and status['output_complete']
    assert status['terminal_publication_confirmed'] and not status['cancelled'] and not status['timed_out']
    for stream in ('stdout','stderr'):
        row=logs[stream];body=bytes.fromhex(row['bytes_hex'])
        assert row['offset']==0 and row['eof'] and body==row['text'].encode()
        assert len(body)==row['size']==row['next_offset']==status['log_bytes'][stream]['seen']==status['log_bytes'][stream]['stored']
        assert not status['log_truncated'][stream] and status['log_synced'][stream]
    assert logs['stderr']['size']==0
    protocol_raw=checked(ROOT/'PROTOCOL_FROZEN.json',dict(bytes=10155,
        sha256='5f9d8f07b8b786fe834b815fae4226a79e5f4acabdb99659db39943f8fc25bf6'))
    protocol=json.loads(protocol_raw)
    manifest_raw=checked(OUT/'OUTPUT_MANIFEST.json',dict(bytes=68541,
        sha256='fd47ec4b57be43098076d80fc3c21b9e131303f03133be109503cdd8f7d7e0a1'))
    output_rows=json.loads(manifest_raw);manifest={r['name']:r for r in output_rows}
    assert len(manifest)==len(output_rows)==539
    assert {p.name for p in OUT.iterdir()}==set(manifest)|{'OUTPUT_MANIFEST.json'}
    read_log=json.loads(checked(OUT/'INPUT_READ_LOG.json',manifest['INPUT_READ_LOG.json']))
    assert len(read_log)==1785 and sum(x['bytes'] for x in read_log)==16522703
    input_paths=[r['path'] for r in read_log];assert len(input_paths)==len(set(input_paths))
    metadata_paths={r['path'] for r in protocol['metadata_inputs'].values()}
    roots=tuple(protocol[k]+'/' for k in ('action_root','risk_root','reward_root'))
    assert all(p in metadata_paths or p.startswith(roots) for p in input_paths)
    archive=ROOT/NAME;objects={};entries=[];total=0
    def add(z,logical,data,origin):
        nonlocal total
        ident=pin(data);total+=len(data)
        assert total<=32<<20 and len(entries)<2500
        sha=ident['sha256'];obj='objects/'+sha
        if sha not in objects:
            z.writestr(obj,data);objects[sha]=ident['bytes']
        else:assert objects[sha]==ident['bytes']
        entries.append(dict(logical_name=logical,source=origin,object=obj,**ident))
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        add(z,'source/PROTOCOL_FROZEN.json',protocol_raw,str(ROOT/'PROTOCOL_FROZEN.json'))
        lock=checked(ROOT/'ONCE.lock',pin(protocol_raw));assert lock==protocol_raw
        add(z,'output/ONCE.lock',lock,str(ROOT/'ONCE.lock'))
        for name,ref in protocol['sources'].items():
            add(z,'source/'+name,checked(ROOT/name,ref),str(ROOT/name))
        for row in output_rows:
            name=row['name'];assert '/' not in name and name not in ('','.','..')
            add(z,'output/'+name,checked(OUT/name,row),str(OUT/name))
        add(z,'output/OUTPUT_MANIFEST.json',manifest_raw,str(OUT/'OUTPUT_MANIFEST.json'))
        for ordinal,row in enumerate(read_log):
            add(z,f'input/{ordinal:04d}',checked(row['path'],row),row['path'])
        for row in attachments:
            add(z,'delivery/'+row['name'],row['text'].encode(),'fixed local saved attachment')
        index=dict(schema='hepta.content-addressed.complete-saved-audit-bundle.v1',logical_files=entries,
            original_event=protocol['event'],original_job='1a29d12c076-d253-92e6',
            actual_scientific_reexecution=False,input_payloads_decoded_during_archive=False,
            source_inputs_outputs_complete_for_this_saved_audit=True,
            restoration='Objects preserve all audit input bytes and original absolute paths. Restore only to an authorized isolated root; path rebinding requires a new review/event, never replay original key.')
        z.writestr('BUNDLE_MANIFEST.json',(json.dumps(index,sort_keys=True,separators=(',',':'))+'\n').encode())
    with archive.open('rb') as handle:os.fsync(handle.fileno())
    assert archive.stat().st_size<=48<<20
    with zipfile.ZipFile(archive) as z:
        assert set(z.namelist())=={'objects/'+sha for sha in objects}|{'BUNDLE_MANIFEST.json'}
        assert z.testzip() is None
        for sha,size in objects.items():assert pin(z.read('objects/'+sha))==dict(bytes=size,sha256=sha)
        assert json.loads(z.read('BUNDLE_MANIFEST.json'))==index
    digest=hashlib.sha256()
    with archive.open('rb') as handle:
        while chunk:=handle.read(1<<20):digest.update(chunk)
    receipt=dict(complete=True,path=str(archive),bytes=archive.stat().st_size,sha256=digest.hexdigest(),
        logical_files=len(entries),unique_objects=len(objects),zip_members=len(objects)+1,
        logical_file_bytes=total,all_member_CRC_and_SHA256_checked=True,original_durable_success_bound=True,
        input_files=1785,output_files=540,input_payloads_decoded=0,new_scientific_executions=0,
        CPU=time.process_time(),wall=time.monotonic()-wall)
    body=(json.dumps(receipt,sort_keys=True,separators=(',',':'))+'\n').encode()
    with (ROOT/'COMPLETE_AUDIT_ARCHIVE_RECEIPT.json').open('xb') as handle:
        handle.write(body);handle.flush();os.fsync(handle.fileno())
    print(body.decode(),end='',flush=True)
    assert time.process_time()<30 and time.monotonic()-wall<45
    signal.alarm(0)


if __name__=='__main__':main()
