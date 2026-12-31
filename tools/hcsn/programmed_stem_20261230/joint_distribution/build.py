"""Build the offline research bundle outside the checkout. No credentials, caches or device traces."""
from pathlib import Path
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
import sys,subprocess,tempfile,hashlib,json,os
D=Path(__file__).resolve().parent
P=D.parent/'joint_portable'
L=D.parent/'quantity_language'
FILES={D:'run.py replay.py README_ZH.md EXPORTED.json REPLAY.json',
       P:'kernels.py restore.py SEEDS.json 05.b64 10.b64 AUDIT.json ROUNDING.json',
       L:'vocab.py correct.py lex.py GRAFT.json REVISION.json DENSE.json DENSE2.json'}
def h(b):return hashlib.sha256(b).hexdigest()
def build(out):
    parts={n:(p/n).read_bytes() for p,names in FILES.items() for n in names.split()}
    parts['SHA256SUMS']=''.join(h(v)+'  '+k+'\n' for k,v in sorted(parts.items())).encode()
    with ZipFile(out,'x') as z:
        for k,b in sorted(parts.items()):
            item=ZipInfo(k,date_time=(2026,12,31,0,0,0))
            item.external_attr=0o100644<<16
            z.writestr(item,b,compress_type=ZIP_DEFLATED,compresslevel=9)
    with tempfile.TemporaryDirectory() as tmp,ZipFile(out) as z:
        assert sorted(z.namelist())==sorted(parts) and all(z.read(k)==b for k,b in parts.items())
        z.extractall(tmp)
        def launch(*args):
            env=dict(os.environ,OPENBLAS_NUM_THREADS='1')
            return json.loads(subprocess.run([sys.executable,'-B',*args],cwd=tmp,env=env,stdout=subprocess.PIPE,check=True).stdout)
        ref=json.loads(parts['REPLAY.json'])
        assert launch('replay.py')==ref
        for key in ('05','10'):
            info=launch('restore.py','--tier',key)
            assert info[key]['manifest']==ref[key+'0']['parent_manifest']
        print(json.dumps(dict(file=out.name,bytes=out.stat().st_size,digest=h(out.read_bytes()),entries=len(parts),
             restored=['05','10'],replay_matches=True),indent=1,sort_keys=True))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    build(Path(sys.argv[1]))
