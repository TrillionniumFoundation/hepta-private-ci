"""Assemble the private two-repository inference subset in a new directory, offline."""
from hashlib import sha256
from pathlib import Path
import sys,json

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
LOCK='27a88358e54e70808448f9f941ded2b4c1e2a094d2520158821129015af8113b'
VM='36bd0fbede185258591a3f4e38038729dd88c084b7f0074f9b0cdfcba8a7ba48'

def need(test):
    if not test:
        raise ValueError("source mismatch or unsafe path")

def stage(host,output,inference=False):
    host=Path(host).resolve(strict=True)
    output=Path(output).absolute()
    need(host.is_dir() and not output.is_symlink() and not output.exists())
    inventory=(HERE/'star_stage_files.tsv').read_bytes()
    need(sha256(inventory).hexdigest()==LOCK)
    vm=(HERE/'hia-vm-sources.sha256').read_bytes()
    need(sha256(vm).hexdigest()==VM)
    records={}
    external={}
    for line in inventory.decode().splitlines():
        digest,rel=line.split('\t')
        path=Path(rel)
        need(not path.is_absolute() and '..' not in path.parts and str(path)==rel and rel not in records)
        remote=rel.startswith('hepta/')
        root=host if remote else ROOT
        src=root/path
        need(src.resolve(strict=True)==src and src.is_file())
        content=src.read_bytes()
        need(sha256(content).hexdigest()==digest)
        if remote:
            external[rel]=digest
        records[rel]=content
    need(len(records)==91 and len(external)==26 and
         external=={l.split('  ')[1]:l.split('  ')[0] for l in vm.decode().splitlines()})
    records['hia-vm-sources.sha256']=vm
    if inference:
        prefix='tools/hcsn/grounded_stem_20261230/'
        for file in ['star_load_check.py','star_bank.json','star_vectors.json']:
            del records[prefix+file]
        def keep(file,trim):
            item=prefix+file
            records[item]=(json.dumps(trim(json.loads(records[item])),sort_keys=True,separators=(',',':'))+'\n').encode()
        keep('star_isolated.json',lambda d:{'manifest':{k:d['manifest'][k] for k in ('pin','rows','scale')}})
        keep('meta_physical.json',lambda d:{'act':d['act']})
    output.mkdir(mode=0o700,exist_ok=False)
    for name,raw in records.items():
        f=output/name
        f.parent.mkdir(mode=0o700,exist_ok=True,parents=True)
        with f.open('xb') as dst:
            dst.write(raw)
        need(f.read_bytes()==raw)
    return dict(files=len(records),vm=len(external),sha256=LOCK,bytes=sum(map(len,records.values())))

if __name__=='__main__':
    need(len(sys.argv)==3 or len(sys.argv)==4 and sys.argv[3]=='--serve')
    print(json.dumps(stage(*sys.argv[1:3],inference=len(sys.argv)==4),sort_keys=True))
