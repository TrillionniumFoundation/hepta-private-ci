"""Package the exact sparsified input symbols; no subject metadata or raw voltages."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np


def add(rows,symbol,key):
    values=np.ascontiguousarray(symbol,dtype=np.int32)
    starts=np.r_[0,np.flatnonzero(np.diff(values))+1]
    rows[key]=np.array([values[starts],np.diff(np.r_[starts,len(values)])],dtype=np.int32)


def read(uea,external,dest):
    rows={}
    files={}
    raw=uea.read_text().split('@data')[-1].strip().splitlines()
    acc=[np.fromstring(line.split(':')[0],sep=',') for line in raw]
    diffs=np.array([np.diff(run) for run in acc])
    mid=float(np.median(diffs))
    two_sd=2*float(diffs.std())
    for j,d in enumerate(diffs):
        add(rows,np.where(d>mid+two_sd,1,np.where(d<mid-two_sd,2,0)),f'uea_{j:03d}')
    files[uea.name]=hashlib.sha256(uea.read_bytes()).hexdigest()
    for path in sorted(external.glob('*.npz')):
        files[path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
        with np.load(path,allow_pickle=False) as data:
            for k in sorted(data.files):
                if k.startswith('n') and k[1:].isdigit():
                    add(rows,np.minimum(data[k],2),f'allen_{path.stem}_{k}')
    assert len(acc)==40 and len(files)==16
    np.savez_compressed(dest/'inputs.npz',**rows)
    (dest/'sources.json').write_text(json.dumps(dict(hashes=files,uea_median=mid,uea_two_sd=two_sd,
        file_sha256=hashlib.sha256((dest/'inputs.npz').read_bytes()).hexdigest()),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('uea',type=Path);p.add_argument('allen_voltage_external',type=Path)
    args=p.parse_args()
    read(args.uea,args.allen_voltage_external,Path(__file__).resolve().parent)
