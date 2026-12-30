"""Recompute all synthetic tables. Requires the published choice-policy dependency directory."""
from pathlib import Path
from hashlib import sha256
import os,sys,subprocess,json

ROOT=Path(__file__).resolve().parent
def main():
    env=os.environ.copy()
    if len(sys.argv)==2:env['AV_PERIOD_DEPS']=str(Path(sys.argv[1]).resolve())
    elif len(sys.argv)>2:raise ValueError('expected [directory containing chooser_gate.py]')
    manifest=ROOT/'paid_manifest.json'
    if manifest.is_file():
        for k,h in json.loads(manifest.read_bytes()).items():
            if sha256((ROOT/k).read_bytes()).hexdigest()!=h:raise ValueError(k)
    hashes={}
    for stem in ['cases','wake_cases','slack_cases','proof','joint','store','score','wake_score','slack_score']:
        base='paid_'+stem
        output=subprocess.check_output([sys.executable,'-I','-B',base+'.py'],
                    cwd=ROOT,env=env,timeout=600)
        if output!=(ROOT/(base+'.json')).read_bytes():raise ValueError('mismatch '+stem)
        hashes[base]=sha256(output).hexdigest()
    return hashes

if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
