"""Experiment-only authority to issue public, read-only MCP requests."""
from contextlib import asynccontextmanager
from datetime import timedelta
from hashlib import sha256
from importlib.metadata import version
import json
import sys

from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client

from flight_env import Judge,minimum
from mcp_binding import TOOLS,ensure
from teachers import HERE

SERVICE="9b3ac1a97143410f8a5b6fd8f30a116ce07a634ea400b9e525ee3b64bed64062"


def validate(result):
    ensure(result.isError is False,"tool failed")
    d=result.structuredContent
    ensure(type(d) is dict and set(d)=={"price"} and
           (d["price"] is None or (type(d["price"]) is int and d["price"]>0)),"result shape")
    ensure(len(result.content)==1 and result.content[0].type=="text" and
           json.loads(result.content[0].text)==d,"inconsistent projection")
    return d["price"]


class Referee:
    def __init__(self,folder):
        self.raw=Judge(folder)
        self.checks=0

    def verify(self,q,index,price):
        self.checks+=1
        return price==self.raw.solve((*q,"economy",1))[index]

    def success(self,q,observations):
        self.checks+=1
        answer=minimum(*observations.values())
        return bool((answer is not None or len(observations)==2) and
                    answer==minimum(*self.raw.solve((*q,"economy",1))))


class LocalClient:
    def __init__(self,session,referee):
        self.session=session
        self.referee=referee
        self.issued=[0,0]

    async def checked(self,q,name,seen,observer=None):
        ensure(name in TOOLS and name not in seen,"public action")
        index=TOOLS.index(name)
        try:
            if observer:
                observer.issued(name)
            args=dict(zip(("origin","destination","date"),q,strict=True))
            self.issued[index]+=1
            result=await self.session.call_tool(name,args,read_timeout_seconds=timedelta(seconds=20))
            value=validate(result)
            ensure(self.referee.verify(q,index,value),"reference mismatch")
            seen[name]=value
            return None if observer is None else observer.completed(verified=True)
        except BaseException:
            if observer:
                observer.abort()
            raise


@asynccontextmanager
async def service(folder,work,report):
    script=HERE/"mcp_quotes.py"
    ensure(sha256(script.read_bytes()).hexdigest()==SERVICE and version("mcp")=="1.29.0","tool version")
    log=work/"closed.json"
    process=StdioServerParameters(command=sys.executable,
        args=["-B",str(script),str(folder.resolve()),str(log.resolve())],
        env={"OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1"})
    async with stdio_client(process) as (incoming,outgoing):
        async with ClientSession(incoming,outgoing) as session:
            init=await session.initialize()
            ensure(init.protocolVersion=="2025-11-25" and init.serverInfo.name=="public-fares","version")
            catalog=await session.list_tools()
            ensure(catalog.nextCursor is None and sorted(t.name for t in catalog.tools)==sorted(TOOLS),
                   "registered inventory")
            for tool in catalog.tools:
                a=tool.annotations
                ensure(a and a.readOnlyHint is True and a.destructiveHint is False and
                       a.openWorldHint is False and a.idempotentHint is True and
                       set(tool.inputSchema["required"])=={"origin","destination","date"},"profile")
            client=LocalClient(session,Referee(folder))
            yield client
    state=json.loads(log.read_bytes())
    ensure(state=={"method_calls":client.issued,"unchanged":True},"owner exit record")
    report.update(sdk=version("mcp"),protocol=init.protocolVersion,verified=client.referee.checks,
                  tool_source=SERVICE,received=state)


async def teacher(client,q,actions,observer,ledger):
    seen={}
    try:
        hint=observer.begin()
        for name in actions:
            ledger["labels"]+=1
            ledger["advice"]+=int(hint is not None)
            ledger["matched"]+=int(hint==name)
            hint=await client.checked(q,name,seen,observer)
        ledger["closing_prompts"]+=int(hint=="reply")
        success=client.referee.success(q,seen)
        status=observer.finish(terminal_ok=success)
        ledger[status]+=1
        ledger["success"]+=int(success)
        ledger["episodes"]+=1
        ledger["events"]+=2+2*len(seen)
        return status
    except BaseException:
        observer.abort()
        raise


async def execute(client,q,policy,ledger,observer=None):
    ensure(policy in ("always","empty","student") and (observer is not None)==(policy=="student"),
           "simulation authority")
    seen={}
    try:
        hint=observer.begin() if observer else None
        first=hint if hint in TOOLS else TOOLS[0]
        other=TOOLS[1-TOOLS.index(first)]
        ledger["first_adopted"]+=int(hint in TOOLS)
        ledger["first_direct"]+=int(first==TOOLS[0])
        reaction=await client.checked(q,first,seen,observer)
        need=seen[first] is None
        request_more=policy=="always" or reaction==other or need
        if observer:
            ledger["second_selected"]+=int(reaction==other)
            ledger["forced"]+=int(need and reaction!=other)
            ledger["selected_stop"]+=int(not need and reaction=="reply")
            ledger["default_stop"]+=int(not need and reaction not in (other,"reply"))
        if request_more:
            await client.checked(q,other,seen,observer)
        success=client.referee.success(q,seen)
        if observer:
            ensure(observer.finish(terminal_ok=success)=="observed","shadow only")
        ledger["n"]+=1
        ledger["ok"]+=int(success)
        ledger["queries"]+=len(seen)
        ledger["fifths"]+=5*int(success)-len(seen)
        return tuple(seen),success
    except BaseException:
        if observer:
            observer.abort()
        raise
