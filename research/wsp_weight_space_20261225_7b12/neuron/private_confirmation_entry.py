"""Generate a source-bound private-input launcher with no network reads."""

def source(input_identity,protocol_identity):
    prefix='INPUT='+repr(input_identity)+chr(10)+'PROTOCOL='+repr(protocol_identity)+chr(10)
    body='''
import hashlib,io,json,os,stat,sys,traceback,zipfile
from pathlib import Path
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()+bytes([10])
def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
root=Path.cwd().resolve()
assert not (root/'SUMMARY.json').exists()
for i in range(20):
    with zipfile.ZipFile(root/('EVIDENCE_%02d.zip'%i),'x',zipfile.ZIP_STORED) as z:z.writestr('MANIFEST.json',b'{}'+bytes([10]))
summary=dict(schema='hepta-confirm256-private-launcher-v1',completed=False,phase='input-verification',new_worlds=0,parameter_updates=0)
(root/'SUMMARY.json').write_bytes(canonical(summary))
try:
    path=root.parent/'inputs'/INPUT['name']
    assert path.is_file() and not path.is_symlink() and path.stat().st_nlink==1 and path.stat().st_size<=4*1024**2
    before=path.stat();raw=path.read_bytes();after=path.stat()
    assert (before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns)
    assert pin(raw)=={k:INPUT[k] for k in ('bytes','sha256')}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist();assert len(names)==len(set(names)) and len(names)<=128
        assert sum(row.file_size for row in z.infolist())<=8*1024**2
        manifest=json.loads(z.read('MANIFEST.json'));assert set(manifest)==set(names)-{'MANIFEST.json'}
        for name,identity in manifest.items():
            relative=Path(name);assert not relative.is_absolute() and '..' not in relative.parts
            info=z.getinfo(name);assert stat.S_IFMT(info.external_attr>>16)==stat.S_IFREG and info.file_size<=4*1024**2
            data=z.read(name);assert pin(data)==identity
            target=root/relative;target.parent.mkdir(parents=True,exist_ok=True)
            fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
    assert pin((root/'CONFIRMATION256_PROTOCOL.json').read_bytes())==PROTOCOL
    sys.path.insert(0,str(root/'program'))
    from confirm256_cloud import run
    run(root/'CONFIRMATION256_PROTOCOL.json',PROTOCOL['sha256'])
except BaseException as error:
    try:summary=json.loads((root/'SUMMARY.json').read_bytes())
    except (OSError,ValueError):pass
    summary.update(completed=False,launcher_error=repr(error),launcher_traceback=traceback.format_exc())
    (root/'SUMMARY.json').write_bytes(canonical(summary))
    raise
'''
    return (prefix+body).encode()
