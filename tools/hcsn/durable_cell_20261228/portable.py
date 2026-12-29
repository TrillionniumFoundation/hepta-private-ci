"""Archive the restart run without repeatedly storing already seen prefixes."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from io import BytesIO
import shutil
import numpy as np

from .store import check
from ..online_cell_20261228.replay import SIZES


def reconstruct(folder,meta,target=None):
    prior = None
    total = 0
    for i,entry in enumerate(meta['timeline']):
        name = f'version-{i:03d}.npz'
        with np.load(folder/name,allow_pickle=False) as z:
            version = {k:z[k] for k in z.files}
        segment = version['history']
        if prior is not None:
            version['history'] = np.concatenate([prior,segment],axis=1)
        prior = version['history']
        check(prior.shape[1]==entry['until'],'wrong prefix length')
        data = BytesIO()
        np.savez(data,**version)
        raw = data.getvalue()
        check(sha256(raw).hexdigest()==entry['version'],'changed representation')
        total += len(raw)
        if target:
            (target/name).write_bytes(raw)
        if 'use' in entry:
            name = f'use-{i:03d}.npz'
            raw = (folder/name).read_bytes()
            check(sha256(raw).hexdigest()==entry['use'],'changed use receipt')
            total += len(raw)
            if target:
                (target/name).write_bytes(raw)
    return total


def transform(src,dst,mode):
    meta = json.loads((src/'run.json').read_bytes())
    if mode=='verify':
        return reconstruct(src,meta)
    dst.mkdir(exist_ok=False,parents=True)
    for name in ('run.json','driver.jsonl'):
        shutil.copyfile(src/name,dst/name)
    if mode=='unpack':
        return reconstruct(src,meta,dst)
    start = 0
    for i,event in enumerate(meta['timeline']):
        name = f'version-{i:03d}.npz'
        raw = (src/name).read_bytes()
        check(sha256(raw).hexdigest()==event['version'],'changed source')
        with np.load(BytesIO(raw),allow_pickle=False) as z:
            a = {k:z[k] for k in z.files}
        a['history'] = a['history'][:,start:]
        start = event['until']
        np.savez_compressed(dst/name,**a)
        if 'use' in event:
            use = f'use-{i:03d}.npz'
            shutil.copyfile(src/use,dst/use)
    return reconstruct(dst,meta)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mode',choices=('pack','unpack','verify'))
    p.add_argument('src',type=Path)
    p.add_argument('dst',type=Path)
    p.add_argument('sizes',choices=SIZES,nargs='+')
    a = p.parse_args()
    for s in a.sizes:
        print(s,transform(a.src/s,a.dst/s,a.mode),flush=True)
