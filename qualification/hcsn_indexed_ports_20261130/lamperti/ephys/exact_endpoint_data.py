"""Recover exact paired observed voltage margins on the previously sealed second donor panel."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import urllib.request
import h5py
import numpy as np
from force_acquire import bin_scan,pipeline_version


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--manifest',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    ap.add_argument('--role',help='optional frozen selection role such as train')
    args=ap.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    data=json.loads(args.manifest.read_text())
    def obtain(d):
        donor=d['donor']
        output=args.output/(str(donor)+'.npz')
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/'record.nwb'
            for trial in range(3):
                try:
                    with urllib.request.urlopen(d['url'],timeout=90) as stream,p.open('wb') as dest:
                        while chunk:=stream.read(1<<20):dest.write(chunk)
                    with p.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==d['sha256']
                    break
                except (OSError,AssertionError):
                    if trial==2:raise
            with h5py.File(p) as h:
                ver=pipeline_version(h)
                rows={k:[] for k in (1,2,5)}
                for sw in d['sweeps']:
                    name='Sweep_'+str(sw['sweep'])
                    v,meta=bin_scan(h,(name,sw['sweep'],sw['nominal_pA']),ver,continuous=True)
                    assert meta==sw
                    for k in rows:rows[k].append(v[k])
        raw={str(k):np.concatenate(ch) for k,ch in rows.items()}
        assert all(len(v)==d['rows_by_lag'][k] for k,v in raw.items())
        np.savez_compressed(output,**raw)
        return dict(donor=donor,specimen=d['specimen'],nwb_sha256=d['sha256'],
                    raw_endpoints_sha256={k:hashlib.sha256(a.astype('<f8').tobytes()).hexdigest() for k,a in raw.items()},
                    counts={k:len(a) for k,a in raw.items()})
    with ThreadPoolExecutor(3) as ex:
        rec=list(ex.map(obtain,[d for d in data['records'] if d['selected'] and
                                (args.role is None or d['role']==args.role)]))
    (args.output/'endpoint_receipt.json').write_text(json.dumps(rec,separators=(',',':'))+'\n')
    print(len(rec),sum(sum(d['counts'].values()) for d in rec),flush=True)


if __name__=='__main__':
    main()
