"""Opaque archive of one completed filter event; no scientific target imports."""
from pathlib import Path
import encodings.cp437
import hashlib,json,os,resource,signal,stat,sys,time,zipfile

ROOT=Path('/home/qian-qi/wsp0b80-old196-joint-gate-filter177-v1')
OUT=ROOT/'filter_once'
NAME='Hepta_Old196_Development177_Joint_Filter_Complete_20261221_0b80.private.zip'


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def checked(path,expected):
    path=Path(path)
    assert path.is_absolute() and '..' not in path.parts
    assert all(not p.is_symlink() for p in (path,*path.parents))
    assert type(expected['bytes']) is int and 0<=expected['bytes']<=4<<20
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        assert stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==expected['bytes']
        chunks=[];left=before.st_size
        while left:
            chunk=os.read(fd,min(left,65536));assert chunk
            chunks.append(chunk);left-=len(chunk)
        after=os.fstat(fd);keys=('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')
        assert tuple(getattr(before,k) for k in keys)==tuple(getattr(after,k) for k in keys)
    finally:os.close(fd)
    raw=b''.join(chunks)
    assert pin(raw)=={k:expected[k] for k in ('bytes','sha256')}
    return raw


def unwrap(value):
    return value.get('structuredContent') or json.loads(next(x['text'] for x in value['content'] if x['type']=='text'))


def main():
    wall=time.monotonic();os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU,(30,31));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(64<<20,64<<20));resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});signal.alarm(45)
    raw=sys.stdin.buffer.read((1<<20)+1);assert len(raw)<=1<<20
    attachments=json.loads(raw)['attachments'];assert type(attachments) is list and len(attachments)<=128
    amap={r['name']:r for r in attachments};assert len(amap)==len(attachments)
    for r in attachments:
        assert '..' not in Path(r['name']).parts and not r['name'].startswith('/')
        assert pin(r['text'].encode())=={k:r[k] for k in ('bytes','sha256')}
    request=json.loads(amap['execution/ORIGINAL_SCIENCE_REQUEST.json']['text'])
    start=unwrap(json.loads(amap['execution/ORIGINAL_SCIENCE_START.json']['text']))
    status=unwrap(json.loads(amap['execution/ORIGINAL_SCIENCE_STATUS_01.json']['text']))
    logs=unwrap(json.loads(amap['execution/ORIGINAL_SCIENCE_LOG_READ_01.json']['text']))
    job='1a29d46afea-d253-976e'
    assert request['idempotency_key']=='wsp0b80-old196-joint-gate-filter-development177-once-v1'
    assert start['job']['id']==status['job_id']==logs['job_id']==job
    assert status['state']=='succeeded' and status['exit_code']==0
    assert status['output_durable'] and status['output_complete'] and status['terminal_publication_confirmed']
    assert not status['cancelled'] and not status['timed_out']
    for stream in ('stdout','stderr'):
        r=logs[stream];body=bytes.fromhex(r['bytes_hex'])
        assert r['offset']==0 and r['eof'] and body==r['text'].encode()
        assert len(body)==r['size']==r['next_offset']==status['log_bytes'][stream]['seen']==status['log_bytes'][stream]['stored']
        assert not status['log_truncated'][stream] and status['log_synced'][stream] and status['log_errors'][stream] is None
    assert logs['stderr']['size']==0
    terminal=json.loads(logs['stdout']['text'])
    protocol_raw=checked(ROOT/'PROTOCOL_FROZEN.json',dict(bytes=17347,
        sha256='07b504bb8e7b467eb7b46d949108a3097a2ba410d835d339513aebc56675e4d3'))
    protocol=json.loads(protocol_raw)
    manifest_raw=checked(OUT/'OUTPUT_MANIFEST.json',dict(bytes=206145,
        sha256='e29f96eda3f5a14b2d36f7160f79d0d4f5e6737e43af5473057d0955e1f9e9a1'))
    output_rows=json.loads(manifest_raw);manifest={r['name']:r for r in output_rows}
    assert len(manifest)==len(output_rows)==1427
    assert {p.name for p in OUT.iterdir()}==set(manifest)|{'OUTPUT_MANIFEST.json'}
    assert terminal['output_bytes_including_lock']==sum(r['bytes'] for r in output_rows)+len(manifest_raw)+len(protocol_raw)==9907427
    read_log=json.loads(checked(OUT/'INPUT_READ_LOG.json',manifest['INPUT_READ_LOG.json']));assert len(read_log)==3390
    original=[r for r in read_log if not r['path'].startswith(str(OUT)+'/')]
    assert len(original)==2149 and sum(r['bytes'] for r in original)==17678198
    assert len({r['path'] for r in original})==len(original)
    roots=tuple(protocol[k]+'/' for k in ('action_root','audit_root','risk_root','reward_root','pmf_root'))
    metadata={r['path'] for r in protocol['metadata_inputs'].values()}
    assert all(r['path'] in metadata or r['path'].startswith(roots) for r in original)
    output_by_path={str(OUT/r['name']):r for r in output_rows}
    for r in read_log:
        if r['path'].startswith(str(OUT)+'/'):
            assert {k:r[k] for k in ('bytes','sha256')}=={k:output_by_path[r['path']][k] for k in ('bytes','sha256')}
    archive=ROOT/NAME;objects={};entries=[];total=0
    def add(z,logical,data,origin):
        nonlocal total
        ident=pin(data);total+=len(data)
        assert total<=64<<20 and len(entries)<4000
        sha=ident['sha256'];obj='objects/'+sha
        if sha not in objects:z.writestr(obj,data);objects[sha]=ident['bytes']
        else:assert objects[sha]==ident['bytes']
        entries.append(dict(logical_name=logical,source=origin,object=obj,**ident))
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        add(z,'source/PROTOCOL_FROZEN.json',protocol_raw,str(ROOT/'PROTOCOL_FROZEN.json'))
        lock=checked(ROOT/'ONCE.lock',pin(protocol_raw));assert lock==protocol_raw
        add(z,'output/ONCE.lock',lock,str(ROOT/'ONCE.lock'))
        for name,ref in protocol['sources'].items():add(z,'source/'+name,checked(ROOT/name,ref),str(ROOT/name))
        for r in output_rows:
            name=r['name'];assert '/' not in name and name not in ('','.','..')
            add(z,'output/'+name,checked(OUT/name,r),str(OUT/name))
        add(z,'output/OUTPUT_MANIFEST.json',manifest_raw,str(OUT/'OUTPUT_MANIFEST.json'))
        for ordinal,r in enumerate(original):add(z,f'input/{ordinal:04d}',checked(r['path'],r),r['path'])
        for r in attachments:add(z,'delivery/'+r['name'],r['text'].encode(),'fixed local saved attachment')
        index=dict(schema='hepta.content-addressed.complete-joint-filter-bundle.v1',logical_files=entries,
            original_event=protocol['event'],original_job=job,actual_scientific_reexecution=False,
            original_inputs=2149,original_outputs=1428,input_payloads_decoded_during_archive=False,
            source_inputs_outputs_complete_for_this_fixed_filter_event=True,
            restoration='Objects retain exact bytes and original source paths. Restore into an isolated root; never replay original once key. A new reproduction needs a new reviewed protocol and explicit path rebinding.')
        z.writestr('BUNDLE_MANIFEST.json',(json.dumps(index,sort_keys=True,separators=(',',':'))+'\n').encode())
    with archive.open('rb') as handle:os.fsync(handle.fileno())
    assert archive.stat().st_size<=64<<20
    with zipfile.ZipFile(archive) as z:
        assert set(z.namelist())=={'objects/'+sha for sha in objects}|{'BUNDLE_MANIFEST.json'}
        assert z.testzip() is None
        for sha,size in objects.items():assert pin(z.read('objects/'+sha))==dict(bytes=size,sha256=sha)
        assert json.loads(z.read('BUNDLE_MANIFEST.json'))==index
    digest=hashlib.sha256()
    with archive.open('rb') as handle:
        while chunk:=handle.read(1<<20):digest.update(chunk)
    receipt=dict(complete=True,path=str(archive),bytes=archive.stat().st_size,sha256=digest.hexdigest(),
        logical_files=len(entries),unique_objects=len(objects),zip_members=len(objects)+1,logical_file_bytes=total,
        all_member_CRC_and_SHA256_checked=True,original_durable_success_bound=True,input_files=2149,output_files=1428,
        input_payloads_decoded=0,new_scientific_executions=0,CPU=time.process_time(),wall=time.monotonic()-wall,
        Library_upload_attempted=False,Library_status='known quota; retained on original ROG research volume')
    body=(json.dumps(receipt,sort_keys=True,separators=(',',':'))+'\n').encode()
    with (ROOT/'COMPLETE_FILTER_ARCHIVE_RECEIPT.json').open('xb') as handle:
        handle.write(body);handle.flush();os.fsync(handle.fileno())
    fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
    print(body.decode(),end='',flush=True)
    assert time.process_time()<30 and time.monotonic()-wall<45
    signal.alarm(0)


if __name__=='__main__':main()
