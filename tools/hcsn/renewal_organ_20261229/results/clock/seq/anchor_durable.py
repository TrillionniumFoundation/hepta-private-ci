"""Local synthetic SQLite replay, stale writers, lost ACK and duplicate reservation."""
from pathlib import Path
import sys,json,tempfile,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from anchor_journal import Journal
from seq_e import Hia
from seq_anchor import MIX

def check(x):
    if not x:raise ArithmeticError('durable check failed')

def refused(call):
    try:call()
    except ValueError:return True
    return False

def run(deps,out):
    h=Hia(deps)
    with tempfile.TemporaryDirectory(dir=out,prefix='sandbox_')as d:
        path=Path(d)/'private.sqlite'
        def opened(study='fixed-synthetic',mode='edge'):
            return Journal(path,['p','a','s'],[1],study,h,mode)
        a=opened()
        b=opened()
        a.append('open','c1')
        check(refused(lambda:b.append('open','parallel')))
        a.append('reserve',0,MIX)
        a.close()
        a=opened()
        check(a.book.pending==(0,MIX))
        a.append('observe',0,0,1,1,1,3)
        a.close()
        a=opened()
        check(refused(lambda:a.append('observe',0,0,1,1,1,3)))
        a=opened()
        a.append('decline')
        a.append('open','c2')
        check(a.book.j==2 and refused(lambda:a.append('reserve',0,MIX)))
        check(refused(lambda:opened('different')))
        a=opened()
        for i in range(1,1025):
            a.append('reserve',i,a.book.gate.recommend())
            if a.append('observe',i,0,1,1,1,3):break
        target=a.book.gate.report()
        check(target['passed'])
        seq=a.n
        a.close()
        a=opened(mode='full')
        got=a.book.gate.report()
        check(a.n==seq and a.book.versions==['c2','a','s']and not a.book.live)
        check(all(got[k]==v for k,v in target.items()if k not in ('vm_updates','alarm_vm','mode')))
        a.close()
        summary=dict(events=seq,attempt=2,parent_changed=True,stale_refused=True,
                     open_resumed=True,reused_unit_refused=True,lost_ack_duplicate_refused=True,
                     altered_genesis_refused=True,full_replay=got)
    raw=(json.dumps(summary,indent=2,sort_keys=True)+'\n').encode()
    (Path(out)/'journal_report.json').write_bytes(raw)
    print(len(raw),hashlib.sha256(raw).hexdigest(),summary)

if __name__=='__main__':
    run(sys.argv[1],sys.argv[2])
