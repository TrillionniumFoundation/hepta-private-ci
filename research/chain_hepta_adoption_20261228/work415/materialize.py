"""Rebuild both captured sets from the added text files. No network or compilation."""
import base64,hashlib,json,subprocess,sys,tempfile
from pathlib import Path
P=Path(__file__).resolve().parent
W=P.parent
def check(x,key):
    if not x:raise ValueError(key)
def same(p,b):
    p.parent.mkdir(exist_ok=True,parents=True)
    if not p.exists():
        with p.open('xb') as fp:fp.write(b)
    check(p.read_bytes()==b,p.name)
def run(folder,*args):
    return subprocess.run([sys.executable,'-ISBO',*args],cwd=folder,capture_output=True,check=True).stdout
def sha(b):return hashlib.sha256(b).hexdigest()
def demo():
    src=W/'typed_trace'
    arc=W/'work404/archive404.hrs'
    with tempfile.TemporaryDirectory() as t:
        t=Path(t)
        run(src,'export404.py',str(t/'archive.hrs'))
        same(arc,(t/'archive.hrs').read_bytes())
        for n,layout in [(409,'bundle'),(412,'parallel'),(412,'compact')]:
            pkg=W/f'work{n}'
            run(pkg,f'stripe{n}.py','pack',str(arc),str(t/layout),*([layout] if n==412 else []))
            for f in (t/layout).iterdir():same(pkg/layout/f.name,f.read_bytes())
    all_runs=[]
    for v,mod,layout in [(410,409,'bundle'),(414,412,'parallel')]:
        folder=W/f'work{v}'
        targets=W/f'work{mod}'/layout
        responses=folder/'responses'
        data=json.loads((folder/'capture.json').read_bytes())
        ids=[str(i+1)+r for i,roles in enumerate(['ABC','AC','BC','AB']) for r in roles]
        names={k+ext for k in ids for ext in ('.req','.json')}|{'index.bin',f'run{v}.json',f'observed{v}.json'}
        check(set(data)==names,'inventory')
        for name,b in data.items():same(responses/name,base64.b64decode(b,validate=True))
        check((responses/'index.bin').read_bytes()==(targets/'index.bin').read_bytes(),'directory')
        with tempfile.TemporaryDirectory() as tmp:
            for ident in ids:
                receipt=json.loads((responses/(ident+'.json')).read_bytes())
                pkt=base64.b64decode(receipt['encoded'],validate=True)
                f=responses/(ident+'.reply')
                same(f,pkt)
                package=targets/(ident[1]+'.pkg')
                check(receipt['provider']['package']==sha(package.read_bytes()),'package')
                response=Path(tmp)/f.name
                replay=run(folder,f'stripe{mod}.py','serve',str(package),str(f.with_suffix('.req')),str(response))
                check(response.read_bytes()==pkt and json.loads(replay)==receipt['reply'],'independent provider')
        output=run(folder,f'consumer{v}.py')
        check(output==(responses/f'run{v}.json').read_bytes(),'continuous replay')
        record=json.loads(output)
        check(sha(arc.read_bytes())==record['archive'],'archive')
        all_runs.append(record)
    a,b=all_runs
    keys=['roles','frame','hidden','visible','sequence','time','reused','retained','read']
    for x,y in zip(a['steps'],b['steps'],strict=True):
        check(all(x[k]==y[k]for k in keys),'snapshot parity')
    def cost(s):
        d=s['directory_bytes']
        return dict(directory=d,first=s['steps'][0]['cumulative']['wire_B']+d+32,
                    cold=s['ledger']['wire_B']+d+32,hot=s['ledger']['wire_B'],
                    with_descriptor=s['ledger']['wire_B']+d+32+s['fixture_descriptor_bytes'])
    return dict(deliveries=18,archive_sha256=a['archive'],previous=cost(a),aligned=cost(b))
if __name__=='__main__':print(json.dumps(demo(),indent=2,sort_keys=True))
