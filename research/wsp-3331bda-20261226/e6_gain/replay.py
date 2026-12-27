"""Restore original serialized values after each trial and execute each reachable state."""
from gain import *
from columns import costs
import copy,time,math
def propose(f,q,b):
    obj=copy.deepcopy(f.parent)
    n=obj['network']
    for j,row in enumerate(list(np.reshape(q,(3,49)))+[None]):
        if j==3:
            n['w2'][j]=b['network']['w2'][j].copy()
            n['b2'][j]=b['network']['b2'][j]
            continue
        for i,x in enumerate(row):
            if x==0:continue
            if i==48:n['b2'][j]+=float(x)
            else:n['w2'][j][i]+=float(x)
    return obj
def exact(f,obj):
    w=head(obj)
    assert w[3]==head(f.b)[3]
    assert f.e.norm2(f.parent,obj)<=1
    diff=[a-b for row,old in zip(w[:3],f.W[:3]) for a,b in zip(row,old)]
    existing=sum(f.D[:3],[])
    n=sum(d!=0 for d in diff)
    outside=sum(d!=0 and e==0 for d,e in zip(diff,existing))
    low=F(1000);allmin=F(1000)
    for i,k in enumerate(f.keys):
        t=f.targets[k]
        x,d=f.terms[i]
        lo,hi=enclosure(x[3]+d[3])
        g=[F(0)]+[sum(a*b for a,b in zip(h,f.h[i])) for h in w[:3]]
        l=g+[-hi,lo];u=g+[-lo,hi]
        for c in f.bank[k]['legal']:
            if c==t:continue
            gap=l[t]-u[c]
            allmin=min(allmin,gap)
            if t in (1,2,3) or c in (1,2,3):low=min(low,gap)
    assert allmin>0
    return dict(actual_q=n,new_q=outside,strict_lower_binary_floor_40=math.floor(allmin*2**40),
                strict_q_lower_binary_floor_40=math.floor(low*2**40))
def run(w,models):
    f=w.f;e=f.e
    output={}
    refs={}
    immutable=pack(f.parent)
    for k,o in models.items():
        start=time.process_time_ns()
        raw=pack(o)
        before=bytearray(immutable)
        try:
            before[:]=raw
            child=json.loads(before)
            assert pack(child)==raw
            actor=w.Policy(child)
            metrics={}
            actions={}
            original_support={}
            visited=set()
            pool=defaultdict(F)
            count=Counter()
            reg=Counter()
            margins=[]
            old=[];fresh=[]
            losses=[]
            for number in range(128):
                a=f'{number:04d}'
                graph,obs,pre=w.entries[a]
                action=e.DynamicActions('arm',actor,obs['public'],obs['states'],obs['masks'],
                                        w.legal,w.argmax,count)
                pmf,reach=f.verify.forward(graph,action,count)
                assert set(action.cache)==reach
                metrics[a]=pmf
                if k in f.refs:assert pmf==e.decode_pmf(f.refs[k][a]['candidate'])
                if k=='E6':assert pmf==e.decode_pmf(f.refs['Q46'][a]['parent'])
                if k!='E6':
                    gain=e.improvement(f.verify.metrics(refs['E6'][a]),f.verify.metrics(pmf))
                    for name,delta in gain.items():reg[name]+=int(delta<0)
                    losses.append(gain['J'])
                for x,m in pmf.items():pool[x]+=m/128
                for j in reach:
                    key=f'{a}:physical:{j}'
                    pred,act=action.prediction(j)
                    if k=='E6':
                        assert tuple(map(F,pred['q']))==f.bank[key]['scores'] and pre[j]==act
                        original_support[key]=(pred['mass'],pred['bank'])
                    elif key in physical:
                        assert (pred['mass'],pred['bank'])==physical[key]
                    if key in f.bank:
                        margins.append(min(pred['q'][act]-pred['q'][c] for c in f.bank[key]['legal'] if c!=act))
                    actions[key]=act
                    visited.add(key)
            if k=='E6':
                physical=original_support
                assert visited==set(f.keys)
            expect={key:f.targets[key] for key in w.retain}
            mismatches=sum(v!=actions.get(key) for key,v in expect.items())+len(visited-w.retain)
            refs[k]=metrics
            g=e.improvement(f.verify.metrics(dict(w.orig)),f.verify.metrics(dict(pool)))
            count_norm=e.norm2(f.parent,child)
            output[k]=dict(canonical=sha(raw),changed=e.changed_words(f.parent,child),
                 l2=math.sqrt(float(count_norm)),in_budget=count_norm<=1,
                 calls=count['complete_Actor_calls'],policy_mismatch=mismatches,
                 changed_reached=sum(key in f.bank and v!=f.bank[key]['original'] for key,v in actions.items()),
                 new=len(visited-set(f.keys)),removed=len(set(f.keys)-visited),min_old_margin=min(margins),
                 differs_goal=sum(v!=w.ideal[a] for a,v in metrics.items()),
                 pmf=sha(pack([f.verify.encode(m) for m in metrics.values()])),
                 vs_E6=e.display_dict(g),vs_E6_exact=e.exact_dict(g),regressions=dict(reg),
                 worst_world_J=float(min(losses,default=0)),cpu_ms=(time.process_time_ns()-start)/1e6)
        finally:
            before[:]=immutable
            assert bytes(before)==pack(f.parent)==immutable
        output[k]['restored']=True
        info=output[k]
        print(k,info['changed'],info['calls'],info['policy_mismatch'],info['vs_E6'],flush=True)
    return output
def main(b,root):
    f=Frozen(b);w=WorldBank(f)
    q=np.asarray(f.D[:3],float)
    combo=copy.deepcopy(f.q)
    combo['network']['w2'][3]=f.b['network']['w2'][3].copy()
    combo['network']['b2'][3]=f.b['network']['b2'][3]
    assert sha(pack(combo))==f.e.COMBO_CANONICAL
    with np.load(root/'sol.npz',allow_pickle=False) as data:
        candidate=propose(f,data['w'],f.b)
    test=exact(f,candidate)
    print(test,flush=True)
    models=dict(E6=f.parent,Q46=f.q,B17=f.b,sum=combo,sparse=candidate)
    ans=run(w,models)
    out=dict(support=w.info,arms=ans,proof=test,unseen_worlds=0,adopted=False,
        inputs={p:sha(Path(p+'.py').read_bytes()) for p in ('replay','paths','frozen','gain','scan','columns','search')},
        source=sha((root/'sol.npz').read_bytes()))
    assert test['new_q']==4 and ans['sparse']['policy_mismatch']==ans['sparse']['differs_goal']==0
    assert ans['sparse']['in_budget'] and all(v>=0 for v in ans['sparse']['vs_E6'].values())
    print(dump(Path('replay.json'),out))
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))
