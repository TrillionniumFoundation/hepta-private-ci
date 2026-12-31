"""Isolate panel execution to allow independent no-cache readout verification."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import lease_panel as ctrl

def run(i,*paths):
    ctrl.PINS=[ctrl.PINS[int(i)]]
    z=ctrl.execute(*paths,cached=False)
    assert not z['prefixes_shared_across_panels']
    for k in ('row','column'):
        q=z[k]
        assert q['entries']==0 and q['transitions']==q['physically_evaluated']==q['writes']+q['fresh']
    assert z['native']==752*(z['row']['transitions']+z['column']['transitions'])
    return z
if __name__=='__main__':print(ctrl.json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=1))
