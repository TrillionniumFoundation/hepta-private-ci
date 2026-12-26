"""Re-evaluate the exposed public panel with independent local transport implementations."""
import asyncio
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager
from importlib.metadata import version
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory, gettempdir
from time import perf_counter_ns as now

from host import Controller, LEARN, SHADOW
from host.adapter.receiver import Endpoint
from host.native_cell.exercise import offline
from host.native_cell.utility.replay import enroll
from host.native_cell.utility.reader import catalog
from host.native_cell.utility.windows import load
from prefix import encoded, root
from stream_owner import require
from .codec import FIXED, PACKED, NATIVE, encode, model, rows, measure
from .protocol import PURPOSE, Metered, permit, readout, HEADER, REF, OK, DENY
from .replay import conflicts
from .trial import Panel, PARTS
from .shortwire import channels


@contextmanager
def environment(domain, worker, local):
    with TemporaryDirectory(prefix="public-short-") as wd, ExitStack() as stack, channels() as pipes:
        panel = Panel(domain, worker, wd, stack, pipes)
        panel.accepted = Counter()
        if local:
            path = Path(wd)/"X"
            host = Controller(path,domain,create=True)
            stack.callback(host.close)
            owner = panel.owners["X"] = Metered(Endpoint(host,catalog(domain)), worker)
            shadow = panel.grants["X"] = enroll(owner, SHADOW)
            permit(owner,shadow,True)
            config = dict(name="X",worker=str(owner.worker),domain=domain,path=str(path),shadow=shadow,
                          purpose=PURPOSE,approved=True)
            pipes.check("attach_X",b"I"+encoded(config))
        yield panel


async def prepare(panel, prefix, local, negative=False):
    if local:
        estimates, ids, previous = await panel.prefix(prefix, negative)
        t = now()
        owner = panel.owners["X"]
        lease = panel.local["X"] = enroll(owner,LEARN)
        token = root(["local-first",panel.domain,panel.serial])
        await panel.teach("X","prefix",prefix,lease,token)
        value = estimates["X"] = readout(owner,panel.grants["X"])
        require(sum(map(sum,value[2])) == len(prefix)+1, "no prior for X")
        ids["X"] = panel.bind("X",None,value,False)
        panel.timing["X_teach_bind_ns"] += now()-t
    else:
        estimates, ids, previous = {}, {}, {}
        for name in PARTS:
            value = estimates[name] = readout(panel.owners[name],panel.grants[name])
            ids[name] = panel.bind(name,None,value,False)
    panel.serial += 1
    ids["D"] = panel.serial
    panel.link.check("bind_D",b"D"+encoded([ids["D"],"L",estimates["L"][0]]))
    return estimates, ids, previous


def deliver(panel, name, kind, key, estimates, actual):
    tag = name if kind == NATIVE else ("fixed" if kind == FIXED else "direct")
    tick = now()
    _, q, counts = estimates
    values = model(kind,q,counts)
    packet = encode(actual,values)
    panel.timing[tag+"_encode_ns"] += now()-tick
    wire = HEADER.pack(key,kind,0,len(actual))+packet
    panel.link.check("use_"+tag,b"P"+wire,OK+b"\0")
    panel.link.check("repeat",b"P"+wire,b"D\0")
    truth = bytes(y for _, y in rows(actual))
    panel.link.check("audit",b"V"+REF.pack(key,kind,0),OK+truth)
    panel.accepted.update(deliveries=1, windows=len(actual), events=len(truth),
                       calls=len(truth)-len(actual),parallel=truth.count(2))
    panel.metrics[tag].update(payload=len(packet), packets=1)
    actions = []
    if values is not None:
        stats, actions = measure(actual,values)
        panel.metrics[tag].update(stats)
    return wire, actions


def send(panel, estimates, ids, actual):
    sent, decisions = {}, {}
    for name in estimates:
        sent[name], decisions[name] = deliver(panel,name,NATIVE,ids[name],estimates[name],actual)
    for kind in (FIXED,PACKED):
        sent[kind], _ = deliver(panel,"D",kind,ids["D"],estimates["L"],actual)
    return sent, decisions


def finish(panel):
    link = panel.link
    result = json.loads(link.ask("close",b"Z"))
    for p in link.pipes:
        require(p.child.wait(timeout=30) == 0, "reader did not close")
    require(result["stats"] == dict(panel.accepted), "wrong totals")
    report = {p.style: dict(costs=p.account, receiver=link.results[p.style], reuse=p.identity)
              for p in link.pipes}
    return dict(metrics=panel.metrics, training=panel.training, costs=report, timing=panel.timing,
                native={k:owner.work for k,owner in panel.owners.items()})


async def branch(domain, worker, teachers, tasks, local, controls=False):
    history = []
    t = now()
    with environment(domain,worker,local) as panel:
        await panel.prior(teachers)
        for trial in tasks:
            windows = trial[0]
            if len(windows) < 2:
                continue
            estimates, ids, previous = await prepare(panel,windows[0],local,controls)
            actual = await panel.observe(windows[1:],estimates)
            sent, choices = send(panel,estimates,ids,actual)
            if controls:
                evidence = conflicts(panel,estimates,ids,sent,actual)
                panel.link.check("denied_static",b"P"+sent[PACKED],DENY)
                break
            history.append((actual,estimates,choices,sent))
            if local:
                panel.reset(sent,previous)
                require(panel.owners["X"].host.withdraw(panel.local["X"][0]) == 1, "erase local")
                for name in ("X",FIXED,PACKED):
                    panel.link.check("expired", b"P"+sent[name],DENY)
        report = finish(panel)
    report["wall_ns"] = now()-t
    if controls:
        report["controls"] = evidence
    return report, history


async def paired(domain,worker,teachers,tasks):
    prior, before = await branch(domain,worker,teachers,tasks,False)
    full, after = await branch(domain,worker,teachers,tasks,True)
    checks, _ = await branch(domain,worker,teachers,tasks,True,True)
    delta = defaultdict(Counter)
    for old, new in zip(before,after,strict=True):
        windows, estimates, actions, wires = old
        require(windows == new[0], "paired SDK projection")
        for name in PARTS:
            a,b = wires[name][HEADER.size:],new[3][name][HEADER.size:]
            delta[name].update(different=int(a != b), saved=len(a)-len(b),
                               vectors=int(estimates[name][1] != new[1][name][1]))
            for (cell,y), pre, post in zip(rows(windows),actions[name],new[2][name],strict=True):
                changed = pre != post
                delta[name].update(changed_score=int(estimates[name][1][cell] != new[1][name][1][cell]),
                                   corrected=int(changed and post == int(y>0)),
                                   lost=int(changed and pre == int(y>0)))
        for kind in (FIXED,PACKED):
            require(wires[kind][HEADER.size:] == new[3][kind][HEADER.size:], "static code changed")
    return dict(prior=prior, full=full, delta=delta, check=checks)


async def study(worker, archive):
    start = now()
    out = {}
    for domain in ("airline","retail"):
        roster, teachers = None, {}
        for name in ("gpt","claude"):
            roster, _, tasks = load(archive,domain,name,roster)
            teachers[name] = tuple(w for task in tasks for w in task[0])
        _, _, groups = load(archive,domain,"o4",roster)
        require(len(groups) >= 12,"original task allocation")
        out[domain] = await paired(domain,worker,teachers,groups[:12])
    return dict(domains=out,wall_ns=now()-start,sdk=version("openai-agents"))


if __name__ == "__main__":
    require(version("openai-agents") == "0.28.0", "pinned SDK")
    gettempdir()
    with offline():
        data = asyncio.run(study(*sys.argv[1:]))
    print(json.dumps(data,sort_keys=True,indent=2))
