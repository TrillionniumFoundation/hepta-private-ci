"""Real dual-writer and interrupted-writer study on separately reopened P316 receipts."""
from pathlib import Path
from time import monotonic_ns as clock
import importlib.util
import json
import multiprocessing as mp
import os
import sys
import tempfile

HERE = Path(__file__).resolve().parent
RESTART = '22d79c3d2721c01d655f09430cf82b74ef2c8cb0dbc6b34c7c075f52564c1f79'
ctx = mp.get_context('spawn')


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    api = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(api)
    return api


c = load('commit', HERE/'commit.py')


def compete(d, i, name, waiting, output):
    snap = c.snapshot(d)
    ready = clock()
    waiting.wait(timeout=30)
    row = c.publish(d, snap, name)
    output.put(dict(row, contender=i, ready=ready))


def race(d, versions):
    waiting, output = ctx.Barrier(2), ctx.Queue()
    pp = [ctx.Process(target=compete, args=(d,i,v,waiting,output)) for i,v in enumerate(versions)]
    for p in pp:
        p.start()
    rows = sorted([output.get(timeout=55) for p in pp], key=lambda x:x['locked'])
    for p in pp:
        p.join(40)
        c.need(p.exitcode == 0, 'join')
    u,v = rows
    c.need(u['expected'] == v['expected'] and u['outcome'] == 'published' and
           v['outcome'] == 'stale' and u['result'] == v['observed'] == c.snapshot(d), 'conditional')
    c.need(max(x['ready'] for x in rows) <= min(x['start'] for x in rows), 'both saw parent')
    return rows


def interrupt(d, parent, name, stage):
    def checkpoint(k):
        if k == stage:
            os._exit(72)
    c.publish(d, parent, name, checkpoint)


def restart(d, output):
    output.put(c.reconcile(d))


def cut(d, stage, name):
    parent = c.snapshot(d)
    p = ctx.Process(target=interrupt,args=(d,parent,name,stage))
    p.start()
    p.join(45)
    c.need(p.exitcode == 72, 'controlled exit')
    q = ctx.Queue()
    follow = ctx.Process(target=restart,args=(d,q))
    follow.start()
    observed = q.get(timeout=45)
    follow.join(30)
    c.need(follow.exitcode == 0, 'restarted')
    row = dict(stage=stage, request=name, parent=parent, exit=p.exitcode, recovery=observed)
    if stage == 'written':
        c.need([observed['seq'],observed['ptr']] == parent and observed['removed_pending'], 'old')
    else:
        c.need(observed['seq'] == parent[0]+1 and observed['version'] == name, 'new')
        row['retry'] = c.publish(d,parent,name)
        c.need(row['retry']['outcome']=='stale', 'no duplicate')
    return row


def run(restart_file,swap,handoff,plan,d,root,reader,windows):
    t0 = clock()
    c.need(c.sha(restart_file.read_bytes()) == RESTART, 'restart')
    r = load('restart',restart_file)
    api = r.api_from(swap,handoff)
    cmd = [sys.executable,'-IB',restart_file,'worker',swap,handoff,d]
    with tempfile.TemporaryDirectory() as td:
        signal = Path(td)/'signal'
        arrival = r.prepare(api,plan,d,root,reader,windows,signal)
        args = cmd,d,reader,signal
        begin = r.writer(cmd, 'old')
        first = c.snapshot(d)
        reads = [r.fresh(*args)]
        with r.pending(*args) as reading_old:
            race1 = race(d, ('new','new'))
            reads.append(r.fresh(*args))
        reads.append(reading_old)
        with r.pending(*args) as reading_new:
            a = cut(d,'written','old')
            reads.append(r.fresh(*args))
            b = cut(d,'replaced','old')
            busy = r.writer(cmd,'collect')
            c.need(busy['busy'] == ['new'], 'held read')
            reads.append(r.fresh(*args))
        reads.append(reading_new)
        aba = c.publish(d,first,'new')
        c.need(aba['outcome']=='stale','returned to earlier bytes')
        z = cut(d,'synced','new')
        reads.append(r.fresh(*args))
        race2 = race(d, ('new','old'))
        reads.append(r.fresh(*args))
        finish = None
        if race2[0]['target']=='new':
            finish = c.publish(d,c.snapshot(d),'old')
        garbage = r.writer(cmd,'collect')
        c.need(garbage['removed']==['new'],'final release')
        end = r.writer(cmd,'reopen')
        reads.append(r.fresh(*args))
    ids = {p.name:c.sha(p.read_bytes()) for p in (restart_file,swap,handoff,plan,HERE/'commit.py',HERE/'trial.py')}
    record = dict(begin=begin,races=[race1,race2],cuts=[a,b,z],busy=busy,aba=aba,finish=finish,
                  garbage=garbage,reopen=end,reads=reads,arrival=arrival,start=t0,stop=clock(),ids=ids)
    encoded = c.wire(record)+b'\n'
    api.create(d/'receipt.json',encoded)
    api.stamp(d)
    print(c.sha(encoded),len(encoded),[x['result']['seq'] for x in reads])


if __name__=='__main__':
    os.umask(0o077)
    run(*(Path(p).resolve() for p in sys.argv[1:]))
