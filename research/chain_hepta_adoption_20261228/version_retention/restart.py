"""One host, one writer at a time. Exercise the published publish/read functions unchanged."""
from contextlib import contextmanager
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import select
import subprocess
import sys
import tempfile
from time import monotonic_ns as now

SELF = Path(__file__).resolve()
SWAP = 'bece3dc8054864b1a1061d39fa77368734751cf8306bd79f91f58129595a1055'
HANDOFF = '3fa1b1b506010e0d6aa17f529981f627cd5db7ecd44b3fcefe050dd2e5151cdb'
PLAN = '8e057cfe71c0430e2b1e1f435ae74a74436302d1c329a54152708b1879d0f7bf'


def need(ok, why):
    if not ok:
        raise ValueError(why)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def wire(x):
    return json.dumps(x, separators=(',', ':'), sort_keys=True).encode()


def bound_module(name, file, pin):
    need(digest(file.read_bytes()) == pin, name)
    spec = importlib.util.spec_from_file_location(name, file)
    api = importlib.util.module_from_spec(spec)
    sys.modules[name] = api
    spec.loader.exec_module(api)
    return api


def api_from(swap, handoff):
    bound_module('handoff', handoff, HANDOFF)
    return bound_module('swap', swap, SWAP)


@contextmanager
def gate(d, mode):
    with (d/'gate').open('rb') as g:
        fcntl.flock(g, mode)
        yield


def current(d, versions):
    raw = (d/'active').read_bytes()
    p = json.loads(raw)
    ref = versions[p['version']]
    need(raw == wire(dict(seq=p['seq'], version=p['version'], expanded=ref['expanded'],
                          receipt=ref['receipt'])), 'active identity')
    return p


def inventory(api, d, versions):
    found = []
    for key, ref in versions.items():
        path = api.blob(d, ref['expanded'])
        if path.exists():
            need(digest(path.read_bytes()) == ref['expanded'], 'snapshot')
            found.append(key)
    return sorted(found)


def coordinate(api, d, action):
    """Each call runs in a new interpreter and obtains all state from the directory."""
    begin = now()
    with gate(d, fcntl.LOCK_EX):
        versions = json.loads((d/'contract.json').read_bytes())['versions']
        policy = json.loads((d/'rollback.json').read_bytes())
        before = inventory(api, d, versions)
        prior = current(d, versions) if (d/'active').exists() else None
        seq = prior['seq'] if prior else 0
        protected = sorted(k for k, v in versions.items() if v['expanded'] in policy)
        need(protected == ['old'] and 'old' in before, 'rollback retention')
        need(not prior or prior['version'] in before, 'active retained')
        pub, busy, removed = None, [], []
        if action in versions:
            need(action in before, 'already staged')
            pub = api.advance(d, seq+1, action, versions[action])
        elif action == 'collect':
            for key in before:
                if key == prior['version'] or key in protected:
                    continue
                path = api.blob(d, versions[key]['expanded'])
                with path.open('rb') as obj:
                    try:
                        fcntl.flock(obj, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError:
                        busy.append(key)
                        continue
                    path.unlink()
                    api.stamp(d)
                    removed.append(key)
        else:
            need(action == 'reopen', 'coordinator operation')
        head = current(d, versions)
        after = inventory(api, d, versions)
        need(head['version'] in after, 'after publication')
        return dict(start=begin, end=now(), action=action, previous=seq, seq=head['seq'],
                    ptr=digest(wire(head)), prior_files=before, remaining=after,
                    retained=protected, busy=busy, removed=removed, change=pub)


def writer(cmd, action):
    start = now()
    row = json.loads(subprocess.check_output(cmd + ['writer', action], timeout=75))
    row.update(spawn=start, exited=now())
    return row


@contextmanager
def pinned(d):
    """Pass an inherited flock descriptor to a reader before letting writers proceed."""
    with gate(d, fcntl.LOCK_SH):
        v = json.loads((d/'contract.json').read_bytes())['versions']
        ref = current(d, v)
        with (d/(ref['expanded']+'.bin')).open('rb') as f:
            fcntl.flock(f, fcntl.LOCK_SH)
            yield f.fileno()


@contextmanager
def pending(cmd, d, reader, signal):
    start = now()
    with pinned(d) as fd:
        p = subprocess.Popen(cmd+['reader','pending',reader,signal,str(fd)],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, pass_fds=(fd,))
        need(select.select([p.stdout], [], [], 80)[0], 'open acknowledgment')
        recorded = json.loads(p.stdout.readline())['pinned']
    # The parent has closed its descriptor. The child alone keeps the lock.
    with p:
        item = dict(spawn=start, acknowledged=now())
        yield item
        item['resume'] = now()
        data, _ = p.communicate(b'read\n', timeout=95)
        need(p.returncode == 0, 'completed read')
        item.update(result=json.loads(data), exited=now())
        need(item['result']['pinned'] == recorded, 'same descriptor')


def fresh(cmd, d, reader, signal):
    start = now()
    with pinned(d) as fd:
        raw = subprocess.check_output(cmd+['reader','fresh',reader,signal,str(fd)],
                                      pass_fds=(fd,), timeout=80)
    return dict(spawn=start, result=json.loads(raw), exited=now())


def serve(api, d, mode, reader, signal, inherited):
    v = json.loads((d/'contract.json').read_bytes())['versions']
    ref = current(d, v)
    obj = api.blob(d, ref['expanded'])
    need(os.path.samestat(os.fstat(int(inherited)), obj.stat()), 'held model')
    api.consumer(d, Path(reader), Path(signal), mode)


def prepare(api, planfile, d, root, reader, archive, signal):
    import numpy as np
    content = planfile.read_bytes()
    need(digest(content) == PLAN, 'approved version plan')
    plan = json.loads(content)
    need(digest(reader.read_bytes()) == plan['binary'], 'readout executable')
    v = plan['versions']
    d.mkdir(mode=0o700)
    api.create(d/'gate', b'')
    api.create(d/'contract.json', content)
    api.create(d/'rollback.json', wire([v['old']['expanded']]))
    arrival = {}
    for key in ('old','new'):
        folder = root/key/'only2'
        ref = v[key]
        report, [(fold, group, packed, dense)] = api.materialize(
            folder, dict(members=[None,None,ref]), (folder/'receipt.json').read_bytes(),
            ref['receipt'], ['2'])
        need((fold,group,packed,len(dense)) == (2,'2',ref['sha256'],22184), 'fold 2')
        api.create(api.blob(d, ref['expanded']), dense)
        arrival[key] = report['stamps'][-1]
    api.stamp(d)
    with np.load(archive, allow_pickle=False) as z:
        mask = (z['g']-1)//2 == 2
        data = np.ascontiguousarray(z['x'][mask], dtype='<f4')
        need(np.array_equal(z['y'][mask], np.repeat(np.arange(19),120)), 'fold labels')
    need(data.shape == (2280,125,9) and
         digest(data.tobytes()) == v['old']['raw'] == v['new']['raw'], 'same windows')
    data.tofile(signal)
    return arrival


def run(swap, handoff, plan, d, root, reader, archive):
    started = now()
    api = api_from(swap, handoff)
    cmd = [sys.executable,'-IB',SELF,'worker',swap,handoff,d]
    with tempfile.TemporaryDirectory() as temp:
        signal = Path(temp)/'signal'
        arrival = prepare(api, plan, d, root, reader, archive, signal)
        calls = (cmd, d, reader, signal)
        writers = [writer(cmd, 'old')]
        reads = [fresh(*calls)]
        with pending(*calls) as one:
            writers.append(writer(cmd, 'new'))
            reads.append(fresh(*calls))
        reads.append(one)
        writers.append(writer(cmd, 'collect'))  # Recovery target remains even with no user.
        with pending(*calls) as two:
            writers.append(writer(cmd, 'old'))
            writers.append(writer(cmd, 'collect'))  # In use across the writer restart.
            reads.append(fresh(*calls))
        reads.append(two)
        writers.append(writer(cmd, 'collect'))
        writers.append(writer(cmd, 'reopen'))
        reads.append(fresh(*calls))
    trace = dict(start=started, end=now(), arrival=arrival, writers=writers, readers=reads,
                 plan=PLAN, swap=SWAP, handoff=HANDOFF, driver=digest(SELF.read_bytes()))
    body = wire(trace)+b'\n'
    api.create(d/'observed.json', body)
    api.stamp(d)
    print(digest(body), ' observed.json')


if __name__ == '__main__':
    os.umask(0o077)
    if sys.argv[1:2] == ['worker']:
        swap, handoff, d = map(Path, sys.argv[2:5])
        api = api_from(swap, handoff)
        if sys.argv[5] == 'writer':
            print(json.dumps(coordinate(api,d,sys.argv[6])))
        else:
            need(sys.argv[5] == 'reader','child mode')
            serve(api, d, *sys.argv[6:])
    elif len(sys.argv) == 8:
        run(*(Path(name).resolve() for name in sys.argv[1:]))
    else:
        raise SystemExit('restart.py SWAP_PY HANDOFF_PY PLAN NEW_DIR REOPEN_ROOT READER WINDOWS')
