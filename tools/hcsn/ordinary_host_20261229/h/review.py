"""Run all H evidence checks with pinned sources only. No builds, sockets or live requests."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import argparse
import json
import branch
import current
import interfaces
import observer
import verify_h
import port

HERE=Path(__file__).resolve().parent

def review(roots):
    if not __debug__:raise ValueError('assertions required')
    verify_h.verify(roots)
    assert interfaces.review(roots)==(HERE/'interfaces.json').read_text()
    assert observer.review(roots)==json.loads((HERE/'observer.json').read_bytes())
    with TemporaryDirectory() as t:
        out=Path(t)/'branch'
        metadata=Path(t)/'index.json'
        branch.export(roots,out,metadata)
        assert metadata.read_bytes()==(HERE/'branch.json').read_bytes()
    live=json.loads((HERE/'current.json').read_bytes())
    previous=json.loads((HERE.parent/'g/G.json').read_bytes())
    record=json.loads((HERE/'receipts.json').read_bytes())
    assert not record['actual_service_run'] and not record['int02_closed']
    assert record['apply']['previous']==previous['candidate_tree']
    assert record['apply']['patch']==sha256(current.delta(roots,'g')).hexdigest()
    for k in ('apply','check','tests','suite'):
        assert record[k]['source']==live['with_h']
        assert record[k]['qualified'] is False
        if k!='apply':assert record[k]['exit']==0 and record[k]['errors']==[]
    assert record['suite']['actual_exit']==0 and record['suite']['exact_match']
    assert record['suite']['passed']==previous['test_cases']
    print('H receipt and source verification OK, 20 recorded package cases, no service execution')
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for k in [*port.REVISIONS,'latest','current']:parser.add_argument(k,type=Path)
    a=parser.parse_args()
    review({k:getattr(a,k) for k in [*port.REVISIONS,'latest','current']})
