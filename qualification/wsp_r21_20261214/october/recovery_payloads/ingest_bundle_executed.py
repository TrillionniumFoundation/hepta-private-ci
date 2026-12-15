"""Local byte-only ingestion of a pinned stage0 recovery archive."""
import hashlib, io, json, os, stat, sys, tarfile, tempfile
from pathlib import Path
BASE = Path('/workspace/scratch/ef7f2d66edc9')
PUBLIC = BASE / 'hepta-wsp/qualification/wsp_r21_20261214/october/recovery_evidence'
MANIFEST_SHA = '1c7a226f9767255bb128ebae5b8cb0faef2866eec4bd2b1b08abd116f32bc1ae'
SOURCE_SHA = '18d0bf5e84716aa80e08a5deae24d468411b6eafc6d9afb7eefb60d778fb84bb'
def sha(b): return hashlib.sha256(b).hexdigest()
def publish(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert stat.S_ISREG(path.lstat().st_mode) and path.read_bytes() == body
        return False
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temporary=Path(f.name);f.write(body);f.flush();os.fsync(f.fileno())
    try: os.link(temporary,path)
    finally: temporary.unlink()
    return True
def main(metadata):
    os.umask(0o077)
    meta=json.loads(Path(metadata).read_text())
    tag=meta['tag'];assert tag in [f'v{i}' for i in range(5,14)]
    final=meta['result']; local=BASE/'pocket4_stage0_recovery_20261214'/Path(final['bundle_path']).name
    part=Path(str(local)+'.part'); blob=(part if part.exists() else local).read_bytes()
    assert len(blob)==final['bundle_bytes'] and sha(blob)==final['bundle_sha256']
    manifest=(BASE/'hepta-wsp/qualification/wsp_r20_20261214/october/data/stage0.json').read_bytes()
    assert sha(manifest)==MANIFEST_SHA
    rows={h['path']:h for d in json.loads(manifest)['days'] for h in d['hours']}
    assert len(rows)==88
    with tarfile.open(fileobj=io.BytesIO(blob),mode='r:gz') as tar:
        members=tar.getmembers(); names=[x.name for x in members]
        assert len(names)==len(set(names)) and len(names)<=89
        assert all(x.isfile() and not x.issym() and not x.islnk() and 0<=x.size<=4<<20 for x in members)
        assert set(names)-{'recovery.json'}<=set(rows)
        content={x.name:tar.extractfile(x).read() for x in members}
    receipt=content.pop('recovery.json');assert sha(receipt)==final['receipt_sha256']
    record=json.loads(receipt)
    assert record['stage']==0 and record['manifest_sha256']==MANIFEST_SHA and record['source_sha256']==SOURCE_SHA
    assert record['decoded_quotes'] is False and record['selection_or_final_accessed'] is False
    assert record['verified_hours']==len(content)==final['verified_hours']
    assert {x['path'] for x in record['hours']}==set(content)
    for name,b in content.items():
        expected=rows[name]
        assert len(b)==expected['bytes'] and sha(b)==expected['sha256']
    for row in record['hours']:
        assert row=={k:rows[row['path']][k] for k in ('path','bytes','sha256')}
    destination=BASE/'october_private'
    for name,b in content.items():
        q=destination/name
        assert q.parent.resolve().is_relative_to(destination.resolve())
        if q.exists():assert stat.S_ISREG(q.lstat().st_mode) and q.read_bytes()==b
    new=sum(publish(destination/name,b) for name,b in content.items())
    if not local.exists():part.replace(local)
    else:
        assert local.read_bytes()==blob
        if part.exists():part.unlink()
    local.chmod(0o600)
    PUBLIC.mkdir(parents=True,exist_ok=True)
    publish(PUBLIC/(tag+('_complete.json' if record['complete'] else '_failure.json')),receipt)
    publish(PUBLIC/('transport_'+tag+'.json'),(json.dumps(meta,indent=2,sort_keys=True)+'\n').encode())
    cached=[]
    for name,row in rows.items():
        q=destination/name
        if q.exists():
            assert stat.S_ISREG(q.lstat().st_mode)
            b=q.read_bytes();assert len(b)==row['bytes'] and sha(b)==row['sha256'];cached.append(name)
    receipt_import={'schema':'hepta.wsp.r21.stage0.cache-import.v1','tag':tag,'manifest_sha256':MANIFEST_SHA,'source_bundle_sha256':final['bundle_sha256'],'verified_in_bundle':len(content),'new_files':new,'existing_exact':len(content)-new,'verified_total':len(cached),'paths':cached,'decoded_quotes':False,'selection_or_final_accessed':False}
    publish(PUBLIC/('cache_import_'+tag+'.json'),(json.dumps(receipt_import,indent=2,sort_keys=True)+'\n').encode())
    print(json.dumps(receipt_import,sort_keys=True))
if __name__=='__main__': main(sys.argv[1])
