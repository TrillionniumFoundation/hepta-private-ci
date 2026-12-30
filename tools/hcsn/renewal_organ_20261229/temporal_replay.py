"""Compare all three independent executable diagnostics in fresh Python processes."""
from hashlib import sha256
from pathlib import Path
import json,subprocess,sys,tempfile
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import temporal_decode as h


def main():
    receipts={}
    for name in ('temporal_decode','temporal_eval','temporal_counter','temporal_admissible'):
        raw=subprocess.check_output([sys.executable,'-I','-B',name+'.py'],cwd=ROOT,timeout=180)
        obs=json.loads(raw)
        if name=='temporal_decode':
            h.need(obs['decision']==1 and obs['raw']==0,'fast demo')
        else:
            expected=(ROOT/(name+'.json')).read_bytes()
            h.need(obs==json.loads(expected),'inconsistent receipt '+name)
            receipts[name]=sha256(expected).hexdigest()
    with tempfile.TemporaryDirectory(dir=ROOT) as d:
        p=Path(d)/'new_weights.json'
        h.emit(p)
        h.need(p.read_bytes()==(ROOT/'temporal_weights.json').read_bytes(),'direct weights')
    return dict(results=receipts,weights_match=True,service_actions=0,
        script=sha256(Path(__file__).read_bytes()).hexdigest())


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1))
