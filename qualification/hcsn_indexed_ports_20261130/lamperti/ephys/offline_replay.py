"""Replay frozen Allen scores from the distributed sufficient statistics."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args()
    root=Path(__file__).resolve().parent
    manifest=json.loads((root/'waveform_manifest.json').read_text())
    with gzip.open(root/'sufficient_statistics.json.gz','rt') as f:
        stats={str(k):v for k,v in json.load(f)}
    args.output.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as tmp:
        temp=Path(tmp)
        (temp/'waveform_manifest.json').write_text(json.dumps(manifest))
        for rec in manifest['records']:
            if rec['selected']:
                s=str(rec['specimen'])
                (temp/(s+'.json')).write_text(json.dumps(dict(manifest=rec,data=stats[s])))
        script=root/'force_fit.py'
        subprocess.run([sys.executable,str(script),'--records',str(temp),'--output',str(args.output),
                        '--fit-only'],check=True)
        def digest(path):
            return hashlib.sha256(path.read_bytes()).hexdigest()
        if digest(args.output/'fitted.json')!=digest(root/'fitted.json'):
            print('Training bytes differ on this environment. Continue with the pinned parameters.')
        subprocess.run([sys.executable,str(script),'--records',str(temp),'--output',str(args.output),
                        '--frozen',str(root/'fitted.json')],check=True)


if __name__=='__main__':
    main()
