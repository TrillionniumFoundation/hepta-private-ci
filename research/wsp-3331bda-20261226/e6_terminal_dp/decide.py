"""Only the public law and precommitted models are used to produce action trees."""
from exact import *
from shared import first,target,check,survey,try_bias,present
from route import Registry,physical,link
NATIVE=Path(os.environ.get('STOP_HEAD',HERE.parent/'stop_head'))
sys.path.insert(0,str(NATIVE))
from stop_head import Engine
HIA='4754b98adcabc306c818c259609dca4e1b31d942c49a322bf0a8db1d6cb550bd'
FIXED='098ab43462b4ab9329d86a1c52fe7ca17e7b348003760801a466d551cc88c87f'
assert digest(HERE/'design.json')==FIXED
fit=json.loads((HERE/'design.json').read_bytes())
assert fit['source']==digest(HERE/'exact.py') and fit['protocol']==digest(HERE/'PROTOCOL.zh.md')
ETA,MANDATED=[r['eta'] for r in fit['arms']]
ARMS=('base','greedy','stop','submit','direction','actor_offset','posterior_offset',
      'aligned','mandatory','zero','one','native')

def nearer(n,d):
    a,b=divmod(n,d)
    return a+int(2*b>d or (2*b==d and a%2==1))

def audithead(g,sel,engine,counter):
    batch=[]
    for (h,c,p,options),(act,anchor,vals) in zip(g,sel,strict=True):
        word=100*S**h
        mask=sum(1<<k for k in vals)
        q=tuple(nearer(vals.get(k,anchor)-anchor,word) for k in (1,2,3))
        batch.append((p,c,q,mask))
        for k in range(1,4):
            if k in vals:assert 2*abs(word*q[k-1]-(vals[k]-anchor))<=word
    results=engine.batch(ETA,batch)
    for row,t,(h,c,p,options) in zip(results,sel,g,strict=True):
        act,anchor,vals=t
        word=100*S**h
        for k in (0,4,5):
            assert row['scores'][k]*word==vals[k]-anchor
        if row['robust']:assert row['action']==act
        counter['states']+=1
        counter['strict_box']+=int(row['robust'])
        counter['different']+=int(row['action']!=act)
        counter['stop_exact']+=int(act==0)
        counter['zero_gap']+=int(row['gap']==0)
    return results

def trace(g,records,choices,engine_stats=None):
    leaves=[]
    def walk(i,path):
        s=records[i]
        a=choices[i]
        assert s['tick']==len(path)
        if engine_stats is not None:
            result,counter,exact_actions=engine_stats
            counter['visited']+=1
            counter['visited_strict_box']+=int(result[i]['robust'])
            counter['visited_different']+=int(exact_actions[i]!=a)
        if a in (0,4,5):
            leaves.append((path,a,float(s['charges'])))
            return
        edges=dict(g[i][3])[a]
        for ev,(k,w) in zip(((-2,) if len(edges)==1 else (-1,0,1)),edges,strict=True):
            walk(k,path+((a,ev),))
    walk(len(g)-1,())
    return tuple(leaves)

def convert(tree):
    return tuple((x.path,int(x.q)+4,float(x.fee)) for x in tree)

def replay(public,leaves):
    # A valid tree includes every physically representable event exactly once.
    endpoints={k:(a,c) for k,a,c in leaves}
    assert len(leaves)==len(endpoints)
    actions={}
    for k,a,c in leaves:
        assert a in (0,4,5)
        for i,(m,event) in enumerate(k):assert actions.setdefault(k[:i],m)==m
    def walk(s,k):
        if k in endpoints:
            a,c=endpoints.pop(k)
            assert k not in actions and CTX.legal(public,s)[a] and s['charges']==c
        else:
            m=actions.pop(k)
            assert m in (1,2,3) and CTX.legal(public,s)[m]
            for event in events(public,s,m):walk(next_state(public,s,m,event),k+((m,event),))
    walk(CTX.initial(public),())
    assert not endpoints and not actions

def base_targets(p,bank,counter):
    nodes=first(p)
    labels=target(nodes,())
    assert present(p)==labels
    proposals=try_bias(bank.offsets['greedy'],*survey(p,nodes))
    chosen=labels
    for d,z,cut in sorted(proposals,key=lambda r:-r[1]):
        wanted=target(nodes,cut)
        if physical(p,bank.actors[d],wanted) is not None and link(labels,wanted) is not None:
            chosen=wanted
            counter['greedy_hits']+=1
            break
    out={'base':convert(labels),'greedy':convert(chosen),'stop':(((),0,0.),)}
    oracle=CTX.Oracle(p,OWN,MODEL['confusion'])
    side=lambda a:4+int(a>S//2)
    def decision(a,c):
        v=ends(a,round(F(c)*S),ETA)
        return (0,4,5)[v.index(max(v))]
    out['submit']=(((),side(round(F(oracle.posterior(nodes[()][0]))*S)),0.),)
    for name in ('direction','actor_offset','posterior_offset'):
        tmp=[]
        for h,act,c in out['base']:
            s,pred=nodes[h][:2]
            a=round(F(pred['belief'] if name=='actor_offset' else oracle.posterior(s))*S)
            tmp.append((h,side(a) if name=='direction' else decision(a,c),c))
        out[name]=tuple(tmp)
    return out

def plan(p,bank,engine,counter):
    out=base_targets(p,bank,counter)
    g,rec=graph(p,True)
    memo={}
    for name,e,allow in [('aligned',ETA,True),('mandatory',MANDATED,False),('zero',0,True),('one',S,True)]:
        if (e,allow) not in memo:
            value,sel=best(g,e,allow,True)
            actions=[z[0] for z in sel]
            memo[e,allow]=trace(g,rec,actions)
            if name=='aligned':
                r=audithead(g,sel,engine,counter)
                out['native']=trace(g,rec,[d['action'] for d in r],(r,counter,actions))
        out[name]=memo[e,allow]
    counter['tree_changes']+=int(out['aligned']!=out['native'])
    assert set(out)==set(ARMS)
    for t in set(out.values()):replay(p,t)
    return out

def panel(dev,write=False):
    engine=Engine(NATIVE,expected_binary=HIA,check_cells=dev)
    bank=Registry(load('bank.json'))
    t0=time.process_time()
    scores={}
    info={}
    for name,batch in sample(DEV if dev else TESTING,2 if dev else 512).items():
        cnt=Counter()
        plans=[plan(p,bank,engine,cnt) for p in batch]
        b=raw(plans)
        info[name]=dict(public=tag(batch),n=len(batch),digest=sha(b),counts=cnt,size=len(b))
        print(name,info[name],flush=True)
        if write:
            with (HERE/('panel_'+name+'.json')).open('xb') as f:f.write(b)
        scores[name]=batch,plans
    bank.verify(load('bank.json'))
    result=dict(details=info,arms=ARMS,design=FIXED,binary=HIA,code=digest(HERE/'decide.py'),
                bank=digest(HERE.parent/'e6_static_guard'/'bank.json'),dev=dev)
    print('CPU',time.process_time()-t0)
    if write:save('sealed.json',result)
    return scores,result

if __name__=='__main__':
    assert sys.argv[1:] in (['dev'],['seal'],['check'])
    _,report=panel(sys.argv[1]=='dev',sys.argv[1]=='seal')
    if sys.argv[1]=='check':assert (HERE/'sealed.json').read_bytes()==raw(report)
