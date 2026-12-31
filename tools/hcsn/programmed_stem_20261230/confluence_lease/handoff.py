"""In-memory lease transitions for synthetic numerical outcomes only."""
from pathlib import Path
import argparse
import json
import sys
import tempfile
import numpy as np
from review import HERE, admitted, caught


def transitions(native,exact):
    from tools.hcsn.leased_stem_20261230.task import (authored_seed,candidate_from_knowledge,
                                                      candidate_with_exact_memory,panel,evaluate)
    from tools.hcsn.leased_stem_20261230.owner import Owner
    before=native.calls
    parent=authored_seed('hia-f64')
    tuned=candidate_from_knowledge(parent)
    assert candidate_with_exact_memory(tuned).identity==exact.identity
    assert parent.core_id==tuned.core_id!=exact.core_id
    assert len({parent.identity,tuned.identity,exact.identity})==3
    assert not exact.readout[20:24,:-3].any()
    summary=[]
    def judge(cases):
        def run(old,new):
            report, gate=evaluate(old,new,cases,native=native)
            summary.append(report)
            return gate
        return run
    host=Owner(':memory:',native=native)
    host.register('local','numerical-outcome',parent)
    host.begin('local','first')
    seq=np.zeros((5,32))
    seq[0,0]=-1
    seq[2,0]=1
    for i in range(2):
        host.step('first',i,seq[i])
    # Reuse the two original migration panels for functionality checks only.
    a=host.adopt('local',tuned,0,judge(panel(728100,12,[4,16])))
    host.continue_with_active('first','second')
    assert host.snapshot('second')[0]['model']==tuned.identity
    host.divide('first','copy','branch','same-role')
    assert host.snapshot('branch')[0]['model']==parent.identity
    for i in range(2,5):
        host.step('second',i,seq[i])
    b=host.adopt('local',exact,a,judge(panel(912820,12,[32,64])))
    rejected=caught(host.continue_with_active,'second','incompatible')
    assert host.snapshot('second')[1].cursor==5
    replay=host.replay_with_active('second','exact')
    _,state=host.snapshot('exact')
    assert replay['replayed_events']==5 and state.receipt==1 and state.receipt_cursor==2
    assert host.snapshot('branch')[1].cursor==2
    expected=None
    for x in seq:
        _,expected,_=exact.step(x,expected,native=native)
    for key in ('boundary','ready','memory'):
        assert np.array_equal(getattr(state,key),getattr(expected,key))
    rejected+=caught(host.rollback,'local',a,parent.identity)
    c=host.rollback('local',b,parent.identity)
    assert host.begin('local','new')['model']==parent.identity
    result=host.step('exact',5,np.zeros(32))
    assert result['model']==exact.identity and result['epoch']==b
    host.revoke(exact.identity)
    rejected+=caught(host.step,'exact',6,np.zeros(32))
    assert host.step('new',0,np.zeros(32))['model']==parent.identity
    host.close()
    return dict(epochs=[a,b,c],sameCoreReadoutEdit=True,changedCoreRequiredReplay=True,
                panels=summary,recomputed=replay['replayed_events'],receipt=state.receipt,
                receiptCursor=state.receipt_cursor,branchCursor=2,
                oldLeaseSurvivedRollback=True,rejected=rejected,calls=native.calls-before,
                external_actions=0)


def main():
    if not __debug__:
        raise RuntimeError('assertions required')
    p=argparse.ArgumentParser()
    p.add_argument('source',type=Path)
    p.add_argument('compiler',type=Path)
    args=p.parse_args()
    folder=admitted(args.source)
    sys.path.insert(0,str(args.source.resolve()))
    from tools.hcsn.leased_stem_20261230 import hia_kernel as h
    from tools.hcsn.leased_stem_20261230.model import Stem
    exact=Stem.loads((folder/'hepta_hcsn_leased_stem_v1.npz').read_bytes())
    ref=json.loads((folder/'HIA_KERNEL_QUALIFICATION.json').read_bytes())['build']
    with tempfile.TemporaryDirectory() as tmp:
        build=h.compile_kernel(args.compiler,tmp)
        assert build['source_sha256']==ref['source_sha256']
        assert build['build']['artifact_sha256']==ref['build']['artifact_sha256']
        native=h.NativeAffineStep(tmp)
        print(json.dumps(transitions(native,exact),sort_keys=True,indent=2))


if __name__=='__main__':
    main()
