"""Local MCP transport around pinned public device tools. No provider access."""
from adapter import Sidecar,Attempt,HERE
import sys,asyncio,tempfile,json
from contextlib import closing
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(HERE.parent/'telecom'))
import run
from world import Suite,ACTIONS,act,observe
from repair import features,reduce_train,records
from mcp.shared.memory import create_connected_server_and_client_session
from mcp.server.fastmcp import FastMCP

DONE='episode_completed'
TOOLS=list(ACTIONS)+[DONE]
SCHEMA={'actions':['wait']+TOOLS+['unused_'+str(i) for i in range(11)],
        'flags':[p+str(i) for p,n in [('visible_',21),('applied_',14),('previous_',14),('reserved_',12)]
                 for i in range(n)]}

def signal(obs,actions):
    v=list(obs.values())+[k in actions for k in ACTIONS]+[actions[-1:]==[k] for k in ACTIONS]+[False]*12
    return ''.join(str(int(x)) for x in v)

async def exercise(s,root,repo=None):
    (root/'schema.json').write_text(json.dumps(SCHEMA))
    clean,checks=reduce_train(s,records(s))
    assert len(clean)==47
    server=FastMCP('local-device-tools',log_level='ERROR')
    tally=Counter()
    def bind(name):
        async def apply()->str:
            if name!=DONE:act(w,name)
            tally[name]+=1
            return 'completed'
        return apply
    for name in TOOLS:server.tool(name=name)(bind(name))
    users=[(i,25+i,1) for i in range(4)]
    async with create_connected_server_and_client_session(server) as client:
        assert {a.name for a in (await client.list_tools()).tools}==set(TOOLS)
        with closing(Sidecar(root,True)) as bus:
            for u in users:bus.permit(u,user=True,provider=True)
            if repo is not None:
                import merge
                assert merge.support(bus,users[0])[0]==0
                for group in ([],users[:1]*2,users):
                    try:merge.obtain(bus,group,[])
                    except ValueError:pass
                    else:raise AssertionError('empty or duplicate committee')
            count=0
            for i,y in sorted(clean.items()):
                key=s.groups['train'][i]
                goal=s.goal(key)
                w=s.reset(key)
                lesson=Attempt(client,bus,users[i%4],i,TOOLS)
                history=[]
                for action in [a for a,b in zip(ACTIONS,y) if b]+[DONE]:
                    flags=signal(features(goal,observe(w)),history)
                    response=await lesson.call_tool(action,{},flags=flags)
                    assert response.isError is False
                    history.append(action)
                assert s.score(w,key)
                assert lesson.finish(True)=='published'
                count+=len(history)
            assert count==sum(tally.values())
            total={'training':dict(records=count,tasks=len(clean),preparation=checks)}
            serial=0
            models=set()
            for method in ['refresh','initial','single']:
                z=Counter()
                for key in s.groups['test']:
                    goal=s.goal(key)
                    w=s.reset(key)
                    actions=[]
                    for j in range(1 if method=='single' else 12):
                        if not j or method=='refresh':
                            obs=features(goal,observe(w))
                            z['reads']+=13
                        serial+=1
                        proposal=bus.predict(users[1],serial%2,serial,[signal(obs,actions)])
                        models.add(proposal['model'])
                        assert proposal['count']==count and sum(p[0] for p in proposal['terminals'])==47
                        name=proposal['actions'][0]
                        if name==DONE:
                            z['done']+=1
                            break
                        if name not in ACTIONS or name in actions:
                            z['stopped_by_host']+=1
                            break
                        assert not (await client.call_tool(name,{})).isError
                        actions.append(name)
                    success=s.score(w,key)
                    ref=run.reference(s,key)
                    extra=len(set(actions)-set(ref))
                    z.update(tasks=1,success=int(success),clean=int(success and not extra),
                             exact=int(set(actions)==set(ref) and success),extra=extra,writes=len(actions))
                total[method]=z
            assert len(models)==1
            total['model']=next(iter(models))
            total['proposals']=serial
            total['mcp_invocations']=sum(tally.values())
            assert sum(tally.values())==count+sum(total[k]['writes'] for k in ['refresh','initial','single'])
            if repo is not None:
                import merge
                def reset(key):
                    nonlocal w
                    w=s.reset(key)
                    return w
                summary=await merge.evaluate(bus,users,s,client,repo,reset)
                assert sum(tally.values())-total['mcp_invocations']==sum(summary[k]['writes'] for k in ('initial_set','staged_set'))
                assert total==json.loads((HERE/'device.json').read_bytes())
                return summary
    return total

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(asyncio.run(exercise(Suite(sys.argv[1]),Path(tmp),*sys.argv[2:])),indent=2,sort_keys=True))
