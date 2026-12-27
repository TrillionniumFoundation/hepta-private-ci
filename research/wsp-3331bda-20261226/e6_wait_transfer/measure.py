"""Full-path paired validation, only after trajectory manifests are frozen."""
from ENV import *
from scipy.sparse import csr_matrix
from collections import defaultdict

FIELDS=('mean','fee_saved','accuracy','calls_saved','reads_saved','risk_reduction','J')
DIRECTION=np.array([1,-1,1,-1,-1,-1,1])
TOL=1.e-10


def laws():
    from experiment import E6,context,codec
    from edits import OWN
    return [('learned',OWN),('independent',context.load_independent(codec.decode(E6)['nominal_raw'],31))]


def backward(t,p,law,trees):
    # Recompute the entire joint terminal law by backward messages, including
    # target motion after stopping. No observed signal is supplied in future.
    mass=law.initial_mass(p['prior_distance'])
    T=[law.transition(q,d)for q,d in zip(p['duration'],p['drive'],strict=True)]
    E=[law.emission(r,np.asarray(t.MODEL['confusion'])) for r in p['reliability']]
    end=np.column_stack((law.positive,~law.positive)).astype(float)
    fail=p['failure_probability']
    cache={}
    result=[]
    for tree in trees:
        outcomes=defaultdict(float)
        for tr in tree:
            if tr.path not in cache:
                v=end
                for j in range(5,-1,-1):
                    if j<len(tr.path):
                        e=tr.path[j][1]
                        if e==t.FAIL:v=v*fail
                        elif e!=t.NONE:v=v*((1.-fail)*E[j][:,e,None])
                    v=T[j]@v
                cache[tr.path]=mass@v
            positive,negative=cache[tr.path]
            gain,loss=(positive,negative)if tr.q==1 else (negative,positive)
            outcomes[float(tr.fee)-1,tr.n]+=gain
            outcomes[float(tr.fee)+1,tr.n]+=loss
        total=sum(outcomes.values())
        assert abs(total-1)<TOL and min(outcomes.values())>-TOL
        result.append({k:float(v/total)for k,v in outcomes.items()})
    return result


def lower_tail(law):
    left=.05;value=0.
    for k,v in sorted(law.items(),reverse=True):
        portion=min(v,left)
        value+=k*portion
        left-=portion
        if left<=0:break
    assert abs(left)<TOL
    return 20*value


def tables(t,sc,panel,batches,law):
    out=[]
    for p,(trees,index)in zip(panel,batches,strict=True):
        direct=sc.worldscores(p,law,{i:t.singleton(q)for i,q in enumerate(trees)})
        checks=backward(t,p,law,trees)
        for i,table in direct.items():
            stats,losses=table
            check=checks[i]
            collapsed=Counter()
            for (x,calls),prob in check.items():collapsed[x]+=prob
            assert set(losses)==set(collapsed)
            assert all(abs(losses[x]-v)<TOL for x,v in collapsed.items())
            assert abs(stats[3]-sum(c*v for (_,c),v in check.items()))<TOL
            assert abs(stats[0]+sum(x*v for (x,_),v in check.items()))<TOL
        out.append((direct,checks))
    return out


def aggregate(sc,book,weights):
    raw=np.array([v for v,m in book])
    n=len(book)
    ls=sorted(set(x for m in book for x in m[1]),reverse=True)
    pos={x:j for j,x in enumerate(ls)}
    row=[];col=[];prob=[]
    for i,(_,m)in enumerate(book):
        for x,v in m.items():
            row.append(i);col.append(pos[x]);prob.append(v)
    mass=csr_matrix((prob,(row,col)),shape=(n,len(ls)))
    knots=np.array(ls)
    pooled=np.asarray(mass.mean(axis=0)).ravel()
    tail=lower_tail(dict(zip(ls,pooled,strict=True)))
    assert abs(tail-sc.shortfall(knots,pooled))<TOL
    mu=raw.mean(0)
    J=mu[0]-.25*tail-.01*mu[3]
    totals=np.r_[mu,tail,J]
    risk=np.array([lower_tail(m)for v,m in book])
    local=np.c_[raw,risk,raw[:,0]-.25*risk-.01*raw[:,3]]
    draws=np.concatenate([part@(raw[:,0]-.01*raw[:,3])-.25*sc.shortfall(
                  knots,(mass.T@part.T).T)for part in np.array_split(weights,16)])
    return totals,local,draws


def paired(now,source,one,other,scored):
    y,t,b=now
    x,s,a=source
    values=(y-x)*DIRECTION
    table=(t-s)*DIRECTION
    loss=table<-TOL
    success=table>TOL
    changed=positive=tiny=0
    variation=0.
    for i,(c,d)in enumerate(zip(one,other,strict=True)):
        if c==d:continue
        changed+=1
        z=scored[i][1]
        tv=.5*sum(abs(z[c].get(k,0.)-z[d].get(k,0.))for k in (z[c].keys()|z[d].keys()))
        variation=max(variation,tv)
        if tv>TOL:positive+=1
        elif tv>0.:tiny+=1
    q=tuple(float(z)for z in np.quantile(b-a,[.025,.975]))
    clear=bool((values[[0,3,5]]>=-TOL).all()and not loss[:,[0,3,5]].any())
    return dict(gain=dict(zip(FIELDS,values.tolist(),strict=True)),
        worlds=dict(better=success.sum(0).tolist(),worse=loss.sum(0).tolist(),
                    worst=table.min(0).tolist(),joint_regressions=int(loss[:,[0,3,5]].any(1).sum())),
        tree_changes=changed,joint_changes=positive,tiny=tiny,max_tv=variation,
        paired95=q,protected=clear,pass_all=bool(clear and values[-1]>TOL))


def analyze(t,sc,panel,batches,law,aliases,weights):
    scored=tables(t,sc,panel,batches,law)
    plans={alias:tuple(index[uid]for trees,index in batches)for alias,uid in aliases.items()}
    separate={}
    for sig in plans.values():
        if sig not in separate:
            data=[rows[0][v]for rows,v in zip(scored,sig,strict=True)]
            separate[sig]=aggregate(sc,data,weights)
    rows={}
    def contrast(u,v):
        return paired(separate[plans[u]],separate[plans[v]],plans[u],plans[v],scored)
    for name,pattern in sorted(plans.items()):
        key,arm=name.split('.')
        if arm=='original':
            rows[key]=dict(base=separate[pattern][0].tolist())
    for name,pattern in sorted(plans.items()):
        key,arm=name.split('.')
        if arm=='original':continue
        rows[key][arm]=contrast(name,key+'.original')
        if arm in ('protected','pooled'):
            cmp=key+('.bp_guard'if arm=='protected'else '.bp_pool')
            rows[key][arm]['against_bp']=contrast(name,cmp)
    return dict(fields=FIELDS,base_fields=('mean','fee','accuracy','calls','reads','risk','J'),
                behavior_count=len(separate),models=rows)


def compare(t,sc,panel,results,aliases,dev,mode):
    n=len(panel['ordinary'])
    weights=np.random.default_rng(826451731).multinomial(n,np.full(n,1/n),999)/n
    passed=Counter()
    book={}
    for name,law in laws():
        for group,worlds in panel.items():
            r=analyze(t,sc,worlds,results[group],law,aliases,weights)
            for tag,rows in r['models'].items():
                for arm,z in rows.items():
                    if arm=='base':continue
                    passed[tag+'.'+arm]+=int(z['pass_all'])
            filename='scores_'+group+'_'+name+'.json'
            if not dev:
                if mode=='verify':assert (HERE/filename).is_file()
                book[filename]=write(filename,r)
            print(group,name,r['behavior_count'],{k:[v['protected'][m]for m in
              ('joint_changes','tree_changes','pass_all')]for k,v in r['models'].items()},flush=True)
    if not dev:
        all_valid=[k for k,v in passed.items()if v==4]
        outcome=dict(verified=digest(pack(read('sealed.json'))),files=book,
                     pass_counts=dict(passed),all_valid=all_valid)
        if mode=='verify':assert (HERE/'decision.json').is_file()
        write('decision.json',outcome)
        print('accepted across both laws and domains',all_valid,flush=True)
