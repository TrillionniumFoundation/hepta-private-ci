"""Two strict updates, one 6664-byte field, exact verification before local commit."""
from pathlib import Path
import sys,json,tempfile
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r7_core as c
import r7_journal as db
import r7_fault as fault
import r8_model as m
import r8_long as lo
import r8_ceiling as ceiling
from r7_core import need,sha
STREAM=(128,138,138,142,150)
SLOTS=(0,1,2,4)
def six(short,long):
    return [*short[:3],long[0],short[3],long[1]]
class Strict:
    def __init__(self):
        self.case=m.Model()
        self.long=lo.Shared()
        # No short probability (resolved or unresolved) may use a long slot.
        for (Y,u,N),((R,L,U,V),_) in zip(self.case.short,self.case.Y,strict=True):
            need(all(sum(Y[i])+R[i]+L[i]+U[i]+V[i]==0 for i in lo.IDX),'padding')
    def status(self,W,ppm):
        scores=m.d.post(self.case,W,ppm)
        z=six([scores[i]for i in SLOTS],self.long.score(W,ppm))
        return z[0]['absolute'][0]>=810000000 and all(v['drift']['passed']for v in z)
    def check(self,W,ppm,proposal):
        need(not self.status(W,ppm),'already certified')
        M,b=self.case.constraint(W,ppm,0)
        w=proposal['dual']['multipliers']
        dual=c.dual(M,b,w)
        need(dual==proposal['dual'],'support')
        if dual['infeasible']:
            need(proposal['status']=='separated','separation')
            return dict(status='separated',field=sha(W),ppm=ppm,dual=dual)
        need(proposal['status']=='candidate','no accepted candidate')
        idx=proposal['short']
        need(not set(idx).intersection(lo.IDX),'short-only proposal')
        short=c.apply(W,idx)
        k=self.long.propose(W)[0][2]
        V=c.apply(short,[k])
        z=self.case.validate(W,V,ppm,0,(M,b))
        z['original']=six([z['original'][i]for i in SLOTS],self.long.score(V,ppm))
        z['previous']=six(z['previous'],self.long.compare(W,V,ppm))
        z['cumulative']=six(z['cumulative'],self.long.compare(c.initial(),V,ppm))
        for tag in ('previous','cumulative'):
            need(len(z[tag])==6 and all(v['passed']and v['net'][0]>=1000 for v in z[tag]),tag)
        need(self.status(V,ppm)and all(v['drift']['passed']for v in z['original']),'release')
        # Conservative search, bounded and independently checked at the reported rate.
        radius=m.score(self.case,V)
        need(radius>=ppm and self.status(V,radius),'parent radius')
        need(len(idx)>=dual['lower_bound'],'support bound')
        return dict(status='candidate',ppm=ppm,dual=dual,short=idx,long=k,check=z,
                    prior_radius=radius)
    def proof(self,ppm,steps,known=None):
        q=ceiling.separate(self.case,ppm,steps)if known is None else known['dual']
        need(q and q['infeasible'],'no separator')
        M,b=ceiling.necessary(self.case,ppm,steps)
        need(c.dual(M,b,q['multipliers'])==q,'path bound')
        return dict(steps=steps,ppm=ppm,dual=q)
def request(agent,q,accepted,ppm,known=None):
    before=db.check(q)[0]
    W=before[4]
    if agent.status(W,ppm):
        row=dict(status='kept',ppm=ppm,field=sha(W))
    else:
        if known is None:
            from r7_propose import propose
            idea=propose(agent.case,W,ppm,0)
            need(idea['status']in ('candidate','separated'),'unresolved proposal')
            if idea['status']=='candidate':idea['short']=idea['check']['flips']
        else:idea=known
        row=agent.check(W,ppm,idea)
    if known is not None:need(row==known,'published transition')
    if row['status']=='candidate':
        policy=db.Policy(accepted+[row])
        token=policy.commit(q,before[:4],'write',ppm,row['check']['flips'])
        need(token==db.view(q)[:4]and token[3]==row['check']['after'],'publish')
        accepted.append(row)
    else:need(db.check(q)[0]==before,'rejection')
    return row
def run(known=None):
    agent=Strict()
    if known is not None:need(len(known['events'])==len(STREAM),'events')
    accepted=[];events=[]
    with tempfile.TemporaryDirectory(prefix='strict_')as folder:
        q=db.connect(Path(folder)/'test.db')
        db.create(q)
        for j,ppm in enumerate(STREAM):
            row=request(agent,q,accepted,ppm,None if known is None else known['events'][j])
            events.append(row)
            print(ppm,row['status'],db.view(q)[0],file=sys.stderr,flush=True)
        policy=db.Policy(accepted)
        for _ in range(len(accepted)):fault.write(policy,q,'undo')
        head,stack=db.check(q)
        need(not stack and head[0]==2*len(accepted)and head[4]==c.initial(),'rollback')
        q.close()
    need([v['status']for v in events]==['kept','candidate','kept','candidate','separated'],'schedule')
    bound=[agent.proof(ppm,k,None if known is None else known['bound'][j])
           for j,(ppm,k)in enumerate(((130,3),(150,2),(176,1)))]
    answer=dict(order=[x[0]for x in c.r.LAWS],events=events,bound=bound,restored=list(head[:4]))
    if known is not None:need(known==answer,'replay')
    return answer
if __name__=='__main__':print(json.dumps(run(),indent=1,sort_keys=True))
