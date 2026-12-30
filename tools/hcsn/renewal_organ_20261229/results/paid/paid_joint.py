"""Two different tasks, a shared nominal allowance and no shared private data."""
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from paid_gate import g,need,Ledger,Paid
from paid_score import observe


def trial(ledger,domain,parent,child,unit,rule='hard'):
    engine=g.h.CarryAssembly()
    ctl=Paid(domain,parent,rule,engine=engine)
    ctl.ledger=ledger
    posted=tuple((c,c,c,c) for c in unit)
    before=ledger.lower
    arm=ctl.begin(posted,50000)
    while (q:=ctl.next_query()) is not None:
        ctl.observe(observe(domain,child,q,False),unit[arm],unit[arm])
    z=ctl.finish()
    need(ctl.parent==child and ledger.available>=0,'certified active')
    return dict(domain=domain,arm=arm,queries=z['queries'],bill=z['fee']+z['time'],
            extra=z['extra'],floor_before=before,floor_after=ledger.lower,
            blocked=z['risk_skip'],hia=engine.calls)


def paired(second):
    pool=Ledger(64)
    identity=tuple(range(7))
    jobs=[('level',0,127,(50,1000)),('icons',identity,second,(100,170))]
    shared=[trial(pool,*task) for task in jobs]
    own=trial(Ledger(64),*jobs[1])
    # The scheduled trials above have ended. The comparator does not feed either one.
    incumbent=[trial(Ledger(64),*task,rule='prior') for task in jobs]
    need(shared[1]['arm']==0 and own['arm']==1 and own['blocked']==1,'credit')
    lower=actual=0
    for row,base in zip(shared,incumbent):
        actual+=base['bill']-row['bill']
        lower=row['floor_after']
        need(actual>=lower>=-64,'joint exposure')
    return dict(shared=shared,standalone_second=own,incumbent=incumbent,
        second_gain=incumbent[1]['bill']-shared[1]['bill'],combined_gain=actual,
        guaranteed_floor=lower,initial_allowance=64)


if __name__=='__main__':print(json.dumps(dict(
      favorable=paired(tuple(reversed(range(7)))),hostile=paired(tuple(range(7)))),
      indent=1,sort_keys=True))
