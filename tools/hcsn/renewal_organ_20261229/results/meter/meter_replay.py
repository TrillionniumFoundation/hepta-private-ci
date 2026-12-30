"""Offline deterministic evidence replay. To renew measurements, use the two separate acquisition commands."""
from pathlib import Path
from hashlib import sha256
import json,subprocess,sys,os
ROOT=Path(__file__).resolve().parent
def replay():
    env=os.environ.copy()
    if len(sys.argv)==2:env['AV_PERIOD_DEPS']=str(Path(sys.argv[1]).resolve())
    if len(sys.argv)>2:raise ValueError('expected path to chooser directory')
    report={}
    if (ROOT/'meter_manifest.json').is_file():
        for p,digest in json.loads((ROOT/'meter_manifest.json').read_bytes()).items():
            if sha256((ROOT/p).read_bytes()).hexdigest()!=digest:raise ValueError(p)
    for tag in ('env','ranges','score','review','margin','shift','recheck'):
        name='meter_'+tag
        v=subprocess.check_output([sys.executable,'-I','-B',name+'.py'],env=env,cwd=ROOT,timeout=300)
        if v!=(ROOT/(name+'.json')).read_bytes():raise ValueError(name)
        report[name]=sha256(v).hexdigest()
    return report
if __name__=='__main__':print(json.dumps(replay(),sort_keys=True,indent=1))
