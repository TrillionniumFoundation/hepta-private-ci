"""Standalone offline Kaggle CPU payload. Placeholders filled by build.py."""
from pathlib import Path
import os,sys,io,base64,hashlib,json,tarfile,tempfile,subprocess,time
sha=lambda b:hashlib.sha256(b).hexdigest()
INPUT_SHA='0a4e9410af0d083d3ccd6349123386c3a3bfadaee7247a6b5f02591221d6ba59'
PROBE_SHA='e28f3ba73f31943b81d3828fac9cf29e547fd4b1b745b23c7f8da0c2c8765983'
PROTOCOL_SHA='41d55447130baeea96ceb3efdb43b47385d91ae963837d7558074a93724b1b47'
INPUTS='__FROZEN_INPUTS__'
PROBE='__FROZEN_PROBE__'
def prepare(d):
    inputs=base64.b64decode(INPUTS,validate=True)
    source=base64.b64decode(PROBE,validate=True)
    assert sha(inputs)==INPUT_SHA and sha(source)==PROBE_SHA
    compile(source,'shape.py','exec')
    with (d/'shape.py').open('xb') as f:f.write(source)
    db=d/'dybase'
    db.mkdir()
    with tarfile.open(fileobj=io.BytesIO(inputs),mode='r:xz') as t:
        assert len(t.getnames())==len(set(t.getnames()))==22
        for m in t:
            p=Path(m.name)
            assert m.isfile() and m.size<=131072
            assert p.name and not p.is_absolute() and '..' not in p.parts
            assert p.parts[0] not in ('outputs','shape_result.json')
            dst=db/p
            dst.parent.mkdir(parents=True,exist_ok=True)
            with dst.open('xb') as f:f.write(t.extractfile(m).read())
    assert not (db/'outputs').exists()
    for a in json.loads((db/'INPUT_MANIFEST.json').read_bytes())['files']:
        buf=(db/a['path']).read_bytes()
        assert len(buf)==a['bytes'] and sha(buf)==a['sha256']
    return db
def run():
    started=time.monotonic()
    env=os.environ.copy()
    for k in ['OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS']:env[k]='1'
    env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONHASHSEED='0')
    log=dict(schema='shape-transport-single-cpu-v1',input_sha256=INPUT_SHA,shape_sha256=PROBE_SHA,protocol_sha256=PROTOCOL_SHA,
             uploads='frozen unit fixture and probe',network_requested=False,package_install_attempts=0,new_user_rows=0,
             child_timeout_seconds=540,wrapper_sha256=sha(Path(__file__).read_bytes()),launch_count=0)
    out=Path.cwd()/'shape_evidence.tar.xz'
    with tempfile.TemporaryDirectory(prefix='dyadic-shape-') as tmp:
        d=Path(tmp)
        db=prepare(d)
        log['launch_count']+=1
        result=subprocess.run([sys.executable,'-B','shape.py','--root',str(db)],cwd=d,env=env,capture_output=True,timeout=540)
        log.update(returncode=result.returncode,stdout_sha256=sha(result.stdout),stderr_sha256=sha(result.stderr),
                   stderr_bytes=len(result.stderr),stdout_bytes=len(result.stdout))
        probe=db/'shape_result.json'
        if probe.is_file():
            packet=json.loads(probe.read_bytes())
            assert packet['implemented_source_sha256']==PROBE_SHA and packet['unit_fixture_only']
            log.update(shape_result_sha256=sha(probe.read_bytes()),runtime=packet['runtime'],
                       control_exit=packet['dyadic_control']['returncode'],
                       gate=packet['dyadic_control'].get('v3_gate_passed'),v2=packet['dyadic_control'].get('v2_result_unchanged'))
        members=([probe] if probe.is_file() else [])+[k for k in sorted((db/'outputs').rglob('*')) if k.is_file()]
        with tarfile.open(out,'x:xz') as t:
            for item in members:
                assert item.is_file() and not item.is_symlink()
                assert item.resolve().is_relative_to(db.resolve())
                t.add(item,arcname=item.relative_to(db).as_posix(),recursive=False)
        log.update(file_count=len(members),archive_sha256=sha(out.read_bytes()),archive_bytes=out.stat().st_size,
                   wall_seconds=time.monotonic()-started)
        print(json.dumps(log,sort_keys=True),flush=True)
        if result.returncode!=0 or not probe.is_file():
            print(result.stderr.decode(errors='replace')[-800:],file=sys.stderr)
            raise RuntimeError('shape probe failure')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    run()
