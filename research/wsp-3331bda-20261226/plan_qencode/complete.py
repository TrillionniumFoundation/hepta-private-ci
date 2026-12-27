"""Replay all accepted old actors under the shared schema; audit off-tree states."""
from cardinal import *
from experiment import ENUM


def protected(old,pred):
    require(old['belief']==pred['belief'] and old['q'][0]==pred['q'][0] and old['q'][4:]==pred['q'][4:],
            'terminal or belief change')
    require(np.array_equal(old['mass'],pred['mass']) and np.array_equal(old['bank'],pred['bank']),
            'internal feature change')


def load(d):
    require(d.shape==(151,) and np.all(np.isfinite(d)),'entry')
    links=[[k,float(x)] for k,x in zip(UNION,d[147:],strict=True)]
    wr=BASE_WORDS.copy()
    for j,v in enumerate(d[:147]):
        if v!=0:
            wr[j//49,j%49]+=v
    model=dict(na.MODEL,network=dict(na.MODEL['network'],w2=wr[:,:48].tolist(),b2=wr[:,48].tolist()),
               raw_q_links_v1=links)
    rep=na.encoded(model)
    reader=na.codec.decode(rep)
    require(reader.pop('raw_q_links_v1')==links and na.encoded(na.restore(reader))==na.CLEAN,'decode and restore')
    actor=Adapter(CTX.deploy['NumpyPolicy'](reader),links)
    arr=np.column_stack((actor.core.network['w2'],actor.core.network['b2']))
    require(arr.tobytes()==wr.tobytes(),'weight mismatch')
    delta=[F(x)-F(y) for x,y in zip(arr.flat,BASE_WORDS.flat,strict=True)]+[F(v) for k,v in links]
    cost=dot(delta,delta)
    require(cost<=CAP**2,'over cap')
    return actor,dict(archive=sha(rep),cost=str(cost),old_file=sha(na.encoded(reader)),
                      words=sum(q!=0 for q in delta),restored=True)


def repeat(p,nodes,route,mode):
    tree=sc.target(nodes,route)
    _,d,solver=directions(p,nodes,route,mode)
    original,rec=na.reload_actor(np.r_[d,np.zeros(49)].reshape(4,49))
    actor,info=load(np.r_[d,np.zeros(4)])
    require(info['old_file']==rec['archive'] and rec['cost']==info['cost'] and
            rec['words']==info['words']<=147,'original not reproduced')
    require(na.present(p,actor)==tree,'wrong tree')
    states,actions,labels=na.check(p,tree)
    actions.update({k:4+int(y) for k,y in labels.items()})
    err=10.
    for k,a in actions.items():
        s=states[k]
        pred=actor.predict(p,s)
        protected(nodes[k][1],pred)
        q=pred['q']
        require(q==original.predict(p,s)['q'],'new readout differs from previous candidate')
        err=min(err,q[a]-max(q[j] for j,v in enumerate(CTX.legal(p,s)) if v and j!=a))
    require(err>=float(GAMMAS[1]),'gap')
    return dict(**info,states=len(states),margin=float(err),calls=solver.get('calls',0))


def graph(p):
    # Independently obtain a path for each canonical decision state.
    todo=[(CTX.initial(p),())]
    states=ENUM(CTX,p,True,5461)
    paths={}
    while todo:
        s,path=todo.pop()
        key=sc.context.canonical(s)
        if key in paths:
            continue
        require(states[key]==s,'path')
        paths[key]=path
        for a,ok in enumerate(CTX.legal(p,s)):
            if ok and a in (1,2,3):
                for e in sc.events(p,s,a):
                    todo.append((sc.next_state(p,s,a,e),path+((a,e),)))
    require(paths.keys()==states.keys(),'graph incomplete')
    return states,paths


def signature(p,s,old):
    x=np.r_[CTX.public_features(p,s),old['mass'],old['bank']]
    h=inputs(p,s,old)
    core=tuple(old['q'][j] for j in (0,4,5))
    return (h.tobytes(),x[[j%85 for j in UNION]].tobytes(),tuple(CTX.legal(p,s)),core)


def off_tree(p,route,row):
    nodes=sc.first(p)
    g=Geometry(p,nodes,route)
    target=sc.target(nodes,route)
    states,paths=graph(p)
    before={k:BASE.predict(p,s) for k,s in states.items()}
    tree={sc.context.canonical(s) for s in na.check(p,target)[0].values()}
    require(tree<=states.keys(),'excluded state')
    tree0={sc.context.canonical(v[0]) for v in nodes.values()}
    require(tree<=tree0,'path subset')
    require(len(route)==1,'one decision')
    key=route[0]
    k0=sc.context.canonical(nodes[key][0])
    sig=signature(p,states[k0],before[k0])
    aliases=[]
    for k,s in states.items():
        if k not in tree and signature(p,s,before[k])==sig:
            require(before[k]['q']==before[k0]['q'],'same frozen scores')
            diff=[f for f,v in s.items() if states[k0][f]!=v]
            aliases.append(dict(path=paths[k],difference=diff,charges=s['charges'],
                                from_action=sc.action(p,s,before[k]),forced=nodes[key][3]))
    results={}
    for gamma in GAMMAS[1:]:
        subset=row[str(gamma)]
        verify(g,subset['proof'],gamma)
        for mode in ('direct','bp'):
            rec=subset['results'][mode]['record']
            d,note=fit(g,subset['active'],gamma,mode)
            actor,audit=load(d)
            require(all(rec[q]==audit[q] for q in ('cost','archive','words')),'encoded actor')
            require(na.present(p,actor)==target,'fresh tree')
            graph_changes=[]
            changes=Counter()
            pairs=Counter()
            for k,s in states.items():
                new=actor.predict(p,s)
                old=before[k]
                protected(old,new)
                a=sc.action(p,s,old)
                z=sc.action(p,s,new)
                if a!=z:
                    changes['total']+=1
                    where=('target' if k in tree else 'removed' if k in tree0 else 'other')
                    changes[where]+=1
                    graph_changes.append([k,a,z])
                    pairs[f'{where}_{a}_to_{z}']+=1
                    if k in tree:
                        require(k==k0 and z==nodes[key][3],'additional in-tree decision')
            require(changes['target']==1,'change required')
            results[f'{mode}_{gamma}']=dict(changes=dict(changes),transitions=dict(pairs),
                       off_tree_changes=changes['total']-1,graph_receipt=sha(pack(sorted(graph_changes))))
    return dict(all_states=len(states),old_tree=len(tree0),target_tree=len(tree),out_of_tree=len(states)-len(tree),
         target_path=key,target_charges=states[k0]['charges'],aliases=aliases,results=results)


def run():
    worlds,plans=routes()
    previous=json.loads((HERE/'replay.json').read_bytes())['summaries']
    sparse=json.loads((HERE/'cardinal.json').read_bytes())['rows']
    risk={str(i):off_tree(worlds[i],plans[i],sparse[str(i)]) for i in TARGET}
    require([len(risk[str(i)]['aliases']) for i in TARGET]==[1,0],'alias mismatch')
    print({k:[r['off_tree_changes'] for r in v['results'].values()] for k,v in risk.items()},flush=True)
    rows={}
    for mode in ('direct','bp'):
        checked=[]
        for i,route in plans.items():
            if i not in TARGET:
                checked.append([i,repeat(worlds[i],sc.first(worlds[i]),route,mode)])
        audit=previous[mode]['public']
        count=len(checked)
        written=sum(r['words'] for i,r in checked)
        err=min(r['margin'] for i,r in checked)
        require(count==audit['passed']==192 and written==audit['written'] and err==audit['min_margin'],'baseline')
        states=sum(r['states'] for i,r in checked)
        final={}
        for gamma in GAMMAS[1:]:
            new=[sparse[str(i)][str(gamma)]['results'][mode]['record'] for i in TARGET]
            final[str(gamma)]=dict(reloaded_targets=count+len(new),untouched_worlds=len(worlds)-len(plans),
               written=written+sum(q['words'] for q in new),verified_states=states+sum(q['protected_states'] for q in new),
               min_gap=min(err,min(q['min_gap'] for q in new)),max_norm=max(audit['max_l2'],max(q['l2'] for q in new)),
               new_words=[q['words'] for q in new])
        rows[mode]=dict(original_success_count=count,same_words=written,same_min_margin=err,
            identical_reload_states=states,trace=sha(pack(checked)),recovery=final)
        print(mode,rows[mode],flush=True)
    return dict(arms=rows,risk=risk,sources={k:sha((HERE/k).read_bytes()) for k in
        ('complete.py','cases.py','geometry.py','diagnose.py','storage.py','cardinal.py','cardinal.json','replay.json')})


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--check',action='store_true')
    options=ap.parse_args()
    raw=pack(run())+b'\n'
    dest=HERE/'complete.json'
    if options.check:
        require(dest.read_bytes()==raw,'replay')
    else:
        with dest.open('xb') as f:
            f.write(raw)
    print(len(raw),sha(raw))
