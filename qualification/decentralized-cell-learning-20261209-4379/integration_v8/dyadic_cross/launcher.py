"""Private offline CPU execution for the post hoc numerical validation."""
from pathlib import Path
import os,sys,json,zlib,base64,tempfile,subprocess,hashlib
sha=lambda x:hashlib.sha256(x).hexdigest()
PROTOCOL='__PROTO__'
BLOBS=__BLOBS__
def main():
    destination=Path.cwd()/'ROUNDING.json.xz'
    assert not destination.exists()
    env=os.environ.copy()
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
        env[key]='1'
    env.update(PYTHONHASHSEED='0',PYTHONDONTWRITEBYTECODE='1')
    with tempfile.TemporaryDirectory(prefix='rounding-control-') as tmp:
        d=Path(tmp)
        assert set(BLOBS)=={'digits.py','MOMENTS.json','integer.py','certified.py','solver.c','trial.py'}
        for file,(digest,body) in BLOBS.items():
            b=zlib.decompress(base64.b64decode(body,validate=True))
            assert sha(b)==digest
            with (d/file).open('xb') as f:f.write(b)
        run=subprocess.run([sys.executable,'-B','trial.py',str(destination)],env=env,cwd=d,timeout=515,capture_output=True)
        report=dict(stage='rounding-digits',protocol=PROTOCOL,payload=sha(Path(__file__).read_bytes()),
            exit_code=run.returncode,stderr_sha256=sha(run.stderr),stderr_bytes=len(run.stderr))
        if run.returncode:
            print(json.dumps(report))
            print(run.stderr.decode(errors='replace')[-1300:],file=sys.stderr)
            raise RuntimeError('validation failed')
        result=json.loads(run.stdout)
        assert destination.is_file() and sha(destination.read_bytes())==result['sha256'] and destination.stat().st_size==result['size']
        report.update(result=result)
        print(json.dumps(report,sort_keys=True))
if __name__=='__main__':main()
