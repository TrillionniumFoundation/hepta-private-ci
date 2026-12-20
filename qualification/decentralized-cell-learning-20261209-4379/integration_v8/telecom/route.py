"""Turn archived agreement feedback into dispatch decisions without a source label."""
from online import *
NAMES=['frozen','fusion','fast','local','anchor30','anchor300','anchor3000']
K=len(NAMES)
def mix(votes,loss,eta):
    w=np.exp(-eta*(loss-loss.min()));w/=w.sum()
    # Agreement only. Neither function consults the current target.
    weights=defaultdict(float)
    for p,w0 in zip(votes,w):weights[p]+=float(w0)
    return max(weights,key=weights.get),w
def collect(rows):
    X=design(rows);I=np.array([i for i,r in enumerate(rows)if r[0]=='train'and r[2][1]in KNOWN])
    acts=sorted({rows[i][5]for i in I});w=weights(rows,I)
    G,H=mass(X[I],np.eye(len(acts))[[acts.index(rows[i][5])for i in I]],w)
    W=direct(G,H,.3)
    ep,by=stream(rows)
    z=np.zeros_like
    states=[RLS(.3,G,H,W),RLS(.03,.1*G,.1*H,W),RLS(.3,z(G),z(H),z(W))]
    states.extend(RLS(l,z(G),l*W,W)for l in (30.,300.,3000.))
    frozen=acts[:];pre={};n=0
    for _,kind,e in ep:
        U=by[e];A=X[U]
        if kind==0:
            pre[e]=[predict(W,A,frozen)]+[predict(s.W,A,acts,j==2 and n==0)for j,s in enumerate(states)]
        else:
            for i in U:
                if rows[i][5]not in acts:acts.append(rows[i][5])
            y=np.eye(len(acts))[[acts.index(rows[i][5])for i in U]]
            for state in states:state.add(A,y)
            n+=1
    assert n==300
    # Independent cold solve from the full original data, no incremental state.
    M=np.array([i for i,r in enumerate(rows)if r[0]=='train'and r[2][1]=='m'])
    C,D=mass(X[M],np.eye(len(acts))[[acts.index(rows[i][5])for i in M]],weights(rows,M))
    V=pad(W,len(acts));B=pad(H,len(acts))
    fits=[W,direct(C+G,D+B,.3),direct(C+.1*G,D+.1*B,.03),direct(C,D,.3)]+[direct(C,D+l*V,l)for l in (30.,300.,3000.)]
    J=np.array([i for i,r in enumerate(rows)if r[0]=='test'])
    cold=[predict(U,X[J],acts)for U in fits]
    for p,state in zip(cold[1:],states):assert predict(state.W,X[J],acts)==p
    return pre,ep,by,J,cold,acts
def prequential(rows,pre,ep,by):
    # Feedback associated with a start is released at that episode's completion.
    traces=read('online')['prequential'];scores={};D=0;inflight=0
    for _,kind,e in ep:
        if kind==0:D+=inflight;inflight+=1
        else:inflight-=1
    T=len(pre)
    assert abs(D/T-read('online')['mean_delay'])<1.e-12 and inflight==0
    opt=math.sqrt(math.log(K)/(T/8+D/4))
    for eta in (opt,.25,.5,1.,2.,4.):
        loss=np.zeros(K);pending={};matches=[];expected=[];losses=[];sharper=0
        for _,kind,e in ep:
            if kind==0:
                assert e not in pending
                pending[e]=loss.copy()
                continue
            # Evaluate the saved action sequence only after its actual completion.
            snapshot=pending.pop(e)
            per=[];acc=[];ex=[]
            for i,v in zip(by[e],zip(*pre[e])):
                p,w=mix(v,snapshot,eta);target=rows[i][5]
                r=np.array([x!=target for x in v],float)
                per.append(r);acc.append(p==target);ex.append(1-w@r)
            ell=np.mean(per,axis=0);loss+=ell;losses.append(ell)
            matches.append(np.mean(acc));expected.append(np.mean(ex))
        for j,k in enumerate(NAMES):assert abs(1-loss[j]/T-traces[k]['balanced'])<1.e-10
        regret=float(T-sum(expected)-loss.min());bound=math.log(K)/eta+eta*(T/8+D/4)
        assert regret<=bound+1.e-9
        scores[str(eta)]=dict(hard=np.mean(matches),expected=np.mean(expected),regret=regret,upper=bound)
    return dict(delay=D,eta=opt,total=T,best=max(r['balanced']for r in traces.values()),scores=scores)
def steer(rows,J,cold,acts):
    out={};groups={'known':KNOWN,'workflow':['fw','ow'],'mini':['m'],'all':ALL}
    for label,tags in groups.items():
        ix=[j for j,i in enumerate(J)if rows[i][2][1]in tags]
        U=J[ix];D=defaultdict(list)
        V=[[p[j]for j in ix]for p in cold]
        for j,i in enumerate(U):D[rows[i][2]].append(j)
        out[label]=rec={}
        def stats(pred):
            r=metric(rows,U,acts,pred)
            return {k:r[k]for k in ('n','episodes','complete','balanced','tool_top','bundle_match')}
        rec['frozen']=stats(V[0])
        rec['id']=stats([V[4][j]if rows[i][2][1]=='m'else V[0][j]for j,i in enumerate(U)])
        for eta in (0.,.25,.5,1.,2.,4.):
            predicted=[None]*len(U);sumhits=[];best=[];bounds=[];worst=-float('inf')
            for ep,ix0 in D.items():
                loss=np.zeros(K);soft=0.
                for j in ix0:
                    candidates=[p[j]for p in V]
                    action,w=mix(candidates,loss,eta)
                    predicted[j]=action
                    truth=rows[U[j]][5]
                    ell=np.array([c!=truth for c in candidates],float)
                    soft+=1-w@ell;loss+=ell
                L=len(ix0)
                assert L>0
                sumhits.append(soft/L);best.append(1-loss.min()/L)
                if eta:
                    b=math.log(K)/eta+eta*L/8
                    assert L-soft-loss.min()<=b+1.e-9
                    bounds.append(b/L);worst=max(worst,L-soft-loss.min()-b)
            rec[str(eta)]=dict(**stats(predicted),expected=np.mean(sumhits),episode_oracle=np.mean(best),
                  avg_normalized_bound=np.mean(bounds)if eta else None,worst_excess=worst if eta else None)
        print(label,[(k,round(r['balanced'],4),r['bundle_match'])for k,r in rec.items()],flush=True)
    return out
if __name__=='__main__':
    rows,a=data();assert a==read('audit')
    pre,ep,by,J,cold,acts=collect(rows)
    off=steer(rows,J,cold,acts)
    delay=prequential(rows,pre,ep,by)
    print(delay['delay'],delay['eta'],delay['scores']['1.0'])
    write('route',dict(plan=sha((HERE/'route_plan.json').read_bytes()),heldout=off,online=delay))
