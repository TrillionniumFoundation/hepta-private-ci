"""Reconstruct the two independent, precommitted temporal proposals using real HIA kernels."""
from pathlib import Path
from fractions import Fraction
import json
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
from anchors import E, PROGRAM, POLICY, check, setup, digest, frozen, reject, proposal as approve
W,OUT = setup()
sys.path.insert(0,str(E/'joint_clock_bridge'))
import numpy as np
from bridge import Kernel, Owner, Engine, Page
from evaluate import train, durations


def run():
    parent = np.fromfile(W/'binding/events.u8','u1')
    check(digest(parent)==PROGRAM['parent'],'old payload')
    seed = (W/'expiry/robust0.u8').read_bytes()
    resident = (W/'expiry/robust8.u8').read_bytes()
    truth = np.random.default_rng(103183).permutation(np.tile(np.arange(16),2)).tolist()
    previous = json.loads((E/'joint_clock_bridge/RESULTS.json').read_bytes())
    result = {}
    with tempfile.TemporaryDirectory(dir=OUT) as td:
        kernel = Kernel(W/'deps',Path(td))
        engine = Engine(kernel.events,parent)
        engine.run([(0,0,2,0),(0,0,3,0),(0,0,0,4)])
        check(kernel.identity['core']==previous['migration']['core'],'bridge')
        result['cores'] = [k.identity['core'] for k in (kernel.policy,kernel.events,kernel)]
        for mode in ('resident','learned','two_faults'):
            if mode=='resident':
                page = Page(kernel.policy,resident,13,POLICY[mode])
                detail = {}
            else:
                arm = 'one' if mode=='learned' else 'two'
                with Owner(Path(td)/(mode+'.db'),kernel.policy,seed=seed) as owner:
                    record = train(owner,truth,arm)
                    page = owner.snapshot()
                    check(all(v==previous['feedback'][arm][k] for k,v in record.items()),'feedback journal')
                detail = dict(responses=record['queries'],flipped=record['errors'])
            proposal,body = kernel.bridge(page,engine,Fraction(1))
            check(body==engine.state[40:],'unexpected state mutation')
            row = dict(**detail,digest=digest(proposal),policy=page.digest,epoch=page.epoch)
            check(durations(proposal)==[page.state(c)[1]%16 for c in range(32)],'HIA readout')
            if mode=='two_faults':
                check(digest(proposal)==previous['feedback']['two']['image'],'wrong negative control')
                check(page.digest not in POLICY.values() and digest(proposal) not in PROGRAM.values(),
                      'unauthorized double-fault proposal')
                row['wrong_limits'] = sum(a!=b for a,b in zip(truth,durations(proposal),strict=True))
                for candidate in POLICY:
                    reject(approve,candidate,proposal,page.raw)
                row['published'] = False
                row['rejected_for_both_releases'] = True
            else:
                approve(mode,proposal,page.raw)
                frozen(OUT/(mode+'.proposal'),proposal)
                frozen(OUT/(mode+'.policy'),page.raw)
            result[mode] = row
    return result


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=1))
