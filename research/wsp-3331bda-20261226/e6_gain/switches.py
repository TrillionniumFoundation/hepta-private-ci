"""Post hoc subtypes at first split, compared to recurrently enforcing continuation order."""
from first_split import *
PRE='e5fba886e10e47f236c582817b7faed719c89ce957064cdf6f9262f1aad52b73'
PAIRS=[(a,b) for a in (1,2,3) for b in (1,2,3) if a!=b]
def intervene(api,p,base,child):
    hist=Counter()
    worlds=set()
    _,pa,_=api.check(p,base)
    _,pb,_=api.check(p,child)
    for key in pa.keys()&pb.keys():
        if pa[key]!=pb[key]:
            i=PAIRS.index((pa[key],pb[key]))
            hist[i]+=1
            worlds.add(i)
    def blend(allow):
        def select(t):
            for j in range(len(t.path)+1):
                prefix=t.path[:j]
                if prefix in pa and prefix in pb and pa[prefix]!=pb[prefix]:
                    return PAIRS.index((pa[prefix],pb[prefix])) in allow
            return True
        tree=tuple(r for r in base if not select(r))+tuple(r for r in child if select(r))
        api.check(p,tree)
        return api.singleton(tree)
    plans={'full':api.singleton(child),'base':api.singleton(base),'hold':blend(())}
    for i in range(6):
        plans['add'+str(i)]=blend((i,)) if i in worlds else plans['hold']
        plans['drop'+str(i)]=blend(worlds-{i}) if i in worlds else plans['full']
    return plans,hist
def guard(api,p,actor):
    # Local causal control. After keeping a parent continuation, consult both heads again.
    actions={}
    stats=Counter()
    def predict(path,state):
        if path not in actions:
            a,b=(api.action(p,state,m.predict(p,state)) for m in (api.BASE,actor))
            assert 1<=a<=5 and 1<=b<=5
            actions[path]=(a,b)
        return actions[path]
    def run(mode):
        leaves=[]
        def visit(path,state):
            a,b=predict(path,state)
            stay=(b<=3 and a<=3) or (mode in ('early','early_safe') and a>=4)
            if mode=='early_safe' and a<=3 and b>=4:
                # Only accept an earlier submission if all counterfactual directions match.
                stay=not agrees(path,state,b)
            v=a if stay else b
            if a!=b and stay:stats[mode]+=1
            if v>=4:leaves.append(api.Trace(path,F(v-4),F(state['charges'])))
            else:
                for e in api.events(p,state,v):
                    visit(path+((v,e),),api.next_state(p,state,v,e))
        def agrees(path,state,b):
            a=predict(path,state)[0]
            if a>=4:return a==b
            return all(agrees(path+((a,e),),api.next_state(p,state,a,e),b) for e in api.events(p,state,a))
        visit((),api.CTX.initial(p))
        tree=tuple(leaves)
        api.check(p,tree)
        return api.singleton(tree)
    return {k:run(k) for k in ('recur','early','early_safe')},stats
def score_panel(panel,table,law,anchor):
    from schedule_scoring import aggregate,worldscores
    rows=[worldscores(p,law,t) for p,t in zip(panel,table,strict=True)]
    output={}
    for name in table[0]:
        r=[o[name] for o in rows]
        met,vec,_=aggregate(r,None)
        j=np.array([local(x) for x in r])
        if name=='full':full=met
        if name=='base':base=met;ref=j
        if name=='hold':hold=met
        output[name]=dict(value=met)
        if name not in ('base','full'):
            output[name].update(vs_parent=delta(met,base),vs_full=delta(met,full),
                negative=int(sum(j<ref-1.e-10)),positive=int(sum(j>ref+1.e-10)))
            if name.startswith('add'):output[name]['vs_hold']=delta(met,hold)
    for k,v in anchor['delta'].items():
        assert abs(delta(full,base)[k]-v)<1e-11
        assert abs(delta(hold,base)[k]-anchor['components']['switch']['undo'][k])<1e-11
        assert abs(sum(output['add'+str(i)]['vs_hold'][k] for i in range(6))-
            delta(full,hold)[k])<1e-10 or k in ('risk','J')
    assert output['early_safe']['negative']==0
    return output
def main(b,root,s,src):
    start=time.process_time()
    prev=json.loads(bind(s/'first_split.json',PRE))
    plan=json.loads(bind(s/'plans.json',PLANS))
    api,w,actors=setup(b,root,s,src)
    res=dict(posthoc=True,adopted=False,prior=PRE,pairs=PAIRS,source=sha(Path(__file__).read_bytes()))
    for name,panel,info in runs(api,w):
        cfg=plan['panels'][name]
        assert all(cfg[k]==v for k,v in info.items())
        raw=bind(s/(name+'.jsonl.gz'),cfg['actions'])
        counts=Counter();worlds=Counter();stats=Counter();table=[];changed=Counter()
        with gzip.GzipFile(fileobj=io.BytesIO(raw),mode='rb') as stream:
            for p,line in zip(panel,stream,strict=True):
                row=json.loads(line)
                base=decode(api,row['E6']);child=decode(api,row['sparse'])
                z,h=intervene(api,p,base,child)
                counts.update(h);worlds.update(h.keys())
                alt,used=guard(api,p,actors['sparse'])
                stats.update(used);z.update(alt)
                for k,t in alt.items():changed[k]+=int(t!=z['base'])
                table.append(z)
        assert sum(counts.values())==prev[name]['sparse']['nodes']['switch']
        r=res[name]=dict(nodes=counts,worlds=worlds,changes=changed,overrides=stats)
        from edits import OWN,context,codec
        from experiment import E6 as archive
        laws=dict(learned=OWN,independent=context.load_independent(codec.decode(archive)['nominal_raw'],31))
        for k,v in laws.items():
            o=score_panel(panel,table,v,prev[name]['sparse'][k])
            r[k]=o
            print(name,k,counts,[(q,round(o[q]['vs_parent']['J'],7),o[q]['negative'])
                for q in ('hold','recur','early','early_safe')],flush=True)
    print(dump(s/'switches.json',res),time.process_time()-start)
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
