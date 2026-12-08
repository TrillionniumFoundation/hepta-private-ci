"""One formal 3/15-second-per-arm CPU study, using frozen packaged inputs."""
import hashlib
import json
import lzma
import os
from pathlib import Path
import subprocess
import sys
import time
import zipfile


def main():
    root=Path(__file__).resolve().parent
    manifest=json.loads((root/'PACKAGE_MANIFEST.json').read_text())
    if not (root/'law.npz').exists():
        shuffled=lzma.decompress((root/'law.npz.xz').read_bytes())
        n=len(shuffled)-len(shuffled)%16;size=n//16
        restored=bytearray(len(shuffled))
        for i in range(16):restored[i:n:16]=shuffled[i*size:(i+1)*size]
        restored[n:]=shuffled[n:]
        if hashlib.sha256(restored).hexdigest()!=manifest['files']['law.npz']:
            raise ValueError('lossless law restoration differs from original')
        (root/'law.npz').write_bytes(restored)
    for name,identity in manifest['files'].items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=identity:
            raise ValueError('package file differs: '+name)
    output=root/'results'
    if output.exists():raise FileExistsError('results exists; reconcile prior execution before rerunning')
    env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1'}
    cmd=[sys.executable,str(root/'run_receiver_comparison.py'),'--source',str(root/'source'),
         '--law',str(root/'law.npz'),'--models',str(root/'parents'),'--data',str(root/'data'),
         '--out',str(output),'--budgets','3','15']
    started=time.perf_counter();subprocess.run(cmd,check=True,env=env)
    elapsed=time.perf_counter()-started
    receipt={'wall_seconds':elapsed,'scope':'Full comparison CLI child process including startup, fit, evaluation and receipts; excludes package acquisition/verification and final export.',
             'package_manifest_sha256':hashlib.sha256((root/'PACKAGE_MANIFEST.json').read_bytes()).hexdigest()}
    (output/'CLOUD_ENTRY_TIMING.json').write_text(json.dumps(receipt,indent=2)+'\n')
    archive=root/'results_bundle.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for path in sorted(output.rglob('*')):
            if path.is_file():z.write(path,str(path.relative_to(output)))
    report=json.loads((output/'REPLAY_RESULT.json').read_text())
    print('PAIRED_COMPLETE',json.dumps({'timing':receipt,'methods':report['methods'],'paired':report['paired'],
         'archive':str(archive),'archive_sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'archive_bytes':archive.stat().st_size}),flush=True)


if __name__=='__main__':main()
