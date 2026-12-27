"""Isolated two-turn dispatch. Only the request and the actual returned menu reach the policy."""
import asyncio
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

from massive_capture import PANEL,TEXT
from massive_cell import (MODES,PRIMARY,SOURCES,demonstrations,features,infer,name,train)
from massive_data import KEYS,TOTAL,checked,dataset
from massive_panel import body,digest,require


def environment(f,groups):
    class Menu:
        def __init__(self):
            self.history = []
            @f.function_tool(name_override="service_intents",failure_error_function=None)
            async def options(service:int)->str:
                """List intent codes in the selected public service."""
                require(type(service) is int and 0<=service<len(groups) and not self.history,"one call")
                packet = dict(service=service,menu=groups[service])
                self.history.append(packet)
                return json.dumps(packet)
            self.tools = [options]
    return Menu()


def adapter(f,policy):
    class Assistant(f.Script):
        def __init__(self):
            super().__init__(())
            self.request = None
            self.service = None
            self.intent = None

        async def get_response(self,system_instructions,input,*args,**kwargs):
            require(self.index<2,"finished")
            if self.index==0:
                text = input if isinstance(input,str) else input[0]["content"]
                require(isinstance(text,str) and text.strip(),"request")
                self.request = text
                self.service = policy(text,None)
                require(type(self.service) is int,"domain")
                result = f.ResponseFunctionToolCall(type="function_call",call_id="route",
                         name="service_intents",arguments=json.dumps({"service":self.service}))
            else:
                rows = [v for v in input if isinstance(v,dict) and v.get("type")=="function_call_output"]
                require(len(rows)==1 and rows[0]["call_id"]=="route","history")
                observed = json.loads(rows[0]["output"])
                require(observed["service"]==self.service,"response")
                menu = observed["menu"]
                self.intent = policy(self.request,menu)
                require(type(self.intent) is int and self.intent in menu,"intent")
                result = f.reply(self.intent)
            self.index+=1
            return f.ModelResponse(output=[result],usage=f.Usage(),response_id=None)
    return Assistant()


async def session(f,groups,text,policy):
    env = environment(f,groups)
    actor = adapter(f,policy)
    result = await f.Runner.run(f.actor(actor,env),text,run_config=f.OFFLINE,max_turns=3)
    require(not result.interruptions and result.final_output==str(actor.intent) and
            actor.index==2 and actor.request==text and
            env.history==[dict(service=actor.service,menu=groups[actor.service])],"SDK receipt")
    return [actor.service,env.history[0]["menu"],actor.intent]


def programs(task,bank):
    for j,mode in enumerate(MODES):
        for key in KEYS:
            yield "teacher_"+mode+"_"+key,bank[key].choices[:,j]
    learning = demonstrations(task,bank)
    for spec in (PRIMARY,("center","m",15,7,"bp"),("center","m",15,7,"separate"),
                 ("center","sqm",15,7,"ridge"),
                 *(("center","m",15,t,"ridge") for t in SOURCES)):
        mode,base,peer,source,rule = spec
        rows,labels = learning[mode].admit(peer,source)
        if not len(rows):
            continue
        x = features(bank,base)
        model = train(x,rows,labels,rule,task.owner)
        yield name(spec),infer(model,x,task.owner)


def cached(texts,actions,owner):
    require(len(texts)==len(actions)==TOTAL,"text count")
    book = {}
    for text,value in zip(texts,actions,strict=True):
        require(book.setdefault(text,int(value))==value,"not a text-only decision")
    def apply(text,menu):
        action = book[text]
        if menu is None:
            return int(owner[action])
        require(action in menu,"cached menu mismatch")
        return action
    return apply


def item(groups,owner,i,a):
    d = int(owner[a])
    return [i,d,groups[d],int(a)]


async def execute(folder):
    from open_teacher import import_fixture
    f = import_fixture()
    task,bank = dataset(folder,False)
    texts = checked(folder/"local_text93.json",TEXT)
    results = []
    for program,actions in programs(task,bank):
        tick = clock()
        policy = cached(texts,actions,task.owner)
        chain = sha256()
        for j,text in enumerate(texts):
            trace = await session(f,task.groups,text,policy)
            entry = [j,*trace]
            require(entry==item(task.groups,task.owner,j,actions[j]),"replay")
            chain.update(body(entry)+b"\n")
        elapsed = clock()-tick
        results.append([program,len(texts),digest(actions.tolist()),chain.hexdigest(),elapsed])
        print(program,len(texts),elapsed,flush=True)
    return dict(panel=PANEL,requests=TEXT,unique=len(set(texts)),calls=sum(r[1] for r in results),
                records=results)


if __name__=="__main__":
    folder = Path(sys.argv[1])
    b = body(asyncio.run(execute(folder)))+b"\n"
    with (folder/"massive_sdk_receipt.json").open("xb") as f:
        f.write(b)
    print(len(b),sha256(b).hexdigest(),flush=True)
