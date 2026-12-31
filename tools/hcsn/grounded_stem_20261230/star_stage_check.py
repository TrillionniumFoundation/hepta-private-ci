"""Require the isolated inference subset to reproduce all outputs without golden forecast files."""
import sys,tempfile,subprocess,json,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import star_stage as st
def need(x,msg):
    if not x:
        raise ValueError(msg)

def prompt(i):
    n=(1,2,5,8)[i//2%4]
    history=[]
    for _ in range(n-1):
        history.extend([['customer','I need a room.'],['agent','Please continue.']])
    text='My pleasure. ' if i&16 else ''
    if i&8:
        text+='Anything else'+('?' if i&1 else '.')
    else:
        text+='Your ticket is confirmed.' if i&1 else 'I see.'
    return history+[['customer','Thanks.' if i&32 else 'Room for two.'],['agent',text]]
from hashlib import sha256

def run(host,weights):
    with tempfile.TemporaryDirectory(prefix='star-test-') as folder:
        base=Path(folder)
        out=base/'run'
        info=st.stage(host,out,True)
        root=out/'tools/hcsn/grounded_stem_20261230'
        for k in ['star_bank.json','star_load_check.py','star_vectors.json','star_counts.json','star_full.json']:
            need(not (root/k).exists(),'answers')
        need(set(json.loads((root/'star_isolated.json').read_bytes())['manifest'])=={'pin','rows','scale'},'header')
        cmd=[sys.executable,'-IB',str(root/'star_load.py'),str(weights.resolve())]
        env=dict(PATH=os.defpath,HOME=str(base),TMPDIR=str(base),OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
        xs=json.dumps([prompt(i) for i in range(64)]).encode()
        completed=subprocess.run(cmd,input=xs,capture_output=True,env=env,cwd=out,check=True,timeout=180)
        v=json.loads(completed.stdout)
        target=json.loads((st.HERE/'star_vectors.json').read_bytes())['full']['adaptive']
        need([r['q32'] for r in v]==target and [r['address'] for r in v]==list(range(64)),'mismatch')
        info.update(sha_answers=sha256(completed.stdout).hexdigest(),n=len(target),probs=128)
        try:
            st.stage(host,out,True)
        except ValueError:
            pass
        else:
            raise ValueError('existing directory')
        # A new mock host is missing one file. The destination must stay absent.
        fake=base/'stub'
        fake.mkdir()
        try:
            st.stage(fake,base/'no-write')
        except (FileNotFoundError,ValueError):
            pass
        else:
            raise ValueError('missing source')
        need(not (base/'no-write').exists(),'premature write')
    need(not base.exists(),'cleanup')
    return dict(info,removed=True,refusals=2)
if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True))
