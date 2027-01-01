"""Create-only transport of reviewed source and exact pre-existing metadata bytes."""
from pathlib import Path
import hashlib,json,os,resource,signal,sys,time

def main():
    wall=time.monotonic();os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU,(10,11))
    resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(2<<20,2<<20))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});signal.alarm(20)
    raw=sys.stdin.buffer.read((1<<20)+1);assert len(raw)<=1<<20
    bundle=json.loads(raw);root=Path(bundle['root'])
    assert str(root)=='/home/qian-qi/wsp0b80-old196-development177-risk-support-audit-v1'
    for part in root.parents:assert not part.is_symlink()
    assert not root.exists();root.mkdir(mode=0o700)
    rows=[];total=0
    def save(name,body,expected,origin):
        nonlocal total
        assert type(name) is str and '/' not in name and name not in ('','.','..')
        ident=dict(bytes=len(body),sha256=hashlib.sha256(body).hexdigest());assert ident==expected
        total+=len(body);assert total<=2<<20
        path=root/name
        with path.open('xb') as h:h.write(body);h.flush();os.fsync(h.fileno())
        assert path.read_bytes()==body
        rows.append(dict(name=name,origin=origin,**ident))
    for item in bundle['source_files']:
        save(item['name'],item['text'].encode(),{k:item[k] for k in ('bytes','sha256')},'captured exact frozen local bytes')
    for item in bundle['metadata_copies']:
        source=Path(item['source'])
        for part in (source,*source.parents):assert not part.is_symlink()
        assert source.is_file() and source.stat().st_size==item['bytes'] and item['bytes']<=1<<20
        body=source.read_bytes()
        save(item['name'],body,{k:item[k] for k in ('bytes','sha256')},str(source))
    result=dict(complete=True,root=str(root),files=rows,bytes=total,
        source_payload_sha256=hashlib.sha256(raw).hexdigest(),
        metadata_byte_copy_only=True,target_imports=0,original_archive_reads=0,
        action_asset_decodes=0,CPU=time.process_time(),wall=time.monotonic()-wall)
    body=(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n').encode()
    with (root/'BYTE_STAGE_RECEIPT.json').open('xb') as h:h.write(body);h.flush();os.fsync(h.fileno())
    print(json.dumps(result,sort_keys=True),flush=True)
    assert time.process_time()<10 and time.monotonic()-wall<20
    signal.alarm(0)

if __name__=='__main__':main()
