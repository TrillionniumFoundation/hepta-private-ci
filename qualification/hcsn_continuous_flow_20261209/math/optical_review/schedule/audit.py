"""R25 archives, independently recomputed training, and optional provider zip/two JSON inputs."""
import os,sys,zipfile
if __name__=='__main__':os.sched_setaffinity(0,{2})
from train import *
sys.path.insert(0,str(CACHE))
from verify import group
def provider(paths):
    if not paths:return {}
    if len(paths)==1:
        with zipfile.ZipFile(paths[0]) as z:
            pieces=[z.read('schedule_%d.json'%s) for s in GROUPS]
    else:
        assert len(paths)==2
        pieces=[p.read_bytes() for p in paths]
    data={json.loads(b)['shift']:(json.loads(b),sha(b)) for b in pieces}
    assert set(data)==set(GROUPS)
    return data
def main(paths):
    dev=provider(paths)
    result=dict(input_sha=INPUT,loss_tolerance=TOL,groups={})
    for idx,shift in enumerate(GROUPS):
        stats=group(SCHEDULE,shift,idx,dev.get(shift))
        result['groups'][str(shift)]=stats
        print(shift,stats['correct'],stats['costs']['adaptive_if_applied'])
    write(SCHEDULE/'RESULT.json',result,True)
    if dev:assert all(not u['provider']['exceptions'] for u in result['groups'].values())
if __name__=='__main__':main([Path(f) for f in sys.argv[1:]])
