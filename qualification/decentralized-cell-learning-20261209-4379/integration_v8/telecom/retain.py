"""Abstain from replacing a correct prefix until evidence of a mismatch arrives."""
from route import *
def cold_fit(rows):
    X=design(rows)
    I=np.array([i for i,r in enumerate(rows)if r[0]=='train'and r[2][1]in KNOWN])
    M=np.array([i for i,r in enumerate(rows)if r[0]=='train'and r[2][1]=='m'])
    J=np.array([i for i,r in enumerate(rows)if r[0]=='test'])
    acts=sorted({rows[i][5]for i in I})
    G,H=mass(X[I],np.eye(len(acts))[[acts.index(rows[i][5])for i in I]],weights(rows,I))
    W=direct(G,H,.3)
    ep,by=stream(rows)
    for _,kind,e in ep:
        if kind==1:
            for i in by[e]:
                if rows[i][5]not in acts:acts.append(rows[i][5])
    C,D=mass(X[M],np.eye(len(acts))[[acts.index(rows[i][5])for i in M]],weights(rows,M))
    V=pad(W,len(acts));B=pad(H,len(acts))
    fits=[W,direct(C+G,D+B,.3),direct(C+.1*G,D+.1*B,.03),direct(C,D,.3)]+[direct(C,D+l*V,l)for l in (30.,300.,3000.)]
    return J,[predict(U,X[J],acts)for U in fits],acts
def retain(rows,J,cold,acts):
    ref=read('route')['heldout']
    rules=['error','bundle','bad_bundle','two_errors','none']
    out={}
    for label,tags in dict(known=KNOWN,mini=['m'],workflow=['fw','ow'],all=ALL).items():
        ix=[j for j,i in enumerate(J)if rows[i][2][1]in tags];U=J[ix]
        V=[[p[j]for j in ix]for p in cold]
        D=defaultdict(list)
        for j,i in enumerate(U):D[rows[i][2]].append(j)
        predictions={q+'_'+k:[None]*len(ix)for q in rules for k in ('anchor','vote')}
        for e,I in D.items():
            loss=np.zeros(K);n=0;bundle=False;failed=False
            for j in I:
                candidates=[p[j]for p in V];b=candidates[0]
                v,_=mix(candidates,loss,1.)
                enabled=dict(error=n>0,bundle=bundle,bad_bundle=failed,two_errors=n>=2,none=True)
                for k,f in enabled.items():
                    predictions[k+'_anchor'][j]=candidates[4]if f else b
                    predictions[k+'_vote'][j]=v if f else b
                truth=rows[U[j]][5]
                n+=int(truth!=b)
                bundle|=len(truth)>1;failed|=(len(truth)>1 and truth!=b)
                loss+=np.array([p!=truth for p in candidates],float)
        results={}
        for rule,p in predictions.items():
            r=metric(rows,U,acts,p)
            old=[all(V[0][j]==rows[U[j]][5]for j in I)for I in D.values()]
            new=[all(p[j]==rows[U[j]][5]for j in I)for I in D.values()]
            if rule.startswith(('error_','bad_bundle_','two_errors_')):assert old==new
            if rule=='none_vote':assert abs(r['balanced']-ref[label]['1.0']['balanced'])<1.e-12
            changes=sum(x!=y for x,y in zip(p,V[0]))
            results[rule]=dict(**{k:r[k]for k in ('balanced','tool_top','complete','bundle_match','episodes')},changes=changes,
                    lost=sum(a and not b for a,b in zip(old,new)),gained=sum(b and not a for a,b in zip(old,new)))
        out[label]=results
        print(label,{k:(round(r['balanced'],4),r['complete'],r['bundle_match'])for k,r in results.items()if k in ('error_anchor','error_vote','bad_bundle_anchor','bad_bundle_vote')})
    return out
if __name__=='__main__':
    rows,a=data();assert a==read('audit')
    results=retain(rows,*cold_fit(rows))
    write('retain',dict(plan=sha((HERE/'retain_plan.json').read_bytes()),results=results))
