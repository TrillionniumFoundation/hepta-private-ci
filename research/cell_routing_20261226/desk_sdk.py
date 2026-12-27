"""Deliver typed arguments and fresh observations with offline, serial Agents SDK calls."""
from hashlib import sha256
import asyncio
import json
from pathlib import Path
import sys

from desk_panel import ACTION,LOOKUP,PANELS,VISIBLE,attempt,body,digest,episodes,require,stamp
from open_teacher import import_fixture

INITIAL = 43


def advance(cursor,action):
    require(type(cursor) is int and 0<cursor<=997 and type(action) is int and 0<=action<4,"receipt")
    return (cursor*29+41*action+7)%997+1,1+(cursor+23*action)%101


def packet(index,cursor,value):
    return dict(card=VISIBLE[index] if index is not None else None,cursor=cursor,value=value)


def history(rows):
    return [json.loads(r["output"]) for r in rows
            if isinstance(r,dict) and r.get("type")=="function_call_output"]


def actor(f,predict,first):
    class Desk(f.Script):
        def __init__(self):
            super().__init__(())
            self.actions = []
            self.seen = []
            self.ended = False
            self.outputs = []

        async def get_response(self,system_instructions,input,*args,**kwargs):
            require(not self.ended and self.index<7,"finished")
            self.outputs = [] if isinstance(input,str) else history(input)
            require(len(self.outputs)==self.index,"observation history")
            if self.index==0:
                raw = input if isinstance(input,str) else input[0]["content"]
                require(json.loads(raw)==json.loads(first),"first observation")
                view = json.loads(raw)
            else:
                view = self.outputs[-1]
            if view["card"] is None:
                result = f.reply(-1)
                self.ended = True
            else:
                visible = tuple(view["card"])
                require(visible in LOOKUP,"unknown observation")
                self.seen.append(LOOKUP[visible])
                a = predict(visible)
                require(type(a) is int and 0<=a<5,"policy result")
                self.actions.append(a)
                if a==4:
                    self.ended = True
                    result = f.reply(sum(t["value"] for t in self.outputs))
                else:
                    self.index += 1
                    result = f.ResponseFunctionToolCall(type="function_call",call_id=f"turn{self.index}",
                            name=f.TOOLS[a],arguments=json.dumps(dict(cursor=view["cursor"])))
            return f.ModelResponse(output=[result],usage=f.Usage(),response_id=None)
    return Desk()


def world(f,path):
    class Room:
        def __init__(self):
            self.trace = []
            self.cursor = INITIAL
            self.halted = False
            self.tools = [self.instrument(i,name) for i,name in enumerate(f.TOOLS)]

        def instrument(self,action,name):
            @f.function_tool(name_override=name,failure_error_function=None)
            async def read(cursor:int)->str:
                """Read a public simulated record for the current cursor."""
                require(not self.halted and type(cursor) is int and cursor==self.cursor,"cursor reuse")
                i = len(self.trace)
                expected = ACTION[path[i]]
                self.cursor,value = advance(cursor,action)
                self.halted = expected!=action
                index = None if self.halted else path[i+1]
                obj = packet(index,self.cursor,value)
                self.trace.append([action,cursor,self.cursor,value,index])
                return json.dumps(obj,ensure_ascii=False)
            return read
    return Room()


def replay(path,actions):
    # Recompute the transitions from a transcript. No runner accesses this function.
    token,marks,total = INITIAL,[],0
    for i,a in enumerate(actions):
        require(i<len(path) and type(a) is int and 0<=a<5,"action")
        correct = a==ACTION[path[i]]
        if a==4:
            require(i+1==len(actions),"after stop")
            return marks,correct,total
        nxt = (token*29+41*a+7)%997+1
        value = 1+(token+23*a)%101
        total += value
        marks.append([a,token,nxt,value,path[i+1] if correct else None])
        if not correct:
            require(i+1==len(actions),"after wrong tool")
            return marks,False,-1
        token = nxt
    raise ValueError("missing stop")


async def run(f,path,predict):
    entry = json.dumps(packet(path[0],INITIAL,0),ensure_ascii=False)
    bank = world(f,path)
    model = actor(f,predict,entry)
    answer = await f.Runner.run(f.actor(model,bank),entry,run_config=f.OFFLINE,max_turns=8)
    events,accepted,value = replay(path,model.actions)
    require(not answer.interruptions and model.ended and model.seen==path[:len(model.actions)] and
            bank.trace==events and answer.final_output==str(value),"SDK delivery")
    require(len(model.outputs)==len(events) and
            all(p==json.loads(json.dumps(packet(j,cur,val)))
                for p,(_,_,cur,val,j) in zip(model.outputs,events,strict=True)),"SDK transcript")
    return [model.seen,model.actions,events,accepted,value]


async def probe():
    f = import_fixture()
    n = 0
    for panel in PANELS:
        t = list(episodes(panel))
        for p in (t[0],t[len(t)//2],t[-1]):
            for offset in range(len(p)+1):
                table = dict(zip(p,[ACTION[j] for j in p],strict=True))
                if offset<len(p):
                    j = p[offset]
                    table[j] = (ACTION[j]+1)%5
                ans = await run(f,p,lambda card:table[LOOKUP[card]])
                require(ans[3]==(offset==len(p)),"forced branch")
                n += 1
            require(not (await run(f,p,lambda card:4))[3],"early stop")
    print(stamp(),n,"forced cuts plus nine immediate stops")


if __name__=="__main__":
    asyncio.run(probe())
