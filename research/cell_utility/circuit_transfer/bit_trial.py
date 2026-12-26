"""Compare tool-only and one-bit continuation heads without a forced second lookup."""
import asyncio
from collections import Counter
from contextlib import closing
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bit_cell import Cell,check_op,source
from flight_env import Judge,minimum
from grow_trial import dump
from host import LEARN,SHADOW
from host_hia import Readout
from mcp_binding import Observer,TOOLS,ensure
from mcp_client_trial import service
from mcp_trial import HERE,NAMES,local_grant,open_host,prefix,public_data
from native_head import compile_head

PREVIOUS="7650927fcf751debb67a670a7b0d1cc8f034c7439696fd35f7f3e361f84ece6b"
PLAN="3f2a99998c616bf0f12f530d7e5da2fd78c928e68803bcdd30512d94058345c3"


def possible(prices,first,when_empty,when_present):
    calls=correct=0
    for pair in prices:
        initial=pair[first]
        proceed=when_empty if initial is None else when_present
        calls+=1+proceed
        correct+=int(proceed or (initial is not None and initial==minimum(*pair)))
    return dict(n=len(prices),calls=calls,ok=correct,fifths=5*correct-calls)


def capacity(folder,tasks):
    judge=Judge(folder)
    pairs=[judge.solve((*q,"economy",1)) for q in tasks]
    outcomes={}
    for a,b,d in product((0,1),repeat=3):
        outcomes[f"{a}{b}{d}"]=possible(pairs,a,b,d)
    return outcomes


async def fit(app,owner,learner,shadow,heads,client,episodes,expected):
    actions=Counter()
    for key,trial,q,order in episodes:
        handle=Observer(app.start(owner,key,trial,learn=learner,shadow=shadow))
        seen={}
        guess=handle.begin()
        for tool in order:
            actions["matched"]+=int(guess==tool)
            actions["labels"]+=1
            actions["advice"]+=int(guess is not None)
            guess=await client.checked(q,tool,seen,handle)
        passed=client.referee.success(q,seen)
        status=handle.finish(terminal_ok=passed)
        actions[status]+=1
        ensure((status=="learned")==passed,"authorized public terminal")
        unit=prefix.root(["bit-demo",key,trial])
        first=order[0]
        for name,c in heads.items():
            extra={} if name=="tool" else dict(approved=True,read=lambda:seen[first] is not None)
            written=c.accept(unit,first,len(order)>1,status,**extra)
            ensure(written==passed,"terminal commit")
            ensure(not c.accept(unit,first,len(order)>1,status,**extra),"dedup")
    ensure(all(expected["teacher"][k]==v for k,v in actions.items()),"same teacher evidence")
    _,_,stats,version=app._store._read()
    ensure(sha256(stats.astype("<i8").tobytes()).hexdigest()==expected["moments"],"same first policy")
    for name,c in heads.items():
        c.freeze(shadow=True,allow_bit=(name=="availability"))
    return dict(actions),version


async def evaluate(app,owner,shadow,version,cell,client,tasks,full):
    count=Counter()
    trace=[]
    for q in tasks:
        observer=Observer(app.start(owner,prefix.root(["bit-eval",q]),0,shadow=shadow,expected=version))
        first=observer.begin()
        seen={}
        if first not in TOOLS:
            observer.abort()
            count["first_abstention"]+=1
            count["n"]+=1
            trace.append(((),False))
            continue
        count["direct"]+=int(first==TOOLS[0])
        await client.checked(q,first,seen,observer)
        extra=dict(approved=True,read=lambda:seen[first] is not None) if full else {}
        again=cell.wants_more(first,**extra)
        count["abstention"]+=int(again is None)
        if again is True:
            await client.checked(q,TOOLS[1-TOOLS.index(first)],seen,observer)
            count["continued"]+=1
        elif seen[first] is None:
            count["premature"]+=1
        ok=client.referee.success(q,seen)
        ensure(observer.finish(terminal_ok=ok)=="observed","immutable")
        count.update(dict(n=1,ok=int(ok),calls=len(seen),fifths=5*int(ok)-len(seen)))
        trace.append((tuple(seen),ok))
    ensure(app.version(owner,shadow)==version,"unchanged")
    count["first_abstention"]+=0
    count["premature"]+=0
    count["continued"]+=0
    return dict(**count,decisions=sha256(dump(trace)).hexdigest(),head=cell.report())


async def experiment(folder,root,compiler,out):
    raw=(HERE/"mcp_result.json").read_bytes()
    ensure(sha256(raw).hexdigest()==PREVIOUS and sha256((HERE/"BIT_PLAN.md").read_bytes()).hexdigest()==PLAN,
           "prior evidence")
    prior=json.loads(raw)
    for file,pin in prior["code"].items():
        ensure(sha256((HERE/file).read_bytes()).hexdigest()==pin,"fixed source")
    batches,tasks=public_data(folder)
    with TemporaryDirectory() as tmp:
        work=Path(tmp)
        for name in ("count","native"):
            (work/name).mkdir()
        op,identity=compile_head(root,compiler,work/"count",2,generator=source)
        qualification=check_op(op)
        reader=Readout(root,compiler,work/"native",len(prefix.ACTIONS["airline"]))
        ensure(reader.info==prior["native"],"native dependency")
        receipt={}
        results={}
        async with service(folder,work,receipt) as client:
            for name in NAMES:
                owner=prefix.root(["public-mcp-v1",name])
                with closing(open_host(work/("trial_"+name),reader,True)) as app:
                    learner=local_grant(app,owner,LEARN)
                    shadow=local_grant(app,owner,SHADOW)
                    heads=dict(tool=Cell(op,False,learn=True),
                               availability=Cell(op,True,learn=True,allow_bit=True))
                    training,version=await fit(app,owner,learner,shadow,heads,client,batches[name][0],
                                               prior["students"][name])
                    rows={k:await evaluate(app,owner,shadow,version,c,client,tasks,k=="availability")
                          for k,c in heads.items()}
                    old=prior["controls"]["empty"]
                    a,b=rows["tool"],rows["availability"]
                    clear=(b["ok"]==len(tasks) and b["calls"]==330 and
                           b["decisions"]==old["decisions"] and
                           b["abstention"]==b["first_abstention"]==0 and b["fifths"]>a["fifths"])
                    for c in heads.values():
                        c.remove()
                        ensure(not any(any(s) for s in c.state) and not c.used,"auxiliary removal")
                    ensure(app.withdraw(owner)==2 and not app._store._read()[2].any(),"host removal")
                    results[name]=dict(training=training,policies=rows,mechanism=clear,
                                       superiority=b["fifths"]>old["outcomes"]["fifths"])
                    print(name,a["ok"],b["ok"],a["calls"],b["calls"],flush=True)
        outcomes=capacity(folder,tasks)
        calls=sum(r["training"]["labels"]+sum(s["calls"] for s in r["policies"].values()) for r in results.values())
        ensure(sum(client.issued)==calls,"requests")
        pins={k:sha256((HERE/k).read_bytes()).hexdigest() for k in
              ("bit_cell.py","bit_trial.py","bit_count.hepta")}
        output=dict(plan=PLAN,previous=PREVIOUS,code=pins,native=identity,qualification=qualification,
                    measurements=results,ceiling=outcomes,mcp=receipt,first_head_calls=reader.calls,
                    mechanism=all(r["mechanism"] for r in results.values()),
                    superior=all(r["superiority"] for r in results.values()))
        with out.open("xb") as f:
            f.write(dump(output))


if __name__=="__main__":
    asyncio.run(experiment(*map(Path,sys.argv[1:])))
