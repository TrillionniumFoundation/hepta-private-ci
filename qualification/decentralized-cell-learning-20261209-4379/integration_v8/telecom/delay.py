"""Tighter delayed-expert bounds using the arrival order and observable disagreement."""
from route import *
def prob(loss,eta):
    z=np.exp(-eta*(loss-loss.min()))
    return z/z.sum()
def now(eta,loss,w):
    # Posterior before this completion and after strictly earlier completions.
    q=prob(loss,eta)
    return .5*np.linalg.norm(q-w,ord=1),q
def trace(pre,ep,by,rows):
    ledger=[]
    for _,kind,e in ep:
        if kind==0:ledger.append(('start',e,None));continue
        loss=np.array([[float(p!=rows[i][5]) for p in votes]for i,votes in zip(by[e],zip(*pre[e]))])
        assert loss.shape==(len(by[e]),K)
        ledger.append(('end',e,loss.mean(0)))
    return ledger
def bound(ledger,eta):
    L=np.zeros(K);st={};tvpen=0.;varpen=0.;hoeff=0.;mix=0.;drift=0.;loss=0.;span=0.;d=0
    for when,e,z in ledger:
        if when=='start':
            st[e]=prob(L,eta)
        else:
            p=st.pop(e);tv,q=now(eta,L,p)
            r=z.max()-z.min();d+=int(r>0)
            var=q@((z-q@z)**2)
            mixloss=-math.log(q@np.exp(-eta*z))/eta
            gain=p@(z-np.min(z))-q@(z-np.min(z))
            assert gain<=tv*r+1.e-12
            # e^u <= 1+u+u^2 e^{max(u,0)}/2, and log(1+u)<=u.
            small=eta*math.exp(eta*r)*var/2
            assert q@z-mixloss<=min(small,eta*r*r/8)+1.e-11
            varpen+=min(small,eta*r*r/8);hoeff+=eta*r*r/8
            loss+=p@z;drift+=gain;span+=r;mix+=mixloss;tvpen+=tv*r;L+=z
    t=len(ledger)//2
    regret=loss-min(L);entropy=math.log(K)/eta
    assert abs(min(L)-math.log(np.mean(np.exp(-eta*(L-L.min()))))/eta-mix)<1.e-9
    assert mix-min(L)<=entropy+1.e-9
    assert regret<=entropy+varpen+tvpen+1.e-9
    return dict(disagreements=d,range_sum=span,entropy=entropy,observed_lag_cost=drift,arrival_TV_penalty=tvpen,
        average_expected=1-loss/t,regret=regret,hoeffding=hoeff,hybrid=varpen,upper=entropy+varpen+tvpen,per_event=(entropy+varpen+tvpen)/t)
if __name__=='__main__':
    rows,a=data();assert a==read('audit')
    pre,ep,by,J,cold,acts=collect(rows)
    ledger=trace(pre,ep,by,rows)
    old=read('route')['online'];out={}
    for key,r in old['scores'].items():
        d=bound(ledger,float(key))
        assert abs(d['average_expected']-r['expected'])<1.e-10 and abs(d['regret']-r['regret'])<1.e-9
        print(key,d['per_event'],d['regret']/300,d['arrival_TV_penalty'])
        out[key]=d
    write('delay',dict(scores=out,route_sha=sha((HERE/'route.json').read_bytes())))

