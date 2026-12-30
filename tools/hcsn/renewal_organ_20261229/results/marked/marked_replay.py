"""Read-only verification of the marked finite jump extension."""
from pathlib import Path
from hashlib import sha256
import subprocess,sys,json
ROOT=Path(__file__).resolve().parent
def main():
    manifest=ROOT/'marked_manifest.json'
    for name,digest in json.loads(manifest.read_bytes()).items():
        if sha256((ROOT/name).read_bytes()).hexdigest()!=digest:raise ValueError(name)
    verified={}
    for name in ['marked_grid','marked_history','marked_test','marked_nonlinear']:
        data=subprocess.check_output([sys.executable,'-I','-B',name+'.py'],cwd=ROOT,timeout=180)
        if data!=(ROOT/(name+'.json')).read_bytes():raise ValueError('mismatch '+name)
        verified[name]=sha256(data).hexdigest()
    return verified
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
