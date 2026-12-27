"""Execute all teacher policies, including an uncached slice of each model within the SDK."""
from hashlib import sha256
import asyncio
from pathlib import Path
import sys
from time import perf_counter_ns as clock

from desk_capture import encode,load_bank,score
from desk_panel import LOOKUP,PANELS,TEACHERS,body,digest,episodes,require,stamp
from desk_sdk import import_fixture,run
from desk_trace import analyze,masks,sources,summary,trace,verify


async def uncached(f,k,folder,library,table):
    bank,device,_,pin = load_bank(k,folder)
    positions,ids,token_hash = encode(bank)
    w = bank.unpack(bank.output[ids]).astype("float64")
    calls = []
    receipts = []
    with device(library,bank.shape,bank) as engine:
        def predict(visible):
            j = LOOKUP[visible]
            values = score(bank,engine,positions[j],w)
            action = max(range(5),key=values.__getitem__)
            require(action==table[j],"online consistency")
            calls.append([j,values])
            return action
        tic = clock()
        for panel in PANELS:
            for i,path in enumerate(episodes(panel)):
                if i%48:
                    continue
                event = await run(f,path,predict)
                require(event==trace(table,path),"live receipt")
                receipts.append([panel,i,event])
        elapsed = clock()-tic
    require(len(receipts)==40,"slices")
    return dict(source=pin,token_hash=token_hash,forward=len(calls),scores=digest(calls),
                attempts=len(receipts),transcript=digest(receipts),ns=elapsed)


async def apply(f,panel,table):
    paths = list(episodes(panel))
    events = []
    for path in paths:
        row = await run(f,path,lambda obs:table[LOOKUP[obs]])
        require(row==trace(table,path),"executed path")
        events.append(row)
    control = analyze(paths,events)
    require(control==summary(table,panel),"matched path")
    return control


async def run_all(src):
    f = import_fixture()
    tables,ident = sources(src)
    live = {}
    results = {}
    for k in TEACHERS:
        folder = src/("m80" if k=="m" else k)
        library = src/"biased.so" if k=="m" else src/"implementation"/"engine.so"
        live[k] = await uncached(f,k,folder,library,tables[k])
        print(k,"live",live[k]["forward"],flush=True)
    for k,t in tables.items():
        results[k] = {}
        for panel in PANELS:
            rec = await apply(f,panel,t)
            results[k][panel] = rec
            print(k,panel,rec["totals"],flush=True)
    coverage = {p:masks(results,p)[1] for p in PANELS}
    doc = dict(source=ident,catalog=stamp(),executed=results,coverage=coverage,live=live)
    verify(src,doc)
    return doc


if __name__=="__main__":
    raw = body(asyncio.run(run_all(Path(sys.argv[1]))))+b"\n"
    with Path(sys.argv[2]).open("xb") as output:
        output.write(raw)
    print(len(raw),sha256(raw).hexdigest(),flush=True)
