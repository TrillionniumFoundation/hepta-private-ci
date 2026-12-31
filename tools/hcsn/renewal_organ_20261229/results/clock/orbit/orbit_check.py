"""Independent synthetic evaluation only, never reads a sample file."""
from pathlib import Path
import sys,json,hashlib,time,math
import numpy as np
HERE=Path(__file__).resolve().parent
PLAN='fc381cef96fe7ed9e5ee4d43366ac27d5d31b6cbfa55236cac54b62a8fec6fbe'
MODEL='b7970796c292bfadb4e17d87ae61fb1ec9e1b595f0ea5df7d32c572a638f5557'

def check(ok):
    if not ok:raise ArithmeticError('orbit audit')

def read(root):
    root=Path(root).resolve()
    data=(HERE/'orbit_protocol.json').read_bytes()
    check(hashlib.sha256(data).hexdigest()==PLAN)
    check(hashlib.sha256((HERE/'orbit_swap.py').read_bytes()).hexdigest()==MODEL)
    plan=json.loads(data)
    for n,h in plan['sources'].items():
        check(hashlib.sha256((root/n).read_bytes()).hexdigest()==h)
    sys.path[:0]=[str(HERE),str(root),str(root.parent)]
    import orbit_swap as impl,clock_draw as fixture
    return impl,fixture,plan

def evaluation(o,d,plan):
    params=plan['heldout'][0]
    n=params['pairs']
    data=d.draw(np.random.default_rng(params['seed']),n)
    chosen={}
    cost={}
    timings={}
    for length in (32,96):
        ids,x=d.rows(data,length)
        time0=time.process_time_ns()
        for i in range(0,len(x),512):
            batch=x[i:i+512]
            predictions,_,jobs=o.run(batch,o.ARMS,controls=True)
            for k,values in predictions.items():
                if k not in chosen:chosen[k]=np.zeros((n,2),dtype='i1')
                chosen[k][ids[i//2:(i+len(batch))//2]]=values.reshape(-1,2)
            for k,value in jobs.items():cost[k]=cost.get(k,0)+int(value)
        timings[str(length)]=time.process_time_ns()-time0
    # Enter scoring only after prediction is complete.
    idx,_,dur,y=data
    y=y[:,None]*np.array([1,-1])
    static=np.isin(idx,[0,1,6,7,12,13])
    before=chosen['parent']==y
    stats={}
    for k,pred in chosen.items():
        check(np.all(abs(pred)==1))
        after=pred==y
        diff=after.astype(int)-before.astype(int)
        def row(sel):
            return dict(n=int(sel.sum())*2,correct=int(after[sel].sum()),
                        plus=int((diff[sel]==1).sum()),minus=int((diff[sel]==-1).sum()))
        stats[k]=dict(overall=row(idx>=0),static=row(static),dynamic=row(~static),
                t32=row(dur==32),t96=row(dur==96),
                start=[int(after[:,i].sum())for i in range(2)],
                sign_asymmetries=int((pred[:,0]!=-pred[:,1]).sum()))
        if k in ('mirror','parent','point','all_profiles'):
            stats[k]['profiles']=[row(idx==i)for i in range(24)]
    compare={}
    for other in ('parent','point'):
        a=(chosen['mirror']==y)[~static,0]
        b=(chosen[other]==y)[~static,0]
        w=int((a&~b).sum());l=int((b&~a).sum())
        m=w+l
        # Exact integer upper tail, reported p rounded only for display.
        num=sum(math.comb(m,i)for i in range(w,m+1))
        compare[other]=dict(n=int(len(a)),plus=w,minus=l,p=num/(1<<m),
                           below_025=bool(num*40<1<<m))
    return dict(lock=PLAN,model=MODEL,stats=stats,comparisons=compare,cost=cost),timings

def development(o,d):
    params=(77241,2048)
    data=d.draw(np.random.default_rng(params[0]),params[1])
    checks=dict(orbit_members=0,swaps=0,mirror_agreement=0,pruned_input=0,
                pruned_work=0,full_work=0,profile_conditionals=0)
    seconds={}
    witnesses=[]
    for n in (32,96):
        g=o.permutations(n)
        check(np.array_equal(g[0],np.arange(n)))
        for i in range(32):
            for j in range(32):check(np.array_equal(g[i,g[j]],g[(i+j)%32]))
        ids,x=d.rows(data,n)
        batch=x[:512]
        old=o.vectors(batch,bayes=False)
        cur=6*(old['b'][:,:,:2]-.375)/2.*float(np.float32(1/3))
        mem=2*(old['memory'][:,:,:2]-.5)
        m=np.stack([np.array([[2,-2,0,0],[4,-4,-1,1]],np.float32)]*2)
        heads=np.einsum('bci,coi->bco',np.concatenate([cur,mem],axis=2),m)
        check(np.array_equal(heads[:,:,0],old['margins']))
        z=2*old['margins']-2*(old['memory'][:,:,0]-old['memory'][:,:,1])
        check(np.array_equal(heads[:,:,1]>0,z>0)and np.array_equal(heads[:,:,1]<0,z<0))
        at=time.process_time_ns()
        a,b,c=o.run(batch)
        seconds['prune'+str(n)]=time.process_time_ns()-at
        at=time.process_time_ns()
        all_a,all_b,all_c=o.run(batch,prune=False)
        seconds['full'+str(n)]=time.process_time_ns()-at
        for k in a:check(np.array_equal(a[k],all_a[k]))
        check(np.array_equal(b['mirror'],all_b['mirror']))
        check(np.array_equal(a['parent'],np.where(old['hcsn_mix']>0,1,-1)))
        at=time.process_time_ns()
        o.vectors(batch,bayes=False)
        seconds['parent'+str(n)]=time.process_time_ns()-at
        checks['pruned_input']+=len(batch)
        checks['pruned_work']+=c['row_calls']+c['mirror_rows']
        checks['full_work']+=all_c['row_calls']+all_c['mirror_rows']
        where=np.flatnonzero(b['mirror']>=0)
        check(len(where)>0)
        # Verify every input, including duplicates on shorter orbits, under rerouting.
        samples=np.concatenate((batch[where[:8]],batch[:2],
                    np.stack((np.ones(n,dtype='i1'),np.tile(np.array([1,-1],'i1'),n//2)))))
        for row in samples:
            x1=row[g]
            q,indices,_=o.run(x1)
            qn,negative,_=o.run(-x1)
            old=q['parent'];new=q['mirror'];yes=indices['mirror']>=0
            check(np.all(x1.sum(1)==row.sum()))
            check(int(old.sum())==int(new.sum())and yes.sum()in (0,2))
            check(np.array_equal(indices['mirror'],negative['mirror']))
            checks['orbit_members']+=32
            if not yes.any():continue
            checks['swaps']+=1
            check(len({u.tobytes()for u in x1})==32)
            y=np.flatnonzero(yes)
            i,j=(y if old[y[0]]==-1 else y[::-1])
            check(np.array_equal(x1[i][g[indices['mirror'][i]]],x1[j]))
            check(np.array_equal(x1[j][g[indices['mirror'][j]]],x1[i]))
            check(np.all(qn['mirror'][yes]==-new[yes]))
            checks['mirror_agreement']+=1
            cond=[]
            for z in (x1[i],x1[j]):
                (u,v),(w,t)=o.conditional(z)
                up,dn=o._integer(z)
                check([a+b for a,b in zip(u,w)]==up and [a+b for a,b in zip(v,t)]==dn)
                checks['profile_conditionals']+=24
                cond.append((up,dn))
            (xp,xm),(yp,ym)=cond
            gain=sum(xp)-sum(xm)-sum(yp)+sum(ym)
            loss=sum(xm)+sum(yp)
            check(8*gain>loss)
            if not any(r['n']==n for r in witnesses):
                def val(z):return str(sum(int(v>0)<<k for k,v in enumerate(z)))
                witnesses.append(dict(n=n,negative_to_positive=val(x1[i]),positive_to_negative=val(x1[j]),
                                      score_num=str(8*gain-loss)))
    return dict(checks=checks,witnesses=witnesses),seconds

def main(root,out):
    o,d,plan=read(root)
    pre,devtime=development(o,d)
    print('development',pre['checks'],devtime,flush=True)
    result,seconds=evaluation(o,d,plan)
    result['development']=pre
    out=Path(out)
    out.mkdir(exist_ok=True)
    for n,q in (('orbit_report',result),('orbit_time',dict(heldout=seconds,development=devtime))):
        raw=(json.dumps(q,indent=2,sort_keys=True)+'\n').encode()
        (out/(n+'.json')).write_bytes(raw)
        print(n,len(raw),hashlib.sha256(raw).hexdigest())
    print(result['cost'],seconds,result['comparisons'])
    for k,w in result['stats'].items():
        print(k,w['overall'],w['static'],w['dynamic'],w['sign_asymmetries'])

if __name__=='__main__':main(*sys.argv[1:])
