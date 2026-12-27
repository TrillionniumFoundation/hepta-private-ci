"""Recover exact branch witnesses, test both edit and training under identical targets."""
from front import (F,sys,record,read,tag,Ordered,verify_positive,M,fit,clock,
                  hypotheses,auditor,singleton,serial,Limited,run)
from clean import Clean
from branch import split,prep
from tight import adverse,prices,optimize
from choose import threshold
from panels import target,challenge
from ordered import Ordered

def setup(name,p,old,batch,goal):
    s=Limited(p,old,batch)
    stages,c,logs=run(p,old,batch,goal,'edit')
    prior,base,ns=stages[-1]
    assert len(prior)==1
    j=s.idx[prior[0][1]]
    passed={e['tree'] for e in logs['entries'] if e['original'] and e['rows'][-1]['ok']}
    ready={s.idx[t] for w,t in batch if t==old or tag(serial(singleton(t))) in passed}
    assert j in ready
    return s,ready,j,base

def match(s,ready,j,H,x,level):
    ids=[i for i,v in enumerate(x) if v]
    assert len(ids)<=len(s.batch)
    test=Ordered(s)
    ok,ev=test.fixed(s.costs(x),level,M)
    assert ok
    verify_positive(s,s.costs(x),M,ev,level)
    prev,opposite=test.fixed(s.A[:,:,:,j],level)
    assert not prev
    from witness import verify_negative
    hi=verify_negative(s,j,opposite,level)
    assert hi<level
    answer={}
    for mode in ('edit','bp'):
        answer[mode]=[(i,fit(s.p,s.trees[i],mode) if s.trees[i]!=s.old else [True,'base'])
                      for i in ids]
    answer.update(parts=len(ids),writes=len(set(ids)-ready),plan=[[i,x[i]] for i in ids],
                  gain=[float(h.metrics(x)[0]) for h in H],
                  S=[float(h.prices(x)[1]) for h in H],
                  advance=float(level-hi),verified=tag(ev))
    return answer

def unpack(s,z):
    x=[0]*s.n
    for i,d in z['witness']['ids']:
        x[i]=d
    assert sum(x)==M and min(x)>=0
    return x

def scope():
    from front import incidents
    out={}
    for group,i,p,old,batch,goal,item in incidents():
        if i!=450:
            continue
        s,ready,j,b=setup('iid450',p,old,batch,goal)
        H=[Clean(s,law,j) for law in (hypotheses(),auditor())]
        def save(x,ev):
            out['iid450']=match(s,ready,j,H,x,goal)
        rep=split(s,H,j,goal,extract=save)
        assert tag(rep)==tag(read('branch.json')['iid450'])
        assert min(out['iid450']['gain'])>0
        print('iid450',out['iid450'],flush=True)
        break
    for name,p in challenge():
        if name not in ('67-3','92-0'):
            continue
        old,batch,goal,t=target(name,p)
        s,ready,j,b=setup(name,p,old,batch,goal)
        H=[Clean(s,law,j) for law in (hypotheses(),auditor())]
        if name=='67-3':
            for k in (23,24,25,26):
                g=threshold(b,goal,k)
                initial=[prep(*prices(s,c),g) for c in adverse(s,j,g)]
                z=optimize(s,ready,ready,H,j,g,initial,'shared')
                brief=dict(bounds=z['envelope'])
                if z['witness']:
                    brief['verified']=match(s,ready,j,H,unpack(s,z),g)
                out[name+'_'+str(k)]=brief
                print(name,k,z['lower'],z['upper'],flush=True)
        else:
            initial=[prep(*prices(s,c),goal) for c in adverse(s,j,goal)]
            z=read('tight.json')[name]['shared_relaxed']
            out[name]=match(s,ready,j,H,unpack(s,z),goal)
            print(name,'offline',out[name],flush=True)
            for prefix in ('cached','all'):
                ids=ready if prefix=='cached' else set(range(s.n))
                z=optimize(s,ids,ready,H[:1],j,goal,initial,'shared')
                out[name+'_'+prefix]=z
                if z['witness']:
                    z['verified']=match(s,ready,j,H,unpack(s,z),goal)
                print(name,prefix,z['lower'],z.get('verified'),flush=True)
            if z['witness']:
                for i,v in z['witness']['ids']:
                    if i in ready:
                        continue
                    r=optimize(s,ready|{i},ready,H[:1],j,goal,initial,'shared')
                    out[name+'_one_'+str(i)]=r
                    if r['witness']:
                        r['verified']=match(s,ready,j,H,unpack(s,r),goal)
                    print('single',i,r['lower'],r.get('verified'),flush=True)
    return out

if __name__=='__main__':
    t=clock()
    result=scope()
    print('cpu',(clock()-t)/1e9)
    print(record('scope.json',result,sys.argv[1]))
