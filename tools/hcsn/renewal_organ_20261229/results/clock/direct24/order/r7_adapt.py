"""Research-time synthesis and exact acceptance. All operation is in a disposable local DB."""
from pathlib import Path
import sys,json,tempfile
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r7_core as c
import r7_journal as db
import r7_propose as p
from r7_core import need,sha
def on_request(case,q,accepted,ppm,slack):
    need(type(ppm)is int and 1<=ppm<=100 and type(slack)is int and slack in (0,20),'profile')
    head=db.view(q)
    W=head[4]
    before=min(x['ordinary'][0]for x in c.summarize(case.X,W))
    if before>=ppm:return dict(status='kept',ppm=ppm,slack=slack)
    record=p.propose(case,W,ppm,slack)
    if record['status']!='candidate':
        need(head==db.view(q),'state changed during rejection')
        return record
    z=record['check']
    V=c.apply(W,z['flips'])
    need(z==case.validate(W,V,ppm,slack),'independent integer gate')
    rule=db.Policy(accepted+[record])
    token=rule.commit(q,head[:4],'write',ppm,z['flips'])
    need(token[:4]==db.view(q)[:4] and token[3]==sha(V),'commit identity')
    accepted.append(record)
    return record
def run():
    case=c.Case()
    with tempfile.TemporaryDirectory(prefix='r7_adapt_') as d:
        q=db.connect(Path(d)/'own.db')
        db.create(q)
        admitted=[];out=[]
        # Disturbance contracts, not empirical estimates of an environment.
        for ppm,slack in ((25,0),(25,20),(60,0),(60,20),(80,20),(100,20)):
            t=on_request(case,q,admitted,ppm,slack)
            print(ppm,slack,t['status'],db.view(q)[0],file=sys.stderr,flush=True)
            if t['status']!='kept':out.append(t)
        final,stack=db.check(q)
        need(final[0]==len(stack)==len(admitted),'journal consistency')
        q.close()
    return out
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=1))
