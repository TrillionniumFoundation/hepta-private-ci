"""Frozen tests for source transfer. The receiver's labels arrive episode by episode."""
from charts import *
from events import get
from subsets import T as TAU
def sources():
    rows,a=data()
    assert a==read('audit')
    X=design(rows)
    for t in ('c','f','o','fw','ow'):
        order=[(sha(x['task_id']),t,x['trial'])for x in sorted(get(t)['simulations'],key=lambda x:x['end_time'])]
        yield 'telecom',t,rows,X,order,[u for u in KNOWN if u!=t[0]]
    for dm,_,rr in previous_data():
        rows=[(s,None,e,None,px,(y,),j,None)for s,_,e,j,px,y,n in rr]
        X=design(rows)
        for t in TAU:
            order=sorted({r[2]for r in rows if r[0]=='train'and r[2][1]==t},key=lambda e:sha('4379|'+repr(e)))
            yield dm,t,rows,X,order,list(TAU.replace(t,''))
def prepare(dm,t,rows,X,order0,others):
    def sub(split,ts):return np.array([i for i,r in enumerate(rows)if r[0]==split and r[2][1]in ts])
    I=sub('train',others);J=sub('test',[t]);R=sub('test',others)
    seen=sorted({rows[i][5]for i in I});k0=len(seen)
    G,H=mass(X[I],np.eye(k0)[[seen.index(rows[i][5])for i in I]],episode_weight([rows[i][2]for i in I]))
    W=direct(G,H,.3);W.setflags(write=False)
    ep=defaultdict(list)
    for i in sub('train',[t]):ep[rows[i][2]].append(i)
    new=[e for e in order0 if e in ep]
    assert len(new)==len(set(new))==len(ep)
    E=[];idx=[];ws=[];width=[k0];lens=[]
    for e in new:
        Z=ep[e]
        lens.append(len(Z))
        for i in Z:
            y=rows[i][5]
            if y not in seen:seen.append(y)
            E.append(i);idx.append(seen.index(y));ws.append(25/len(Z))
        width.append(len(seen))
    d=rows,X,J,W,seen,np.array(E),np.array(ws),np.eye(len(seen))[idx],width,lens
    return d,R,G,H
def score(d,U,func):
    rows,X,_,_,acts,*_=d
    ep=[rows[i][2]for i in U]
    w=episode_weight(ep)
    pred=[acts[j]for j in func(X[U]).argmax(1)]
    y=[rows[i][5]for i in U]
    hit=np.array([a==b for a,b in zip(pred,y)])
    groups=defaultdict(list)
    for i,e in enumerate(ep):groups[e].append(i)
    tool=np.array([t!=REPLY for t in y])
    return dict(balanced=rate(w,hit),tools=float(hit[tool].mean()),exact=sum(int(hit[g].all())for g in groups.values()),episodes=len(groups),actions=len(U),groups=len({e[0]for e in ep}))
def trial(dm,t,rows,X,sequence,others):
    d,R,G,H=prepare(dm,t,rows,X,sequence,others)
    a=batches(d,1);W=d[3];J=d[2];out={}
    for k in ['base','full','gain','random','structure','linear','residual']:
        start=perf_counter_ns()
        if k=='base':f=lambda A:A@W
        elif k in ('residual','linear'):f=bp(W,a,k,.003 if k=='linear'else .001,3,4379)
        else:
            if k=='full':idx=np.arange(768)
            elif k=='structure':idx=np.arange(192)
            else:idx=pick(order(G,H,k),192)
            ww,_=update(d,a,idx,30. if k=='full'else 10.)
            f=lambda A:A@ww
        cost=(perf_counter_ns()-start)/1.e9
        out[k]=dict(seconds=cost,new=score(d,J,f),old=score(d,R,f))
        if k=='base' and dm=='telecom':
            ref=read('scores_template')['scores']
            # Output details differ because the prior excludes the matching source.
            assert out[k]['new']['episodes']==96
    print(dm,t,[round(v['new']['balanced'],5)for v in out.values()],flush=True)
    return dict(task=dm,target=t,prior=others,episodes_added=len(a),initial=W.shape[1],terminal=len(d[4]),models=out)
if __name__=='__main__':
    res=[]
    for x in sources():
        res.append(trial(*x))
        write0('generalization',dict(plan=sha((P0/'generalization_plan.json').read_bytes()),data=res))

