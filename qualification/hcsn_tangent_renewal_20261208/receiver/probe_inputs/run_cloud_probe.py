"""Run the unlabelled three-parent probe in one CPU worker.

Entrypoint: OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python run_cloud_probe.py
Dependencies: Python 3 + NumPy only. Expected CPU wall time below one minute.
"""
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys


def main():
    here=Path(__file__).resolve().parent;resultdir=here/'results';resultdir.mkdir(exist_ok=True)
    manifest=json.loads((here/'PROBE_MANIFEST.json').read_text())
    for file,identity in manifest['implementation_sha256'].items():
        assert hashlib.sha256((here/file).read_bytes()).hexdigest()==identity
    for key,file in [('receiver_sha256','receiver_original.py'),('law_sha256','law.npz')]:
        assert hashlib.sha256((here/file).read_bytes()).hexdigest()==manifest[key]
    env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1'}
    for entry in manifest['parents']:
        seed=entry['seed']
        for key,file in [('keys_sha256',f'keys_{seed}.npz'),('probe_parent_sha256',f'parent_{seed}.npz')]:
            assert hashlib.sha256((here/file).read_bytes()).hexdigest()==entry[key]
        cmd=[sys.executable,str(here/'validate_receiver_jvp.py'),'--receiver',str(here/'receiver_original.py'),
             '--law',str(here/'law.npz'),'--parent',str(here/f'parent_{seed}.npz'),
             '--keys',str(here/f'keys_{seed}.npz'),'--out',str(resultdir/f'parent_{seed}.json')]
        subprocess.run(cmd,check=True,env=env)
    summary={'scope':manifest['intent'],'platform':platform.platform(),'python':sys.version,
             'parents':[json.loads((resultdir/f'parent_{s}.json').read_text()) for s in (271,577,911)]}
    (resultdir/'SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n')
    print('PROBE_COMPLETE',str(resultdir/'SUMMARY.json'),flush=True)


if __name__=='__main__':main()
