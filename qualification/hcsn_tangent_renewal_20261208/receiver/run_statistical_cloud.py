"""Run the separate frozen statistical program after the paired study finishes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import zipfile


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--paired-root',type=Path,required=True)
    ap.add_argument('--out',type=Path)
    a=ap.parse_args();root=Path(__file__).resolve().parent
    manifest=json.loads((root/'EXPLORATORY_PACKAGE.json').read_text())
    for name,identity in manifest['program_files'].items():
        if sha(root/name)!=identity:raise ValueError('frozen program changed: '+name)
    for name,identity in manifest['input_files'].items():
        if sha(a.paired_root/name)!=identity:raise ValueError('frozen input changed: '+name)
    output=a.out or root/'statistical_results'
    if output.exists():raise FileExistsError('study output exists; reconcile before rerunning')
    env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1'}
    command=[sys.executable,str(root/'statistical_receiver_wsp.py'),
        '--receiver',str(a.paired_root/'source'/'receiver.py'),
        '--law',str(a.paired_root/'law.npz'),'--parents',str(a.paired_root/'parents'),
        '--data',str(a.paired_root/'data'),'--out',str(output)]
    start=time.perf_counter();subprocess.run(command,check=True,env=env)
    receipt={'wall_seconds':time.perf_counter()-start,
        'scope':'Whole compile and development CLI child including startup. Excludes package acquisition/verification and result export.',
        'exploratory_package_sha256':sha(root/'EXPLORATORY_PACKAGE.json')}
    (output/'ENTRY_TIMING.json').write_text(json.dumps(receipt,indent=2)+'\n')
    archive=output.with_suffix('.zip')
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for path in sorted(output.iterdir()):
            if path.is_file():z.write(path,path.name)
    report=json.loads((output/'DEVELOPMENT_RESULT.json').read_text())
    print('STATISTICAL_PROGRAM_COMPLETE',json.dumps({'development':report,'timing':receipt,
        'archive':str(archive),'archive_sha256':sha(archive),'archive_bytes':archive.stat().st_size}),flush=True)


if __name__=='__main__':main()
