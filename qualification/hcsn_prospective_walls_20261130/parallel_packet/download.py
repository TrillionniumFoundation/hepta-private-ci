"""Fetch and verify the official data used in the six-dataset packet experiments."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
from pathlib import Path
import sys
import urllib.request
import zipfile

BASE = Path(__file__).parent
REV = 'c75117d270197bfe7c228904b678251a6ef4f97b'
RACKET = 'https://www.timeseriesclassification.com/aeon-toolkit/RacketSports.zip'


def git_sha(raw):
    return hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()


def checked_save(path, raw, expected):
    if git_sha(raw)!=expected:
        raise ValueError(f'unexpected content for {path.name}')
    path.write_bytes(raw)


def fetch(url):
    with urllib.request.urlopen(url,timeout=45) as response:
        return response.read()


def download(folder):
    folder.mkdir(exist_ok=True,parents=True)
    manifest=json.loads((BASE.parent/'direct_packet'/'sources.json').read_text())
    pickup='PickupGestureWiimoteZ'
    manifest[pickup]={part:dict(path=f'aeon/datasets/data/{pickup}/{pickup}_{part}.ts',sha=oid) for part,oid in [('TRAIN','5c27e521247bb10dfc47e0bcb6fa4dea8908ac76'),('TEST','68af47f4fffdc32732b3589a1f5cc4410c7c5525')]}
    def one(item):
        name,part,spec=item;target=folder/f'{name}_{part}.ts'
        if target.is_file() and git_sha(target.read_bytes())==spec['sha']:return
        checked_save(target,fetch(f"https://raw.githubusercontent.com/aeon-toolkit/aeon/{REV}/{spec['path']}"),spec['sha'])
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one,[(name,part,spec) for name,parts in manifest.items() for part,spec in parts.items()]))
    hashes={'TRAIN':'7cc42fd83fa8d93edebf5130adeae7de6cbd9570','TEST':'e48fa36aea71cc1ea3164014c2d7b02c56701856'}
    if all((folder/f'RacketSports_{k}.ts').is_file() and git_sha((folder/f'RacketSports_{k}.ts').read_bytes())==v for k,v in hashes.items()):return
    raw=fetch(RACKET)
    if hashlib.sha256(raw).hexdigest()!='230c10f30f6800297313eb9aa77a9c2c8ba0714ce1364d3356cb3c342f69a90a':raise ValueError('RacketSports archive changed')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for part,oid in hashes.items():
            name=f'RacketSports_{part}.ts';checked_save(folder/name,z.read(name),oid)


if __name__=='__main__':download(Path(sys.argv[1]))
