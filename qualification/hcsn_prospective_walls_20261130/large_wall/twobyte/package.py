"""Retain nine exact FP32 serialized state dictionaries and sufficient statistics for replay."""
from pathlib import Path
import gzip
import hashlib
import json
from zipfile import ZipFile, ZIP_STORED
ROOT=Path(__file__).resolve().parent


def main():
    seal=json.loads((ROOT/'training-seal.json').read_text())['selections']
    with ZipFile(ROOT/'weights-and-counts.zip','w',compression=ZIP_STORED) as z:
        for n,row in seal.items():
            loose=ROOT/'working'/n
            for arm in ('full','off','ordinary'):
                path=loose/f'{arm}.pt.gz';raw=path.read_bytes()
                assert hashlib.sha256(raw).hexdigest()==row['compressed'][arm]['sha']
                assert hashlib.sha256(gzip.decompress(raw)).hexdigest()==row['models'][arm]['sha256']
                z.write(path,n+'/'+path.name)
            for name,id_ in [('stats.npz','statistics_sha256'),('selected-ref.npz','sparse_ref_sha256')]:
                p=loose/name;assert hashlib.sha256(p.read_bytes()).hexdigest()==row[id_]
                z.write(p,n+'/'+name)
            z.write(loose/'seal.json',n+'/seal.json')
    print((ROOT/'weights-and-counts.zip').stat().st_size,hashlib.sha256((ROOT/'weights-and-counts.zip').read_bytes()).hexdigest())
if __name__=='__main__':main()
