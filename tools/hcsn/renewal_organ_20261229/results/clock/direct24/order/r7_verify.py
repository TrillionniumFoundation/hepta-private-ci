"""Exact cold reconstruction and parent-checked, single-load execution profiles."""
from pathlib import Path
import sys,json,tempfile
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r7_core as c
from r7_core import sha,need
import r7_journal as log
import r7_fault as fault
LOCK='c5c4074ba595986d74fab44a18fb952527e90da24aaf636133cd83f9d2f7d68e'
PLAN=((25,0),(25,20),(60,0),(80,20),(100,20))
def source():
    raw=(HERE/'r7_pick.json').read_bytes()
    need(sha(raw)==LOCK,'parameter patch')
    return json.loads(raw)
def verify(case):
    W=c.initial()
    pins=json.loads((HERE/'r6_delta.json').read_bytes())
    need((pins['old']['core_id'],pins['new']['core_id'])==(c.REFERENCE,c.CORE),'dynamics')
    ok=[];report=[];fields=[]
    for (ppm,slack),record in zip(PLAN,source(),strict=True):
        need((record['ppm'],record['slack'])==(ppm,slack),'schedule')
        start=min(z['ordinary'][0]for z in c.summarize(case.X,W))
        need(start<ppm,'unnecessary update')
        M,b=case.constraint(W,ppm,slack)
        dual=c.dual(M,b,record['dual']['multipliers'])
        need(dual==record['dual'],'exact support')
        if dual['infeasible']:
            need(record['status']=='separated','wrong rejection')
            report.append(dict(ppm=ppm,slack=slack,status='rejected',field=sha(W),prior_radius=start))
            continue
        need(record['status']=='candidate','missing candidate')
        check=record['check']
        V=c.apply(W,check['flips'])
        fresh=case.validate(W,V,ppm,slack,(M,b))
        need(check==fresh and dual['lower_bound']<=len(check['flips']),'recheck')
        need(c.apply(V,check['flips'])==W,'reversible delta')
        report.append(dict(status='accepted',ppm=ppm,slack=slack,prior_radius=start,
              radius=min(z['ordinary'][0]for z in check['original']),field=sha(V),
              lower=dual['lower_bound'],upper=len(check['flips']),cumulative=len(c.edits(c.initial(),V)),
              previous=check['previous'],vs_first=case.previous(c.initial(),V)))
        ok.append(record);W=V;fields.append(W)
    return ok,report,fields
class Controller:
    def __init__(self,case):
        self.rows,self.receipts,_=verify(case)
        self.log=log.Policy(self.rows)
        self.audit={u['field']:u['radius'] for u in self.receipts if u['status']=='accepted'}
        self.audit[c.ROOT]=self.receipts[0]['prior_radius']
    def handle(self,q,token,ppm,slack):
        need(type(ppm)is int and 0<ppm<=100000 and type(slack)is int and slack in(0,20),'request')
        active=log.view(q)
        need(active[:4]==token and active[3]in self.audit,'token')
        if self.audit[active[3]]>=ppm:return 'kept'
        for row in self.rows:
            if (row['ppm'],row['slack'],row['check']['before'])==(ppm,slack,token[3]):
                self.log.commit(q,token,'write',ppm,row['check']['flips'])
                return 'updated'
        return 'refused'
def trial():
    controller=Controller(c.Case())
    with tempfile.TemporaryDirectory(prefix='trigger_') as d:
        db=log.connect(Path(d)/'test.db')
        log.create(db)
        stream=[]
        for ppm,slack in [(10,0),(25,0),(25,20),(25,20),(60,0),(80,0),(80,20),(100,20)]:
            before=log.view(db)[:4]
            outcome=controller.handle(db,before,ppm,slack)
            after=log.check(db)[0][:4]
            if outcome!='updated':need(before==after,'uncommitted changes')
            stream.append((ppm,slack,outcome,after[0]))
        need([s[2]for s in stream]==['kept','refused','updated','kept','updated','refused','updated','refused'],'dispatch')
        for _ in range(3):fault.write(controller.log,db,'undo')
        restored,stack=log.check(db)
        need(not stack and restored[4]==c.initial()and restored[0]==6,'full rollback')
        db.close()
    tests=fault.test(controller.log)
    return dict(reconstructed=controller.receipts,dispatch=stream,rollback=restored[:4],storage=tests)
if __name__=='__main__':print(json.dumps(trial(),sort_keys=True,indent=1))
