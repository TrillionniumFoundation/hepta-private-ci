"""Relocatable offline qualification replay, including one expected failure."""
import argparse
from hashlib import sha256
from importlib.metadata import version
import json,os
from pathlib import Path
import shutil,subprocess,sys,tempfile,time

HERE=Path(__file__).resolve().parent
EXTERNAL='reflected_channel_parameter_jvp_v2.py'
STAGES=(
    ('','qualify'),
    ('DISCRETE_','discrete_qualify'),
    ('NETWORK_','network_qualify'),
    ('CORRECTED_','corrected'),
    ('BOUNDED_','bounded_qualify'),
    ('INTERVAL_','interval'),
    ('CONTINUUM_','continuum_qualify'),
    ('HISTORY_','history_qualify'),
    ('KNOT_','knot_qualify'),
    ('KNOT_V2_','knot_qualify_v2'),
)
TIMINGS={'wall','seconds','total_seconds','fit_with_diagnostics_seconds'}


def canonical(x):
    if isinstance(x,dict):
        return {k:canonical(v) for k,v in x.items() if k not in TIMINGS}
    if isinstance(x,list):return [canonical(v) for v in x]
    return x


def signature(doc):
    condensed=json.dumps(canonical(doc),sort_keys=True,separators=(',',':'),allow_nan=False)
    return sha256(condensed.encode()).hexdigest()


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify():
    files={k:digest(HERE.parent/k) for k in [EXTERNAL,'temporal_flow/__init__.py',
                                            'temporal_flow/requirements.txt']}
    stages=[]
    for prefix,module in STAGES:
        pin=HERE/((prefix or 'SOURCE_')+'MANIFEST.json')
        frozen=HERE/(prefix+'RESULT.json')
        for f in (pin,frozen):files['temporal_flow/'+f.name]=digest(f)
        record=json.loads(frozen.read_text())
        if record['manifest']!=digest(pin):raise ValueError('manifest mismatch '+module)
        if record['passed']!=(prefix!='KNOT_'):raise ValueError('unexpected frozen status '+module)
        refs=json.loads(pin.read_text())['sources']
        for k,h in refs.items():
            if k!=EXTERNAL and (Path(k).parent!=Path('temporal_flow') or Path(k).name.startswith('.')):
                raise ValueError('nonlocal reference '+k)
            if digest(HERE.parent/k)!=h:raise ValueError('changed source '+k)
            files[k]=h
        stages.append(dict(module=module,manifest=digest(pin),file_count=len(refs),
                           snapshot=digest(frozen),reference=signature(record),
                           expected_status=record['passed']))
    return files,stages


def run(verify_only):
    files,stages=verify()
    report=dict(python=sys.version.split()[0],packages={k:version(k) for k in ['numpy','scipy','mpmath']},
            stages=stages,external=EXTERNAL,external_digest=files[EXTERNAL],file_count=len(files),
            ignored_timing_keys=sorted(TIMINGS),verify_only=verify_only,
            original_caveats=['network_qualify had unequal starting logits',
                              'knot_qualify failed exact cross-mode prefix equality'])
    if verify_only:
        report['integrity']=True
        return report
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1')
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        math=Path(tmp)/'math'
        dst=math/'temporal_flow'
        dst.mkdir(parents=True)
        for f,h in files.items():
            shutil.copyfile(HERE.parent/f,math/f)
            if digest(math/f)!=h:raise ValueError('copy mismatch '+f)
        for r in stages:
            output=dst/'replay.json'
            command=[sys.executable,'-E','-s','-B','-m','temporal_flow.'+r['module'],output.name]
            start=time.perf_counter()
            done=subprocess.run(command,env=env,cwd=math,text=True,capture_output=True)
            r['elapsed']=time.perf_counter()-start
            r['exit']=done.returncode
            if output.is_file():
                try:
                    doc=json.loads(output.read_text())
                    r['recomputed']=signature(doc)
                    r['observed_status']=doc.get('passed')
                except Exception:r['invalid_json']=True
                output.unlink()
            r['reproduced']=(done.returncode==int(not r['expected_status']) and
                         r.get('observed_status')==r['expected_status'] and
                         r.get('recomputed')==r['reference'])
            print(r['module'],r['reproduced'],r['elapsed'],file=sys.stderr,flush=True)
            if not r['reproduced']:
                print(done.stdout[-800:],done.stderr[-800:],file=sys.stderr,flush=True)
    report['integrity']=True
    report['all_reproduced']=all(r['reproduced'] for r in stages)
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--verify-only',action='store_true')
    parser.add_argument('--record')
    opt=parser.parse_args()
    if opt.record and (Path(opt.record).name!=opt.record or not opt.record.endswith('.json')):
        raise ValueError('local JSON name required')
    payload=run(opt.verify_only)
    if opt.record:
        with (HERE/opt.record).open('x') as stream:json.dump(payload,stream,indent=2)
    else:print(json.dumps(payload,indent=2))
    if not payload.get('all_reproduced',True):raise SystemExit(1)

