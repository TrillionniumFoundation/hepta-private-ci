"""Verify the exact upstream native runner if its pinned ELF has been provided.
The source-only pass can run on its own, without loading any shared library.
"""
import os
for name in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[name]='1'
from pathlib import Path
import sys,json
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import phase_packets as c
import phase_data as data
import phase_core as p
from phase_transfer import verify,sha


def audit(native):
    verify()
    weights=json.loads((ROOT/'transfer_weights.json').read_bytes())
    scores=json.loads((ROOT/'transfer_score.json').read_bytes())
    engine=p.Fixed() if native else c.Assembly()
    initial=engine.calls
    results={}
    for group in ('train','update','hold','postal','hold_bilinear','postal_bilinear'):
        v=data.postal() if group.startswith('postal') else data.uci(group.split('_')[0])
        x=data.expand(v,'bilinear' in group)
        if not native:x=x[:1]
        result={}
        for mode,w in [('state',c.W),('no_compensation',c.PLAIN)]:
            z=engine.encode(x,w)
            p.check(np.array_equal(z,c.Integer().encode(x,w)),'lane check')
            packet=c.words(z)
            if native:
                ref=(weights[group+'_packet'] if group in ('train','update') and mode=='state' else
                     None if group in ('train','update') else scores['results'][group]['packets'][mode])
                if ref is not None:p.check(sha(packet)==ref,'stored state packet')
            result[mode]=sha(packet)
        # Check all modes on the first image of each split.
        w=engine.encode(x[:1],c.FW)
        p.check(np.array_equal(w,c.Integer().encode(x[:1],c.FW)),'all modes')
        result.update(top64_first=sha(c.top64(w)),images=len(x))
        results[group]=result
    return dict(backend=engine.h.backend if native else engine.engine.backend,
          digest=p.ELF if native else sha((ROOT/'hia_q38.hepta').read_bytes()),
          calls=engine.calls-initial,active_updates=16*(engine.calls-initial),
          results=results,service_actions=0)


if __name__=='__main__':print(json.dumps(audit('--native' in sys.argv),sort_keys=True,indent=1))
