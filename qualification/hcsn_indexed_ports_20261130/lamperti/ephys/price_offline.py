"""Rebuild the complete-contract fit and second-panel scores offline from sufficient statistics."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def unpack(root,target,prefix):
    manifest_name='price_waveform_manifest.json' if prefix else 'waveform_manifest.json'
    stats_name='price_statistics.json.gz' if prefix else 'sufficient_statistics.json.gz'
    manifest=json.loads((root/manifest_name).read_text())
    with gzip.open(root/stats_name,'rt') as r:stats=dict(json.load(r))
    target.mkdir()
    (target/'waveform_manifest.json').write_text(json.dumps(manifest))
    for row in manifest['records']:
        if row['selected']:
            specimen=row['specimen']
            (target/(str(specimen)+'.json')).write_text(json.dumps(dict(manifest=row,data=stats[specimen])))


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--pricing',type=Path,required=True)
    ap.add_argument('--pde-component',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args()
    root=Path(__file__).resolve().parent
    args.output.mkdir(parents=True,exist_ok=True)
    shared=[sys.executable,str(root/'full_price_force.py'),'--pricing',str(args.pricing),
            '--pde-component',str(args.pde_component),'--old-fits',str(root/'fitted.json')]
    with TemporaryDirectory() as temp:
        p=Path(temp)
        unpack(root,p/'first',False)
        unpack(root,p/'second',True)
        subprocess.run(shared+['--records',str(p/'first'),'--output',str(args.output/'price_fitted.json')],check=True)
        subprocess.run(shared+['--records',str(p/'second'),'--frozen',str(root/'price_fitted.json'),
                               '--output',str(args.output/'price_scores.json')],check=True)
    for name in ['price_fitted.json','price_scores.json']:
        new=hashlib.sha256((args.output/name).read_bytes()).hexdigest()
        old=hashlib.sha256((root/name).read_bytes()).hexdigest()
        print(name,new,'matches archived bytes',new==old)


if __name__=='__main__':main()
