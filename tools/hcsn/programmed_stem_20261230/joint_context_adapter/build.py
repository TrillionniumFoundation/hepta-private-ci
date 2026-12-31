"""Compile a private adapter stage from checked, untouched upstream programs and weights."""
from pathlib import Path
import sys,subprocess,json
D=Path(__file__).resolve().parent
OLD=D.parent/'joint_context_fusion'
sys.path.insert(0,str(OLD))
import runner as r
from runner import sha,check
SEAL='8923e2c3ef340a1fde822f59c134edea14803079ed10a361e2c7e63628cf80a9'
def compile_adapter(root,stage):
    for row in check(OLD/'SHA256SUMS',SEAL).decode().splitlines():
        digest,name=row.split()
        assert Path(name).name==name
        check(OLD/name,digest)
    np=r.build(root,stage)
    prefix,_=(stage/'fusion.rs').read_text().split('fn withdraw(')
    (stage/'adapter.rs').write_text(prefix+(D/'output.rs').read_text())
    with (stage/'kn.rs').open('a')as f:f.write('\n'+(D/'profile.rs').read_text())
    with (stage/'route.rs').open('a')as f:
        f.write('\nimpl Route {pub fn recent_capacity(&self)->usize{self.recent.capacity()}}\n')
    subprocess.run(['rustc','--edition','2024','-C','opt-level=3','-C','overflow-checks=on',
                    '-A','dead_code','adapter.rs','-o','adapter'],cwd=stage,check=True)
    return np

def inventory(stage):
    files={}
    for name in ['program','base']+['t'+str(j)for j in range(8)]:
        raw=(stage/name).read_bytes()
        files[name]=dict(sha256=sha(raw),bytes=len(raw))
    return dict(upstream=SEAL,files=files,stored_bytes=sum(v['bytes']for v in files.values()))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable checks')
    root,stage=(Path(v).resolve()for v in sys.argv[1:])
    stage.mkdir(mode=0o700)
    compile_adapter(root,stage)
    print(json.dumps(inventory(stage),sort_keys=True))
