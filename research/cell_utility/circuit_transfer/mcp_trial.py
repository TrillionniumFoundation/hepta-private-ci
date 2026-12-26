"""Run only the frozen public MCP experiment. Simulation grants are not deployment grants."""
import asyncio
from collections import Counter
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from flight_env import Environment,split
from flight_study import searches
from grow_trial import dump
from host import LEARN,SHADOW
from host_hia import Readout
from mcp_binding import TOOLS,Observer,ensure
from mcp_client_trial import execute,service,teacher
from mcp_quotes import public_request
from native_host import NativeController
from teachers import HERE,NAMES,load,prefix,prepare

PLAN="1730501c421e4db0bb73297e3ad336bc39519d085159bb44b902739b768e1ae3"


def public_data(folder):
    ensure(sha256((HERE/"MCP_PLAN.md").read_bytes()).hexdigest()==PLAN,"plan")
    env=Environment(folder)
    allowed=prepare(folder,"airline").blocks[0]
    held=set()
    sources={}
    for name in NAMES:
        episodes=[]
        coverage=Counter()
        for ep in load(folder,"airline",name)[1]:
            traces=searches(ep)
            held.update(tuple(sorted(q[:2])) for q in traces)
            if prefix.task_root("airline",ep["task_id"]) not in allowed:
                continue
            coverage["train"]+=1
            if not traces:
                coverage["absent"]+=1
                continue
            q=next(iter(traces))
            try:
                public_request(env.airports,*q)
            except ValueError:
                coverage["unsupported"]+=1
                continue
            order=tuple(dict.fromkeys(TOOLS[i] for i in traces[q]))
            ensure(1<=len(order)<=2,"search sequence")
            key=prefix.root(["public-mcp-v1",name,ep["task_id"]])
            episodes.append((key,ep["trial"],q,order))
        ensure(coverage["train"]==coverage["absent"]+coverage["unsupported"]+len(episodes),
               "accounted for")
        sources[name]=(episodes,coverage)
    pairs=split(env.airports,held)[1]
    tasks=[(*d,"2024-05-22") for p in pairs for d in (p,p[::-1])]
    ensure(len(tasks)==len(set(tasks))==176,"outside teacher searches")
    return sources,tasks


def open_host(path,reader,create):
    return NativeController(path,"airline",clock=lambda:1000,readout=reader,create=create)


def local_grant(app,source,purpose):
    # Trusted public test owner, never a grant controlled by a tool or a tool result.
    return app.grant(source,purpose,until=1200,approved=True)


async def experiment(client,work,reader,name,examples,tasks):
    db=work/("model_"+name+".sqlite")
    source=prefix.root(["public-mcp-v1",name])
    episodes,counts=examples
    start=reader.calls
    retry=Counter()
    with closing(open_host(db,reader,True)) as app:
        learn=local_grant(app,source,LEARN)
        shadow=local_grant(app,source,SHADOW)
        first=None
        for unit,trial,q,order in episodes:
            obs=Observer(app.start(source,unit,trial,learn=learn,shadow=shadow))
            state=await teacher(client,q,order,obs,counts)
            ensure(state in ("learned","failed"),"unseen unit")
            if first is None and state=="learned":
                first=(unit,trial,q,order)
        counts["native"]=reader.calls-start
        ensure(first and counts["learned"]==counts["success"] and
               counts["failed"]+counts["success"]==counts["episodes"],"outcomes")
        _,_,stats,version=app._store._read()
        unit,trial,q,order=first
        obs=Observer(app.start(source,unit,trial,learn=learn,shadow=shadow))
        ensure(await teacher(client,q,order,obs,retry)=="duplicate" and
               app.version(source,shadow)==version and not retry["advice"],"duplicate")
        fingerprint=sha256(stats.astype("<i8").tobytes()).hexdigest()
        ensure(app.revoke(shadow),"remove training-time shadow")
    test=Counter()
    trace=[]
    with closing(open_host(db,reader,False)) as app:
        evaluation=local_grant(app,source,SHADOW)
        ensure(app.version(source,evaluation)==version,"persisted")
        start=reader.calls
        for task in tasks:
            group=prefix.root(["mcp-evaluation",task])
            obs=Observer(app.start(source,group,0,shadow=evaluation,expected=version))
            trace.append(await execute(client,task,"student",test,obs))
        test["native"]=reader.calls-start
        ensure(test["n"]==176 and app.version(source,evaluation)==version and
               (app._store._read()[2]==stats).all(),"no fit on evaluation")
        ensure(test["second_selected"]+test["forced"]+test["selected_stop"]+
               test["default_stop"]==test["n"],"adoption")
        ensure(app.withdraw(source)==2 and not app._store._read()[2].any(),"local withdrawal")
        try:
            app.version(source,evaluation)
        except PermissionError:
            pass
        else:
            raise ValueError("expired evaluation")
    with closing(open_host(db,reader,False)) as app:
        ensure(not app._store._read()[2].any(),"withdrawal persisted")
    return dict(teacher=dict(counts),second_delivery=dict(retry),student=dict(test),moments=fingerprint,
                decisions=sha256(dump(trace)).hexdigest(),unchanged=True,withdrawn=True)


async def run(folder,root,compiler,out):
    sources,tasks=public_data(folder)
    with TemporaryDirectory() as temp:
        work=Path(temp)
        reader=Readout(root,compiler,work,len(prefix.ACTIONS["airline"]))
        students={}
        baselines={}
        receipt={}
        async with service(folder,work,receipt) as client:
            for name in NAMES:
                students[name]=await experiment(client,work,reader,name,sources[name],tasks)
                print(name,students[name]["teacher"],students[name]["student"],flush=True)
            for policy in ("always","empty"):
                count=Counter()
                names=[await execute(client,q,policy,count) for q in tasks]
                baselines[policy]=dict(outcomes=dict(count),decisions=sha256(dump(names)).hexdigest())
        target=max(x["outcomes"]["fifths"] for x in baselines.values())
        wins={k:v["student"]["fifths"]>target for k,v in students.items()}
        queries=sum(x["student"]["queries"]+x["teacher"]["labels"]+x["second_delivery"]["labels"]
                    for x in students.values())+sum(x["outcomes"]["queries"] for x in baselines.values())
        finished=sum(x["student"]["n"]+x["teacher"]["episodes"]+1
                     for x in students.values())+2*len(tasks)
        ensure(queries==sum(client.issued) and queries+finished==receipt["verified"],"physical totals")
        pins={p:sha256((HERE/p).read_bytes()).hexdigest() for p in
              ("mcp_binding.py","mcp_quotes.py","mcp_client_trial.py","mcp_trial.py","native_host.py",
               "flight_env.py","host_hia.py","sources.json")}
        result=dict(students=students,controls=baselines,mcp=receipt,plan=PLAN,code=pins,win=wins,
                    native=reader.info,requests=queries,episodes=finished,native_calls=reader.calls,
                    ambiguous=reader.ambiguous,passed=all(wins.values()))
        with out.open("xb") as f:
            f.write(dump(result))


if __name__=="__main__":
    asyncio.run(run(*map(Path,sys.argv[1:])))
