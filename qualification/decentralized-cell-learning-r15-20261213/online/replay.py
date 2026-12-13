"""Feed isolated retail decisions through the public host hook before ingesting each user."""
from collections import defaultdict
from contextlib import closing
import hashlib,importlib.util,json,sys,tempfile
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'retail'))
from factor import toolkit,owner,pending,cues,SOURCES,REASONS,logs,writes,simulator,COLS,score,np,text
from student import features
spec=importlib.util.spec_from_file_location('hook_module',D.parent/'bridge/demo.py')
bridge=importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)
from node import digest
LABELS=['wait','no_longer_needed','ordered_by_mistake']+['reserved_'+str(i) for i in range(3,27)]
WORDS=['literal','all','conditional','explicit','mistake','simple','address','mention','partial',
       'single','specific','except','pending','return','exchange','refund','instead','payment']
def encode(t,orders):
    x=features(text(t),orders)
    data=[]
    for k,a in zip(orders,x,strict=True):
        yes,b=cues(t,orders[k],orders)
        z=np.r_[int(yes),b[1:],a[:37],b[1:7]*int(yes)]
        assert len(z)==61 and set(z)<={0,1}
        data.append(''.join(str(int(q)) for q in z))
    return data

def matrix(rows):
    mat=np.array([[int(b) for b in a]+[1] for a,y in rows],dtype=np.int64).reshape(-1,62)
    targets=np.eye(27,dtype=np.int64)[[y for _,y in rows]]
    return mat.T@np.c_[mat,targets]

def predict(stats,x):
    if stats[61,61]==0:
        return [None]*len(x),None
    L=np.linalg.solve(stats[:,:62]+4*np.eye(62),stats[:,62:]).T
    scale=1<<24
    while np.linalg.norm(L,ord=np.inf)*scale+64>8*(1<<24):
        scale//=2
    w=(np.sign(L)*np.floor(np.abs(L)*scale+.5)).astype('i8')
    probe=np.array([[int(b) for b in a]+[1] for a in x],dtype='i8')
    action=[LABELS[i] for i in np.argmax(probe@w.T,axis=1)]
    return action,digest(w)

def summarize(db,tasks,Tool,samples,hosts,events,group_order,output):
    outcome={}
    seen=defaultdict(dict)
    for i,t in enumerate(tasks):
        user=owner(db,t)
        orders=pending(db,user)
        q=encode(t,orders)
        choices={}
        for name,actions in samples.items():
            choices[name]=[LABELS.index(a) if a is not None else 0 for a in actions.get(i,[])]
        choices['keep']=[0]*len(q)
        choices['literal']=[v if z[0]=='1' else 0 for v,z in zip(choices['host'],q)]
        choices['reason']=[v if z[3:5]!='00' else 0 for v,z in zip(choices['literal'],q)]
        choices['keyword']=[(2 if z[4]=='1' else 1) if z[0]=='1' else 0 for z in q]
        choices['keyword_reason']=[v if z[3:5]!='00' else 0 for v,z in zip(choices['keyword'],q)]
        gold=writes(t)
        target=simulator(db,Tool,user,gold)
        for name,decision in choices.items():
            assert len(decision)==len(orders) and set(decision)<={0,1,2}
            calls=[(k,REASONS[v-1]) for k,v in zip(orders,decision) if v]
            if tuple(calls) not in seen[i]:
                seen[i][tuple(calls)]=simulator(db,Tool,user,calls)==target
            correct=seen[i][tuple(calls)]
            assert correct==(dict(calls)==dict(gold))
            outcome.setdefault(name,[]).append(score(gold,calls,correct))
    if output is not None:
        # One group per account with pending orders, in actual prequential order.
        output.append([dict(n=len(ids),**{k:[sum(outcome[k][i][j] for i in ids) for j in (0,2)]
                     for k in ('host','keep','reason','keyword_reason')}) for ids in group_order])
    return dict(n=events,model=hosts,totals={k:np.sum(v,axis=0).tolist() for k,v in outcome.items()},
                paired={k:[sum(int(a[0]-b[0]==x) for a,b in zip(outcome['host'],v,strict=True))
                           for x in (1,0,-1)] for k,v in outcome.items()})

def study(base,output=None):
    db,tasks,Tool=toolkit(base)
    traces,_=logs(base,tasks)
    by_user=defaultdict(list)
    orders={}
    flags={}
    for i,t in enumerate(tasks):
        u=owner(db,t)
        by_user[u].append(i)
        orders[i]=pending(db,u)
        flags[i]=encode(t,orders[i])
    assert len(set(map(text,tasks)))==len(tasks)==114
    valid={i:r for i,r in enumerate(by_user.values()) if any(flags[k] for k in r)}
    schema=dict(actions=LABELS,flags=WORDS+['cue_'+str(i) for i in range(37)]+['pair_'+str(i) for i in range(6)])
    results=[]
    for seed in range(8):
        history={}
        stored={}
        stats={k:np.zeros((62,89),dtype='i8') for k in ['host','success','reference',*SOURCES]}
        answers={k:{} for k in stats}
        key=lambda u:hashlib.sha256(f'retail/order/{seed}/{u}'.encode()).digest()
        order=sorted(valid,key=key)
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)
            (path/'schema.json').write_text(json.dumps(schema))
            with closing(bridge.Hook(path)) as host:
                for j,u in enumerate(order):
                    for s in range(4):
                        for actor in ['user','provider']:
                            host.submit(s,u,'grant',role=actor)
                    ids=valid[u]
                    probes=[v for i in ids for v in flags[i]]
                    got=host.submit(0,u,'predict',ok=bool(j),reader=j%2,request=j,flags=probes)
                    if not j:
                        # The bridge rejects an empty head. Keep all orders unchanged.
                        assert got is None
                        got=dict(count=0,model=None,actions=[None]*len(probes))
                    assert got['count']==stats['host'][61,61]
                    for label,total in stats.items():
                        y,h=predict(total,probes)
                        if label=='host':
                            assert y==got['actions'] and h==got['model']
                            y=got['actions']
                        pos=0
                        for i in ids:
                            answers[label][i]=y[pos:pos+len(flags[i])]
                            pos+=len(flags[i])
                        assert pos==len(y)
                    batch=defaultdict(list)
                    for s,name in enumerate(SOURCES):
                        feedback=[]
                        incoming=[]
                        for i in ids:
                            if not flags[i]:continue
                            target=dict(writes(tasks[i]))
                            if s==0:
                                batch['reference'].extend((v,1+REASONS.index(target[k]) if k in target else 0)
                                            for k,v in zip(orders[i],flags[i],strict=True))
                            for t,(reward,calls) in enumerate(traces[tasks[i]['id'],name]):
                                assert reward in (0.,1.)
                                action={k:1+REASONS.index(r) for k,r in calls if r in REASONS}
                                episode=4*i+t
                                anchor=16*episode
                                feedback.append(dict(anchor=anchor,turns=1,success=int(reward)))
                                for idx,(k,v) in enumerate(zip(orders[i],flags[i],strict=True)):
                                    act=action.get(k,0)
                                    incoming.append(dict(id=anchor+idx,action=LABELS[act],flags=v,
                                                         episode=episode if not idx else None))
                                    batch[name].append((v,act))
                                    batch['host'].append((v,act))
                                    if reward:batch['success'].append((v,act))
                        assert host.submit(s,u,'observe',events=incoming)==len(incoming)
                        assert host.submit(s,u,'terminal',outcomes=feedback)==len(feedback)
                    for k in stats:
                        stats[k]+=matrix(batch[k])
                    stored[u]=batch['host']
                n=int(stats['host'][61,61])
                assert n==153*16
                for label,omit in [('all',None),('after',order[0])]:
                    if omit is not None:
                        for s in range(4):
                            assert host.submit(s,omit,'retire',role='user')[2]
                    remain=[row for a,v in stored.items() if a!=omit for row in v]
                    y,h=predict(matrix(remain),probes)
                    for slot in (0,1):
                        result=host.submit(0,order[-1],'predict',reader=slot,request=100+int(omit is not None),flags=probes)
                        assert result['count']==len(remain) and result['model']==h and result['actions']==y
                    history[label]=[len(remain),h,sum(a[0] for a in result['terminals'])]
        results.append(summarize(db,tasks,Tool,answers,history,n,[valid[u] for u in order],output))
        print(seed,results[-1]['totals']['host'],file=sys.stderr,flush=True)
    assert len({a['model']['all'][1] for a in results})==1
    return dict(columns=COLS,active_accounts=len(valid),orders=153,source_episodes=95*16,
                runs=results,mean={k:np.mean([a['totals'][k] for a in results],axis=0).tolist() for k in results[0]['totals']})
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    groups=[] if len(sys.argv)>2 else None
    result=study(sys.argv[1],groups)
    if groups is not None:
        Path(sys.argv[2]).write_text(json.dumps(groups,separators=(',',':'))+'\n')
    print(json.dumps(result,indent=2,sort_keys=True))
