"""Replay only the synthetic routing and graph experiment. Never executes archive members."""
from pathlib import Path
import hashlib,math,shutil,subprocess,sys,json,tempfile
if not __debug__:raise RuntimeError('Enable checks')
root=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def same(a,b,trace):
    if isinstance(a,dict):
        assert set(a)==set(b),trace
        for k in a:
            if k!='numpy':same(a[k],b[k],trace+'/'+k)
    elif isinstance(a,list):
        for k,(u,v) in enumerate(zip(a,b,strict=True)):same(u,v,trace+'/'+str(k))
    elif type(a)==float:
        assert math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-12),trace
    else:assert type(a)==type(b) and a==b,(trace,a,b)
def main(d):
    files=(root/'RELEASE.txt').read_text().splitlines()
    assert all(x==Path(x).name and x and not (root/x).is_symlink() for x in files)
    checks=(root/'CHECKSUMS.sha256').read_text().splitlines()
    assert checks==[sha(root/k)+'  '+k for k in files if k!='CHECKSUMS.sha256']
    outputs=['PANEL.json','BASELINES.json','VERIFIED.json','SCORES.json','REPAIR.json','ALIGNMENT.json','SYNC.json','PATHS.json']
    for name in files:
        if name not in outputs:shutil.copyfile(root/name,d/name)
    for script,output in zip(['make_panel','score','portable','score','repair','alignment','sync','paths'],outputs,strict=True):
        subprocess.run([sys.executable,'-B',script+'.py'],cwd=d,check=True,stdout=subprocess.DEVNULL)
        same(json.loads((root/output).read_bytes()),json.loads((d/output).read_bytes()),output)
        print(output,'checked')
if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='transfer-replay-') as tmp:main(Path(tmp))
