"""Freeze and run original177 recovery; immutable receipts and no new RNG."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'
import argparse
from collections import Counter
from pathlib import Path
import resource,signal,sys,time,traceback
import io_tools as c
from regenerate177 import regenerate

HERE=Path(__file__).resolve().parent
RESTORED=HERE.parent/'root/transfer/qp_originals'


def freeze():
    import numpy as np
    import scipy
    names=['resource/DATASET.json','code/QP_DEVELOPMENT177.private.zip',
           'runs/qp_constraint_freeze_v2/TARGETS_V2.json','materials/MATERIALS_MANIFEST.json',
           'materials/fresh_interfaces_4304.py','materials/source_closure/SOURCE_IDENTITY.json']
    files={name:c.pin(c.read(RESTORED/name)) for name in names}
    source=c.load(RESTORED/'materials/source_closure/SOURCE_IDENTITY.json')
    for name,identity in source['files'].items():
        full='materials/source_closure/'+name
        c.read(RESTORED/full,identity);files[full]=identity
    model=HERE/'inputs/e6.json.gz'
    p=dict(schema='hepta-matched-input-recovery-v1',
        code={name:c.pin(c.read(HERE/name)) for name in ('prepare_matched_inputs.py','regenerate177.py','io_tools.py')},
        files=files,restored_root=str(RESTORED),output_root=str(HERE/'development_inputs_v1'),
        model=dict(file=str(model),**c.pin(c.read(model))),
        runtime=dict(python=sys.version,numpy=np.__version__,scipy=scipy.__version__),
        worlds=177,states=76984,new_worlds=0,entropy_calls=0,fitting=False,
        original_full_Actor_fixture_worlds=1,bit_identity_required=True,
        budget=dict(CPU_seconds=180,wall_seconds=240,AS_bytes=2*1024**3,storage_bytes=64*1024**2,single_core=True),
        production_adoption=False,failure_rule='preserve failure; no silent restart')
    receipt=c.save(HERE,'INPUT_RECOVERY_PROTOCOL.json',p)
    print(c.encoded(receipt).decode(),end='')


def run(path,digest):
    raw=c.read(path);assert c.pin(raw)['sha256']==digest
    p=c.load(path)
    for name,identity in p['code'].items():c.read(HERE/name,identity)
    root=Path(p['output_root']);root.mkdir(mode=0o700,exist_ok=False)
    started,cpu=time.monotonic(),time.process_time()
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU,(180,181));resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,4*1024**2))
    def expired(*args):raise TimeoutError('frozen recovery wall240')
    signal.signal(signal.SIGALRM,expired);signal.alarm(240)
    counts=Counter()
    result=dict(schema='hepta-matched-input-recovery-result-v1',completed=False,protocol=c.pin(raw),
        new_worlds=0,entropy_calls=0,parameter_updates=0)
    c.save(root,'START.json',p)
    try:
        for name,identity in p['files'].items():c.read(Path(p['restored_root'])/name,identity)
        import numpy as np
        import scipy
        assert p['runtime']==dict(python=sys.version,numpy=np.__version__,scipy=scipy.__version__)
        result['dataset']=regenerate(p,root,counts,np)
        result['completed']=True
    except BaseException as error:
        result.update(error=repr(error),traceback=traceback.format_exc())
    finally:
        signal.alarm(0)
        result.update(counts=dict(counts),CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-started,
            affinity=sorted(os.sched_getaffinity(0)),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        c.save(root,'RESULT.json',result)
    print(c.encoded(result).decode(),end='',flush=True)
    return 0 if result['completed'] else 1


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--freeze',action='store_true')
    ap.add_argument('--protocol',type=Path);ap.add_argument('--sha256');args=ap.parse_args()
    if args.freeze:freeze()
    else:raise SystemExit(run(args.protocol,args.sha256))
