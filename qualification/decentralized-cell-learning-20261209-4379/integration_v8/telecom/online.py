"""A previously unknown recorded agent joins under the public simulated interaction protocol."""
from transfer import *
from learner import la
def pad(W,n):return np.pad(W,((0,0),(0,n-W.shape[1])))if W.shape[1]!=n else W
class RLS:
    def __init__(self,lam,G,H,W):
        self.lam=lam;self.G=G.copy();self.H=H.copy();self.W=W.copy()
        self.P=direct(self.G,np.eye(len(self.G)),lam)
        self.ss=0.;self.worst=0.;self.mismatches=0;self.ncheck=0
    def align(self,k):
        self.W=pad(self.W,k);self.H=pad(self.H,k)
    def add(self,X,Y):
        t=perf_counter()
        self.align(Y.shape[1])
        # R = w^-1 I + X P X^T. The right-side reduction uses the same factor.
        U=X@self.P
        R=X@U.T
        R.flat[::len(R)+1]+=len(Y)/25
        L=la.cholesky(R,lower=True,check_finite=False)
        V=la.solve_triangular(L,U,lower=True,check_finite=False)
        self.W+=V.T@la.solve_triangular(L,Y-X@self.W,lower=True,check_finite=False)
        self.P-=V.T@V
        self.ss+=perf_counter()-t
        # Independent recurrence audit uses the original new rows.
        A,B=mass(X,Y,np.full(len(Y),25/len(Y)))
        self.G+=A;self.H+=B
    def compare(self,E):
        W=direct(self.G,self.H,self.lam)
        self.worst=max(self.worst,float(np.max(abs(W-self.W))))
        self.ncheck+=E.shape[0]
        self.mismatches+=int(np.count_nonzero((E@W).argmax(1)!=(E@self.W).argmax(1)))
    def audit(self):return dict(add_seconds=self.ss,max_abs=self.worst,decision_diffs=self.mismatches,checked=self.ncheck)
def stream(rows):
    ev=[];I=defaultdict(list)
    for i,r in enumerate(rows):
        if r[0]=='train'and r[2][1]=='m':I[r[2]].append(i)
    for x in get('m')['simulations']:
        ep=(sha(x['task_id']),'m',x['trial'])
        if ep not in I:continue
        ev+= [(x['start_time'],0,ep),(x['end_time'],1,ep)]
    assert len(ev)==2*len(I)==600
    # Start before completion on timestamp ties. No fitting from concurrent unfinished trajectories.
    return sorted(ev),I
def predict(W,A,acts,empty=False):
    return [REPLY]*A.shape[0]if empty else [acts[i]for i in (A@W).argmax(1)]
def run():
    rows,a=data();assert a==read('audit')
    X=design(rows)
    def ids(group,who):return np.array([i for i,r in enumerate(rows)if r[0]==group and r[2][1]in who])
    I=ids('train',KNOWN)
    labels=sorted({rows[i][5]for i in I});orig=labels[:]
    w=weights(rows,I);assert abs(w.sum()-7500)<1.e-8
    Y=np.eye(len(labels))[[labels.index(rows[i][5])for i in I]]
    G,H=mass(X[I],Y,w)
    W0=direct(G,H,.3);zero=np.zeros_like
    states={'fusion':RLS(.3,G,H,W0),'fast':RLS(.03,G*.1,H*.1,W0),
            'local':RLS(.3,zero(G),zero(H),zero(W0))}
    for lam in (30,300,3000):states['anchor'+str(lam)]=RLS(lam,zero(G),lam*W0,W0)
    events,by=stream(rows);waiting={};seen=set();own=set()
    pro={m:{}for m in [*states,'frozen']};snapshots={};n=0;depth=[];stale=[]
    J={k:ids('test',s)for k,s in [('known',KNOWN),('mini',['m']),('workflow',['fw','ow'])]}
    D=ids('test',ALL);E=X[D]
    def snapshot():
        panel={};size=len(labels)
        for key,state in states.items():
            state.compare(E)
            panel[key]={}
            for who,U in J.items():
                p=predict(state.W,X[U],labels,key=='local' and n==0)
                r=metric(rows,U,own if key=='local'else labels,p)
                panel[key][who]={q:r[q]for q in ('balanced','first','bundle_match','unseen','complete','tool_top')}
        print(n,size,[(k,round(v['mini']['balanced'],4),v['mini']['bundle_match'])for k,v in panel.items()],flush=True)
        snapshots[str(n)]=dict(labels=size,own=len(own),models=panel)
    marks=read('online_plan')['snapshots'];snapshot()
    for time,event,e in events:
        U=by[e];A=X[U]
        if event==0:
            assert e not in seen and e not in waiting
            # Offline replay of each session's prefixes, bound to the start-of-session state.
            # Each row uses only that row's earlier messages and its frozen row-independent model.
            waiting[e]=n;depth.append(len(waiting))
            for k,state in states.items():pro[k][e]=predict(state.W,A,labels,k=='local' and n==0)
            pro['frozen'][e]=predict(W0,A,orig)
        else:
            stale.append(n-waiting.pop(e));seen.add(e)
            for i in U:
                act=rows[i][5];own.add(act)
                if act not in labels:labels.append(act)
            Y=np.eye(len(labels))[[labels.index(rows[i][5])for i in U]]
            for state in states.values():state.add(A,Y)
            n+=1
            if n in marks:snapshot()
    assert not waiting and n==300
    pre={};U=ids('train',['m'])
    for k,d in pro.items():
        predictions=[d[rows[i][2]][rows[i][6]]for i in U]
        q=metric(rows,U,orig if k=='frozen'else labels,predictions)
        # A final-vocabulary unknown count would include actions not yet seen at prediction time.
        q.pop('unseen');pre[k]=q
    print('pre',[(k,r['balanced'],r['bundle_match'])for k,r in pre.items()])
    out=dict(plan=sha((HERE/'online_plan.json').read_bytes()),schedule=sha(repr(events)),episodes=n,max_concurrency=max(depth),
        max_delay=max(stale),mean_delay=np.mean(stale),snapshots=snapshots,prequential=pre,audit={k:s.audit()for k,s in states.items()})
    write('online',out)
if __name__=='__main__':run()
