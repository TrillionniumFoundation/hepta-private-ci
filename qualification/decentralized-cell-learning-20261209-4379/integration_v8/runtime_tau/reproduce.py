"""Offline reconstruction. Does not execute provider source or request simulator records."""
from pathlib import Path
import hashlib,json,math,subprocess,shutil,sys,tempfile
if not __debug__:raise RuntimeError('Enable assertions')
root=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_bytes())
def run(tmp):
    names=(root/'RELEASE.txt').read_text().splitlines()
    assert len(names)==len(set(names)) and all(a and Path(a).name==a and not (root/a).is_symlink() for a in names)
    actual=[sha(root/a)+'  '+a for a in names if a!='CHECKSUMS.sha256']
    assert (root/'CHECKSUMS.sha256').read_text().splitlines()==actual
    for a in names:
        if a not in ('VERIFIED.json','GEOMETRY.json'):shutil.copyfile(root/a,tmp/a)
    archive='qwen_route_service.tar.xz'
    payload=b''.join((tmp/(archive+'.part'+str(j))).read_bytes() for j in (1,2))
    assert len(payload)==654784 and hashlib.sha256(payload).hexdigest()==read(root/'VERIFIED.json')['archive_sha256']
    with (tmp/archive).open('xb') as f:f.write(payload)
    def go(script):
        subprocess.run([sys.executable,'-B',script+'.py'],cwd=tmp,check=True,stdout=subprocess.DEVNULL)
    go('portable')
    original=read(root/'VERIFIED.json')
    check=read(tmp/'VERIFIED.json')
    assert check==original
    print('verified',check['actual_forwards'],'rows and',check['Q24_coordinates_checked'],'coordinates')
    go('geometry')
    expected=read(root/'GEOMETRY.json')
    replay=read(tmp/'GEOMETRY.json')
    assert set(expected)==set(replay)
    for k,a in expected.items():
        b=replay[k]
        if type(a)==float:assert math.isclose(a,b,abs_tol=1e-12,rel_tol=1e-9),(k,a,b)
        elif k!='numpy':assert a==b,k
    print('verified packed Gram hash, finite-field rank and kernel diagnostics')
if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='offline-encoder-') as tmp:run(Path(tmp))
