"""Verify the complete saved archive; optionally stage and run a separate epoch."""
from pathlib import Path,PurePosixPath
import argparse,hashlib,json,os,subprocess,sys,zipfile
ARCHIVE_SHA='04aae6836213f92114f61bf64477b7db0946f6ace892beabf4fe81ce02b5a18c'
PROTOCOL_SHA='1647eb918e4a2c5a7e7943d9b58279226da265f0bc3d183063b1b4b09e46b07e'
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def main():
    p=argparse.ArgumentParser();p.add_argument('archive',type=Path);p.add_argument('--destination',type=Path)
    p.add_argument('--run',action='store_true',help='Start the two-worker formal epoch in the new destination; never reuse old results')
    a=p.parse_args();raw=a.archive.read_bytes();assert hashlib.sha256(raw).hexdigest()==ARCHIVE_SHA
    with zipfile.ZipFile(a.archive) as z:
        names=z.namelist();assert len(names)==len(set(names))==74 and z.testzip() is None
        assert all(not PurePosixPath(n).is_absolute() and '..' not in PurePosixPath(n).parts for n in names)
        manifest=json.loads(z.read('MANIFEST.json'));assert set(names)==set(manifest)|{'MANIFEST.json'}
        for n,expected in manifest.items():assert pin(z.read(n))==expected,n
        proto_raw=z.read('PROTOCOL.json');assert hashlib.sha256(proto_raw).hexdigest()==PROTOCOL_SHA
        proto=json.loads(proto_raw)
        for n,expected in proto['files'].items():assert pin(z.read(n))==expected,n
        if a.destination:
            dest=a.destination.resolve();dest.mkdir(parents=True,exist_ok=False)
            for n in list(proto['files'])+['PROTOCOL.json']:
                target=dest/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(z.read(n))
        elif a.run:p.error('--run requires a new --destination')
    print(json.dumps({'archive_bytes':len(raw),'archive_sha256':ARCHIVE_SHA,'verified_files':len(names),
                      'formal_input_and_source_files':len(proto['files']),'new_scientific_execution':a.run}),flush=True)
    if a.run:
        env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
        subprocess.run([sys.executable,'-B',str(dest/'coordinator.py'),PROTOCOL_SHA],cwd=dest,env=env,check=True,timeout=4200)
if __name__=='__main__':main()
