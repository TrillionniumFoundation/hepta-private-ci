"""Reconstruct all three stages, verify exact reverse patches and reported test identities."""
from tempfile import TemporaryDirectory
from pathlib import Path
from hashlib import sha256
import json
import re
import modify
import check
import replay
import postrun
import trees
import consumer
import export
import analysis
import review as previous
from modify import HERE,KEYS

def results(stage,script):
    pin=json.loads((HERE/f'{stage}.json').read_bytes())
    receipts=json.loads((HERE/f'{stage}-receipts.json').read_bytes())
    assert receipts['job_sha256']==sha256(script).hexdigest()
    assert not receipts['int02_closed'] and not receipts['actual_service_run']
    expected={'apply','check','tests','suite','regress'}
    missing=set(receipts['not_recorded'])
    seen=set(receipts['tested'])
    assert missing==expected-seen and seen<=expected
    if seen:
        assert seen>={'apply'}
    old=json.loads((HERE.parent/'g/G.json').read_bytes())
    for name,info in receipts['tested'].items():
        assert info['source']==pin['candidate_tree']
        assert info['qualified'] is False
        if name=='apply':
            assert info['previous']==pin['previous_tree']
            assert info['patch']==pin[{'I':'after_h','J':'after_i','K':'after_j'}[stage]]
            assert info['extra']==json.loads((HERE.parent/'h/receipts.json').read_bytes())['apply']['extra']
            continue
        assert info['exit']==0 and not info['errors']
        assert re.fullmatch('[a-f0-9]{64}',info['local_log_sha256'])
        if name in ('suite','regress'):
            cases=pin['test_cases'] if name=='suite' else old['test_cases']
            if stage=='K':
                if name=='suite':
                    cases=json.loads((HERE/'J.json').read_bytes())['test_cases']
                else:cases=sorted(old['test_cases']+pin['test_cases'])
            assert info['actual_exit']==0 and info['exact_match'] is True
            assert info['expected_count']==len(cases)
            assert info['passed']==cases
    print(stage,'recorded',sorted(seen),'not recorded',sorted(missing))

def verify(roots):
    if not __debug__:raise ValueError('assertions required')
    previous.review(roots)
    assert trees.roots()==json.loads((HERE/"trees.json").read_bytes())
    assert analysis.inspect(roots)==json.loads((HERE/'analysis.json').read_bytes())
    results('I',check.build(roots))
    results('J',replay.build(roots))
    results('K',postrun.build(roots))
    with TemporaryDirectory() as tmp:
        directory=Path(tmp)/'public'
        index=Path(tmp)/'changes.json'
        export.export(roots,directory,index)
        assert index.read_bytes()==(HERE/'branch.json').read_bytes()
        export.export(roots,Path(tmp)/'K',Path(tmp)/'K.json','K')
        assert (Path(tmp)/'K.json').read_bytes()==(HERE/'branchK.json').read_bytes()
    sample=(HERE/'consumer.rs').read_bytes()
    local=json.loads((HERE/'consumer.json').read_bytes())
    assert local['job_sha256']==sha256(consumer.build(roots)).hexdigest()
    assert local['source_sha256']==sha256(sample).hexdigest()
    # Restrict the diagnostic struct to categories and booleans.
    public_fields=re.findall(r'^    pub (\w+): (.+),$',sample.decode(),flags=re.M)
    assert len(public_fields)==11
    assert {typ for _,typ in public_fields}=={
        'NativeRunStatus','NativeBoundaryStatus','bool','NativeOwnerAuthority',
        'NativeObserverTerminalityV1','Option<Physical>','CaptureClass','NativeAppendStageV1',
        'Option<NativeAppendDispositionV1>','Option<NewRecord>',
    }
    for token in ('report.run_id','output.output','thread_id','turn_id','principal','reason:', '.send('):
        assert token not in sample.decode()
    for token in ('mpsc::sync_channel(','.try_send(', 'TrySendError::Full(', 'TrySendError::Disconnected('):
        assert sample.decode().count(token)==1
    if local['observed'] is not None:
        item=local['observed']
        assert item['source']==trees.roots()['trees']['K']['rust']
        assert item['consumer_sha256']==local['source_sha256']
        assert item['cargo_exit']==item['rustc_exit']==item['exit']==0
        assert item['metadata'] and not item['service_executed'] and not item['qualified'] and not item['errors']
        assert item['externs']==['codex_hepta_agentd','codex_hepta_infer_core','codex_hepta_infer_worker_host']
    print('External consumer metadata check recorded:',local['observed'] is not None)
    print('Verified sources, projections, branch and recorded receipts only. INT-02 remains open.')

if __name__=='__main__':
    p=modify.roots_parser()
    a=p.parse_args()
    verify({k:getattr(a,k) for k in KEYS})
