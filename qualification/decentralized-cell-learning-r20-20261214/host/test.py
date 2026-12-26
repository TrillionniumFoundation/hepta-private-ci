"""Only the local MCP SDK's in-memory client/server. All records are fabricated."""
from adapter import Sidecar, Attempt
from mcp.shared.memory import create_connected_server_and_client_session
from mcp.server.fastmcp import FastMCP
from pathlib import Path
from collections import Counter
from contextlib import closing
import asyncio, tempfile, sqlite3, json, importlib.metadata

ACTIONS=['square','cube','twice','negative']
SCHEMA={'actions':['wait']+ACTIONS+['unused_'+str(i) for i in range(22)],
        'flags':['kind_'+str(i) for i in range(4)]+['signal_'+str(i) for i in range(57)]}
MARK='local-arguments-never-export-72942'
REPLY='local-contents-never-export-21492'
def flags(kind,noise):
    return ''.join('1' if j in (kind,noise+4) else '0' for j in range(61))

def inspect_store(root):
    counts=[]
    for i in range(4):
        with closing(sqlite3.connect((root/f'home{i}.db').as_uri()+'?mode=ro',uri=True)) as db:
            counts.append(db.execute('select count(*),sum(success),sum(turns) from events').fetchone())
    for p in root.iterdir():
        if p.is_file():
            data=p.read_bytes()
            assert MARK.encode() not in data and REPLY.encode() not in data
    return counts

async def demo(path):
    (path/'schema.json').write_text(json.dumps(SCHEMA))
    server=FastMCP('local-arithmetic',log_level='ERROR')
    calls=Counter()
    entered=asyncio.Event()
    proceed=asyncio.Event()
    def make(i):
        async def tool(x:int,tag:str)->str:
            assert tag==MARK
            calls[ACTIONS[i]]+=1
            if x==991:
                entered.set()
                await proceed.wait()
            return REPLY+str([x*x,x**3,x*2,-x][i])
        return tool
    for i,name in enumerate(ACTIONS):server.tool(name=name)(make(i))
    clients=[(i,100+i,1) for i in range(4)]
    async with create_connected_server_and_client_session(server) as client:
        assert {x.name for x in (await client.list_tools()).tools}==set(ACTIONS)
        def activity(s,who,episode):return Attempt(client,s,who,episode,ACTIONS)
        async def step(h,i,x,noise):
            args={'x':x,'tag':MARK}
            r=await h.call_tool(ACTIONS[i],args,flags=flags(i,noise))
            assert r.content[0].text==REPLY+str([x*x,x**3,2*x,-x][i])
            assert args=={'x':x,'tag':MARK}
        with closing(Sidecar(path,True)) as s:
            try:s.permit(clients[0],user=True,provider=False)
            except PermissionError:pass
            else:raise AssertionError('partial approval')
            h=activity(s,clients[0],100)
            await step(h,0,2,3)
            assert h.finish(True)=='dropped'
            for who in clients:s.permit(who,user=True,provider=True)
            assert s.predict(clients[0],0,0,[flags(0,56)]) is None
            async def teach(k):
                h=activity(s,clients[k%4],k)
                for slot in range(2):
                    await step(h,(k+slot)%4,k+slot,k//4)
                return await asyncio.to_thread(h.finish,True)
            statuses=await asyncio.gather(*(teach(k) for k in range(32)))
            assert statuses==['published']*32
            h=activity(s,clients[2],111)
            await step(h,1,3,8)
            assert h.finish(False)=='dropped'
            for bad in (None,'1'*60):
                h=activity(s,clients[2],112)
                await h.call_tool('cube',{'x':3,'tag':MARK},flags=bad)
                assert h.finish(True)=='dropped'
            h=activity(s,clients[2],113)
            result=await h.call_tool('unsupported',{},flags=flags(3,2))
            assert result.isError and h.finish(True)=='dropped'
            assert inspect_store(path)==[(16,8,16)]*4
            rows=[dict(id=64+i,episode=1 if i==0 else None,flags=flags(i+1,0),action=ACTIONS[i+1])
                  for i in range(2)]
            assert s.publish(clients[1],rows)=='replayed'
            assert s.publish(clients[1],rows[:1])=='conflict'
            assert s.publish(clients[1],rows+[dict(id=66,episode=None,flags=flags(0,0),action='square')])=='conflict'
            probes=[flags(i,j) for j in range(8,57) for i in range(4)]
            expected=ACTIONS*49
            a=s.predict(clients[1],0,1,probes)
            b=s.predict(clients[1],1,2,probes)
            assert a==b and a['actions']==expected and a['count']==64
            # No repeated host call when finishing an already closed episode.
            before=sum(calls.values())
            assert h.finish(True)=='dropped' and sum(calls.values())==before
            # Close consent while the actual SDK operation is waiting for its result.
            h=activity(s,clients[0],119)
            running=asyncio.create_task(step(h,0,991,55))
            await asyncio.wait_for(entered.wait(),10)
            s.retire(clients[0],'provider')
            proceed.set()
            await running
            assert h.finish(True)=='dropped' and not h.pending
            assert not s.allowed(clients[0])
            c=s.predict(clients[1],0,3,probes)
            assert c['count']==48
            assert inspect_store(path)==[(0,None,None)]+[(16,8,16)]*3
            # Stop after durable observation and before the terminal acknowledgement.
            h=activity(s,clients[3],400)
            await step(h,0,4,18)
            saved=s.request
            def partial(subject,op,**kwargs):
                if op=='terminal':raise OSError('test disconnect')
                return saved(subject,op,**kwargs)
            s.request=partial
            assert h.finish(True)=='uncertain'
            s.request=saved
            assert inspect_store(path)[3]==(17,8,16)
            assert s.predict(clients[1],1,20,probes) is None
        with closing(Sidecar(path)) as s:
            assert s.predict(clients[1],0,4,probes) is None
            s.permit(clients[1],user=True,provider=True)
            assert s.predict(clients[1],1,21,probes) is None
            s.permit(clients[3],user=True,provider=True)
            assert s.recover(clients[3])==1 and s.recover(clients[3])==0
            assert inspect_store(path)[3]==(17,9,17)
            fresh=s.predict(clients[1],0,5,probes)
            assert fresh['count']==49 and fresh['model']!=c['model']
        with closing(Sidecar(path)) as s:
            s.permit(clients[1],user=True,provider=True)
            d=s.predict(clients[1],0,6,probes)
            assert fresh==d
            for who in clients[1:]:s.retire(who,'user')
            assert inspect_store(path)==[(0,None,None)]*4
            # Stop the learner before publication, then check the tool result and count.
            who=(0,100,2)
            s.permit(who,user=True,provider=True)
            h=activity(s,who,5)
            s.proc.stdin.close()
            assert s.proc.wait(timeout=30)==0
            t=sum(calls.values())
            await step(h,3,88,40)
            assert h.finish(True)=='uncertain' and sum(calls.values())==t+1
        return dict(version=importlib.metadata.version('mcp'),host_tool_calls=sum(calls.values()),
            training_episodes=len(statuses),rows=a['count'],after_retiring_one=c['count'],
            restart_identical=fresh==d,repaired=1,after_retiring_all=0,held_probes=len(probes),
            correct=sum(x==y for x,y in zip(a['actions'],expected)),before=a['model'],after=c['model'])

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    with tempfile.TemporaryDirectory() as temp:
        print(json.dumps(asyncio.run(demo(Path(temp))),indent=2,sort_keys=True))
