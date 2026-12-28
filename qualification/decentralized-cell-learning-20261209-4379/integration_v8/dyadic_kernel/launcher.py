"""Private offline HCSN scale experiment. No data services or package changes."""
from pathlib import Path
import io,base64,hashlib,json,os,sys,subprocess,tarfile,tempfile,time
sha=lambda b:hashlib.sha256(b).hexdigest()
INPUT_SHA='0a4e9410af0d083d3ccd6349123386c3a3bfadaee7247a6b5f02591221d6ba59'
FROZEN='__SOURCE_TAR__'
DYNAMIC='__DYNAMIC__'
NUMERIC='__NUMERIC__'
KERNEL='__KERNEL__'
CASES='__CASES__'
PROTOCOL='__PROTOCOL__'
def prepare(d):
    raw=base64.b64decode(FROZEN,validate=True)
    assert sha(raw)==INPUT_SHA
    db=d/'dybase'
    db.mkdir()
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:xz') as t:
        assert len(t.getnames())==len(set(t.getnames()))==22
        for m in t:
            p=Path(m.name)
            assert m.isfile() and m.size<=131072 and p.name and not p.is_absolute() and '..' not in p.parts
            assert p.parts[0] not in ('outputs','shape_result.json')
            dst=db/p
            dst.parent.mkdir(exist_ok=True,parents=True)
            with dst.open('xb') as f:f.write(t.extractfile(m).read())
    for r in json.loads((db/'INPUT_MANIFEST.json').read_bytes())['files']:
        b=(db/r['path']).read_bytes()
        assert len(b)==r['bytes'] and sha(b)==r['sha256']
    for name,blob in [('cases.py',CASES),('dynamic.py',DYNAMIC),('kernel.c',KERNEL),('kernels.py',NUMERIC)]:
        src=base64.b64decode(blob,validate=True)
        if name.endswith('.py'):compile(src,name,'exec')
        with (d/name).open('xb') as f:f.write(src)
    return db
def run():
    if not __debug__:raise RuntimeError('Assertions required')
    start=time.monotonic()
    env=os.environ.copy()
    for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
        env[k]='1'
    env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONHASHSEED='0')
    report=dict(schema='private-dynamic-33-v1',original_inputs=INPUT_SHA,protocol=PROTOCOL,
                wrapper_sha256=sha(Path(__file__).read_bytes()),runs=1,network_requested=False,
                installed_dependencies=0,original_four_rows_reused=False,synthetic_episodes=33,new_user_rows=0)
    archive=Path.cwd()/'dynamic_evidence.tar.xz'
    with tempfile.TemporaryDirectory(prefix='hcsn-study-') as temp:
        d=Path(temp)
        db=prepare(d)
        destination=d/'scale-results'
        process=subprocess.run([sys.executable,'-B','dynamic.py',str(db),str(destination)],cwd=d,env=env,
                               timeout=540,capture_output=True)
        report.update(exit_code=process.returncode,stderr_bytes=len(process.stderr),stderr_sha256=sha(process.stderr))
        if process.returncode:
            print(json.dumps(report),flush=True)
            print(process.stderr.decode(errors='replace')[-1600:],file=sys.stderr)
            raise RuntimeError('Numerical study failed')
        report['summary']=json.loads(process.stdout)
        assert sorted(m.name for m in destination.iterdir())==['INDEX.json','INPUTS.json','TRACES.bin']
        record=json.loads((destination/'INDEX.json').read_bytes())
        assert len(record['tracks'])==32 and record['episodes']==33 and record['ticks_per_episode']==8
        with tarfile.open(archive,'x:xz') as t:
            for p in sorted(destination.iterdir()):
                assert p.is_file() and not p.is_symlink()
                t.add(p,arcname=p.name,recursive=False)
        report.update(archive_sha256=sha(archive.read_bytes()),archive_bytes=archive.stat().st_size,
                      wall_seconds=time.monotonic()-start)
        print(json.dumps(report,sort_keys=True),flush=True)
if __name__=='__main__':run()
