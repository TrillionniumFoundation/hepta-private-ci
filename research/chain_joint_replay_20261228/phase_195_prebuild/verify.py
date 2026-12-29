"""Verify the local source scope and two pre-build observations without contacting a worker."""
import ast
import base64
import hashlib
import json
import lzma
from pathlib import Path
import runpy
import tomllib

D=Path(__file__).resolve().parent
H=runpy.run_path(str(D/'tree.py'))
need=H['need']


def sha(b):
    return hashlib.sha256(b).hexdigest()


def receipt(name,job,tag):
    data=json.loads((D/name).read_bytes())
    need(data['state']=='succeeded' and data['exit']==0 and data['host']=='ai395' and data['tag']==tag,'receipt')
    need(data['job_id']==(D/job).read_text().strip(),'job id')
    return json.loads(data['output'])


def verify():
    scope=json.loads(lzma.decompress(base64.b64decode((D/'scope.xz64').read_bytes().strip(),validate=True)))
    index=scope['index']
    need(H['tree'](index)=='1ce7a71f52cb8c0de194a5fa8e92a5875d2df254','181 tree')
    lock=scope['cargo_lock'].encode()
    need(sha(lock)=='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e','Cargo.lock')
    need(index['trillionnium/Cargo.lock']==['100644',H['oid']('blob',lock),1],'Git binding')
    packages=tomllib.loads(lock.decode())['package']
    need(len(packages)==188,'package count')
    want={sha((p['name']+'-'+p['version']+'.crate').encode()):p['checksum']for p in packages if 'checksum'in p}
    [query]=[ast.literal_eval(n.value) for n in ast.parse((D/'packages.py').read_text()).body if isinstance(n,ast.Assign)
             and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='metadata']
    need(len(want)==162 and query==want,'package fingerprints')
    a=receipt('receipt.json','job.txt','s191ascope')
    b=receipt('packages.json','packages.job','s191alock')
    need(a['project']==dict(crate_dirs=0,git_dirs=0,pruned_beyond_depth=0,searched=3,trees=[]),'original project scope')
    need(a['storage']=='ext4 259:2' and a['cargo_homes']['user']['cache_count']==1841,'user cache')
    need(b['exact_project_names_checked']==18 and b['exact_project_candidates']==[],'explicit project names')
    need([['cargo','1.95.0'],['rustc','1.95.0']] in b['toolsets'],'toolchain')
    [row]=b['registries']
    need(row==dict(absent=[],expected=162,index_metadata_missing=[],mismatch=[],source_missing=[]),'worker package receipt')
    return len(want),len(packages)-len(want)


if __name__=='__main__':
    n,m=verify()
    print('PASS public package checks',n,'workspace packages',m,'no existing checkout in surveyed paths before fresh checkout')
