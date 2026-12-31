"""Full dense readback of the child; inspect differences against the original task and amended policy."""
from pathlib import Path
import sys,json,tempfile
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from feedback import D,T,h,pack,MODES,learn,decode,score_file
from write import sources
from revise import verify
from read import forward
def run(repo,raw,scores,stage):
    receipt=json.loads((D/'BUILD.json').read_bytes())
    assert h((stage/'edits.json').read_bytes())==receipt['edits']
    versions,_=learn(raw,scores)
    with tempfile.TemporaryDirectory() as td:
        prog,store=sources(repo,Path(td))
        out,r=forward(prog,store,stage/'child',receipt['child'])
    # read.forward by construction compares against the unmodified operation program.
    r['original_policy']=r.pop('live')
    r['original_policy_restored_last']=r.pop('restored_last')
    r['amended']=verify(versions['parent'],score_file(scores),out,versions['two'],
        json.loads((stage/'edits.json').read_bytes())['two'])
    r['compact_gap']=float(np.max(abs(out-score_file(stage/'two.f32'))))
    assert r['compact_gap']<.0001 and r['cut_exact']
    assert r['amended']['changes']==r['original_policy']['role']['bad_events']
    with (stage/'dense.f32').open('xb') as f:f.write(out.tobytes())
    print(json.dumps(r,indent=1,sort_keys=True))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    run(*map(Path,sys.argv[1:]))
