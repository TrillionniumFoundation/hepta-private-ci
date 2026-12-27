"""Uncached tool sessions on a fixed id-based sample, with a second inference after tool return."""
import asyncio
from hashlib import sha256
from pathlib import Path
import sys
from time import perf_counter_ns as clock
import numpy as np

from massive_capture import ACTION,ROUTE,PANEL,SCALE,TEXT,N,plan,setup
from massive_data import FRONT,TOTAL,catalog,checked,fetch
from massive_panel import body,digest,require
from massive_session import item,session


def cases():
    return [*range(0,N,11),*range(N,FRONT,13),*range(FRONT,TOTAL,17)]


def live(bank,engine,task,training_first,training_second):
    require(training_first.shape==(N,18) and len(training_second)==N,"calibration only")
    _,weights,tokens = setup(bank)
    _,paths = plan(training_first,training_first)
    totals = [0,0,0]
    def select(request,groups):
        if groups is None:
            level,heading = 0,ROUTE
            options = task.doc["domains"]
            center = training_first
        else:
            level,heading = 1,ACTION
            j = task.groups.index(groups)
            require(len(groups)>0 and task.groups[j]==groups,"group")
            if len(groups)==1:
                totals[2]+=1
                return groups[0]
            options = [task.doc["actions"][k] for k in groups]
            center = training_second[paths==j,1,:len(groups)]
        prefix = tokens(heading,options,request)
        z = engine.prefill(bank.embeds(prefix))[-1].astype(np.float64)
        scores = weights[:len(options)]@z
        require(np.isfinite(scores).all() and np.max(np.abs(scores))<16000,"scores")
        raw = np.rint(SCALE*(scores-scores[0])).astype("<i4")
        totals[level]+=1
        index = int(plan(raw[None,:],center)[1][0])
        return index if groups is None else groups[index]
    return select,totals


async def execute(key,folder,lib,src):
    from desk_capture import load_bank
    from open_teacher import import_fixture
    f = import_fixture()
    root = Path(src)
    task = catalog(root)
    texts = checked(root/"local_text93.json",TEXT)
    previous = fetch(task,key,root,False)
    bank,device,cpu,pin = load_bank(key,folder)
    require(pin==previous.record["source"],"checkpoint")
    rows = cases()
    observations = sha256()
    with device(lib,bank.shape,bank) as engine:
        policy,counts = live(bank,engine,task,previous.domain[:N],previous.action[:N])
        started = clock()
        for i in rows:
            r = await session(f,task.groups,texts[i],policy)
            observed = [i,*r]
            require(observed==item(task.groups,task.owner,i,previous.choices[i,1]),"live mismatch")
            observations.update(body(observed)+b"\n")
        elapsed = clock()-started
    require(counts[0]==len(rows)==counts[1]+counts[2],"coverage")
    value = dict(key=key,panel=PANEL,source=pin,ids=digest(rows),calls=len(rows),
                 inference=counts,observations=observations.hexdigest(),elapsed=elapsed)
    data = body(value)+b"\n"
    name = "massive_live_"+key+".json"
    with (root/name).open("xb") as f:
        f.write(data)
    print(name,len(data),sha256(data).hexdigest(),counts,flush=True)


if __name__=="__main__":
    asyncio.run(execute(*sys.argv[1:]))
