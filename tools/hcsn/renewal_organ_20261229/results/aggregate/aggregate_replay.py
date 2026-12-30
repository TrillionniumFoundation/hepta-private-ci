"""Offline aggregate evidence and optional source re-extraction."""
from pathlib import Path
from hashlib import sha256
import subprocess,sys,json
ROOT=Path(__file__).resolve().parent
def main():
    manifest=ROOT/'aggregate_manifest.json'
    for name,digest in json.loads(manifest.read_bytes()).items():
        if sha256((ROOT/name).read_bytes()).hexdigest()!=digest:raise ValueError(name)
    verified={}
    if len(sys.argv)>2:raise ValueError('expected optional path to results')
    jobs=[]
    if len(sys.argv)==2:jobs.append(('extract','input',[str(Path(sys.argv[1]).resolve())]))
    for job in ('core','classes','groups','plan','apply'):jobs.append((job,job,[]))
    for source,dest,args in jobs:
        data=subprocess.check_output([sys.executable,'-I','-B','aggregate_'+source+'.py',*args],cwd=ROOT,timeout=180)
        if data!=(ROOT/('aggregate_'+dest+'.json')).read_bytes():raise ValueError('mismatch '+dest)
        verified[dest]=sha256(data).hexdigest()
    return verified
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
