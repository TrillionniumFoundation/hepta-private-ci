"""Local SDK execution with no upstream program imports. Read a generated fixture on stdin."""
import asyncio
from contextlib import ExitStack
from hashlib import sha256
from importlib.metadata import version
from itertools import permutations,product
import json
import os
import socket
import sys
from time import perf_counter_ns
from unittest.mock import patch


def need(ok,s):
    if not ok:
        raise ValueError(s)


def body(o):
    return json.dumps(o,ensure_ascii=True,sort_keys=True,separators=(",",":")).encode()


def H(o):
    return sha256(body(o)).hexdigest()


class Room:
    def __init__(self,path):
        self.path = path
        self.events = []
        self.cursor = 43
        self.done = False

    def observe(self,amount=0):
        view = None if self.done else self.path[len(self.events)][0]
        return json.dumps([view,self.cursor,amount],ensure_ascii=False)

    def apply(self,t,cursor):
        need(not self.done and type(cursor) is int and self.cursor==cursor,"cursor")
        self.done = self.path[len(self.events)][1]!=t
        self.cursor = 1+(7+29*cursor+41*t)%997
        value = 1+(cursor+23*t)%101
        self.events.append([t,cursor,self.cursor,value])
        return self.observe(value)


def cases(words,panel):
    for k in (3,4):
        for order in permutations(range(4),k):
            for start,f in product(range(2),range(6*panel,6*panel+6)):
                path = []
                for j,a in enumerate(order+(4,)):
                    c = (start+j)%2
                    b = (a+1+(f+j)%4)%5
                    x,y = words[f][a],words[f][b]
                    path.append(((c,y,x) if c else (c,x,y),a))
                yield f%6,path


def tools_and_actor():
    from agents import Agent,RunContextWrapper,function_tool
    from agents.items import ModelResponse
    from agents.usage import Usage
    from agents.testing import ScriptedModel,assistant_message
    from openai.types.responses import ResponseFunctionToolCall
    names = ["read_order","show_product","check_account","arithmetic"]

    def make(k):
        @function_tool(name_override=names[k],failure_error_function=None)
        async def read(ctx:RunContextWrapper[Room],cursor:int)->str:
            """Read the next observation of the synthetic desk."""
            return ctx.context.apply(k,cursor)
        return read

    tools = [make(k) for k in range(4)]

    class Student(ScriptedModel):
        def __init__(self,bank,guard):
            super().__init__([],emit_traces=False)
            self.bank = bank
            self.guard = guard
            self.selected = []
            self.observed = []
            self.used = 0
            self.quit = False

        async def get_response(self,system_instructions,input,*args,**kwargs):
            need(not self.quit,"already ended")
            commands = [] if isinstance(input,str) else [
                json.loads(item["output"]) for item in input
                if isinstance(item,dict) and item.get("type")=="function_call_output"]
            need(len(commands)==len(self.selected),"result order")
            if commands:
                view,cursor,_ = commands[-1]
            else:
                view,cursor,_ = json.loads(input if isinstance(input,str) else input[0]["content"])
            if view is None:
                self.quit = True
                out = assistant_message("-1")
            else:
                if commands:
                    self.used |= 1<<self.selected[-1]
                card = tuple(view)
                self.observed.append(card)
                action = self.bank[card]
                if self.guard and self.used&(1<<action):
                    action = 4
                self.selected.append(action)
                if action==4:
                    self.quit = True
                    out = assistant_message(str(sum(v for _,_,v in commands)))
                else:
                    n = len(commands)
                    out = ResponseFunctionToolCall(type="function_call",id=f"item{n}",call_id=f"turn{n}",
                          name=names[action],arguments=json.dumps(dict(cursor=cursor)),status="completed")
            return ModelResponse(output=[out],usage=Usage(),response_id=None)

    def actor(bank,guard):
        model = Student(bank,guard)
        agent = Agent(name="Desk",model=model,tools=tools)
        return model,agent
    return actor


def confirm(path,room,model,answer):
    seen = []
    events = []
    token = 43
    total = 0
    for step,(card,goal) in enumerate(path):
        action = model.selected[step]
        seen.append(card)
        success = action==goal
        if action!=4:
            nxt = (token*29+41*action+7)%997+1
            val = (23*action+token)%101+1
            events.append([action,token,nxt,val])
            token = nxt
            total = total+val if success else -1
        if action==4 or not success:
            break
    need(not answer.interruptions and model.quit and len(model.selected)==len(seen),"termination")
    need(model.observed==seen and room.events==events and answer.final_output==str(total),"sequence")
    return [model.selected,events,total,success]


async def run(d,smoke):
    from agents import Runner,RunConfig,set_trace_processors
    set_trace_processors([])
    config = RunConfig(tracing_disabled=True)
    actor = tools_and_actor()
    results = {}
    words = d["words"]
    keys = [(c,w[x],w[y]) for w in words for c in (0,1) for x,y in permutations(range(5),2)]
    need(len(set(keys))==480,"directory")
    for arm,t in zip(("plain","both"),d["tables"],strict=True):
        model_table = dict(zip(keys,map(int,t),strict=True))
        for panel in (0,1):
            groups = [0]*6
            series = []
            start = perf_counter_ns()
            for i,(g,path) in enumerate(cases(words,panel)):
                if smoke and i not in (0,3,4,5,575):
                    continue
                room = Room(path)
                model,agent = actor(model_table,arm=="both")
                reply = await Runner.run(agent,room.observe(),context=room,run_config=config,max_turns=7)
                record = confirm(path,room,model,reply)
                series.append(record)
                groups[g] += record[-1]
            dt = perf_counter_ns()-start
            results[arm+str(panel)] = dict(count=len(series),wins=sum(groups),groups=groups,ns=dt,
                                           digest=H(series),calls=sum(len(z[1]) for z in series))
    return dict(smoke=smoke,runtime=version("openai-agents"),dependency=version("openai"),
                results=results,input=H(d),payments=False,remote_model=False)


def main():
    need(version("openai-agents")=="0.30.0" and version("openai")=="3.76.1","pinned versions")
    for key in ("DISABLE_TRACING","DONT_LOG_MODEL_DATA","DONT_LOG_TOOL_DATA"):
        need(os.environ.get("OPENAI_AGENTS_"+key)=="1","offline")
    with ExitStack() as stack:
        for obj,key in [(socket,"getaddrinfo"),(socket.socket,"connect"),(socket.socket,"connect_ex"),
                        (socket.socket,"sendto")]:
            mock = stack.enter_context(patch.object(obj,key,side_effect=AssertionError("network")))
            stack.callback(mock.assert_not_called)
        out = asyncio.run(run(json.load(sys.stdin),"--smoke" in sys.argv))
    print(body(out).decode())


if __name__=="__main__":
    main()
