"""Three-vertex state, certified edits and reversible integer sufficient statistics."""
import collections
import concurrent.futures
from fractions import Fraction
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import threading
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parent
PROG = '4d80b18d656acb47430c30f25288db9cfee7f99fa82f5fa26d7655236911ff84'
MODULE_COMMIT = '632c7a928a762b2de842fed56f4d658ad07ff675'
STATE = struct.Struct('<QHBBHBH')  # generation, graph, root index, memory, stats, readout, witness
REQUEST = struct.Struct('<QQBBBQ')  # request number, generation, operation, edge index, y10, undo target
CAP = 16


def require(cond, msg='invariant'):
    if not cond:
        raise ValueError(msg)


def verify_deps(deps):
    d = json.loads((ROOT/'compiler.json').read_text('utf8'))
    require(d['commit'] == MODULE_COMMIT and d['repository'] == 'TrillionniumFoundation/Hepta')
    for name, oid in d['files'].items():
        data = (deps / name).read_bytes()
        require(hashlib.sha1(('blob %d' % len(data)).encode() + bytes([0]) + data).hexdigest() == oid, name)
    sys.path.insert(0, str(deps))
    return len(d['files'])


class Hia:
    """Use scalar v9 assembly, one verified program and successive bounded machines."""
    def __init__(self, deps):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program_runtime import _Machine, execute_program
        self.p = assemble_program((ROOT/'witness.hepta').read_text('utf8'))
        require(self.p.sha256 == PROG, 'wrong program')
        self.machine = _Machine
        self.execute = execute_program
        self.calls = collections.Counter()
        self.budget = 0
        self.rotations = 0
        self.reset()
        for name, module in sys.modules.copy().items():
            if name.startswith('hepta.'):
                require(Path(module.__file__).resolve().is_relative_to(deps.resolve()), 'foreign module')

    def reset(self):
        self.vm = self.machine(self.p, 1_000_000, 4096, None, 256)
        self.rotations += 1

    def __call__(self, fn, *args):
        if self.vm.steps > 999_900:
            self.reset()
        self.calls[fn] += 1
        t = self.vm.steps
        ans = self.vm.invoke(self.vm.functions[fn], args)
        self.budget += self.vm.steps - t
        return ans[0]

    def cross(self):
        checks = [('reach', (34, 1), 3), ('toggle', (34, 2), 32), ('resume', (7, 1, 34, 2), 1),
                  ('update', (1036, 1, 1), 2061), ('publish', (2061,), 0), ('feasible', (2, 1, 0), 1),
                  ('reach', (34, 3), 7), ('resume', (7, 1, 34, 4), 7), ('update', (2061, 1, 0), 1036),
                  ('publish', (1034,), 1), ('feasible', (1, 1, 0), 0)]
        for fn, args, n in checks:
            r = self.execute(self.p, fn, list(args))
            require(r['result'] == n == self(fn, *args), fn)
        return len(checks)


def edge(i, j):
    return 1 << (i*3 + j)


def oracle(g, r):
    """Independent queue traversal, without the HIA bit-parallel update."""
    q = [r]
    for i in q:
        for j in range(3):
            if g & edge(i, j) and j not in q:
                q.append(j)
    return sum(1 << j for j in q)


def verify(g, r, x, tree):
    if not (0 <= g < 512 and 0 <= r <= 2 and 1 <= x <= 7 and 0 <= tree < 512):
        return False
    if tree & ~g or tree.bit_count()+1 != x.bit_count() or oracle(tree, r) != x:
        return False
    return not any((x >> i) & 1 and (g & edge(i, j)) and not ((x >> j) & 1)
                   for i in range(3) for j in range(3))


def expand(h, g, x, tree, track, cost):
    for _ in range(2):
        if x == 7:
            break
        cost['step'] += 1
        y = h('reach', g, x)
        if y == x:
            break
        if track:
            for j in range(3):
                if (y ^ x) & (1 << j):
                    for i in range(3):
                        cost['parent_slots'] += 1
                        if (x & (1 << i)) and (g & edge(i, j)):
                            tree |= edge(i, j)
                            cost['parents_written'] += 1
                            break
                    else:
                        raise AssertionError('unjustified new bit')
        x = y
    return x, tree


def substitute(g, x, tree, bit, v, cost):
    # Test another parent outside the child subtree, no scanning of non-tree paths.
    desc = 1 << v
    for _ in range(2):
        for i in range(3):
            if (1 << i) & desc:
                cost['tree_rows'] += 1
                desc |= (tree >> (i * 3)) & 7
    for i in range(3):
        cost['alternative_slots'] += 1
        if ((x & ~desc) & (1 << i)) and (g & edge(i, v)):
            cost['parents_repaired'] += 1
            return (tree ^ bit) | edge(i, v)
    return tree


def edited(h, state, p, policy, cost):
    g, r, x, tree = state
    bit = 1 << p
    u, v = divmod(p, 3)
    new = h('toggle', g, bit)
    if policy == 'full':
        cost['resets'] += 1
        y, w = expand(h, new, 1 << r, 0, False, cost)
    elif policy == 'reuse':
        y, w = expand(h, new, x, 0, False, cost)
    else:
        if policy == 'repair' and tree & bit:
            tree = substitute(new, x, tree, bit, v, cost)
        start = h('resume', x, 1 << r, tree, bit)
        if tree & bit:
            cost['resets'] += 1
            require(start == 1 << r)
            y, w = expand(h, new, start, 0, True, cost)
        elif g & bit or not x & (1 << u) or x & (1 << v):
            cost['skip'] += 1
            y, w = start, tree
        else:
            cost['growth'] += 1
            y, w = expand(h, new, start, tree, True, cost)
    return new, r, y, w


def graph(h, timing):
    count = collections.Counter()
    cases = []
    init = collections.Counter()
    for g in range(512):
        for r in range(3):
            expected = oracle(g, r)
            x, tree = expand(h, g, 1 << r, 0, True, init)
            require(x == expected == h('reach', g, x) and verify(g, r, x, tree))
            count['base'] += 1
            for p in range(9):
                g2 = g ^ (1 << p)
                y = oracle(g2, r)
                count['edits'] += 1
                count['changes'] += int(y != x)
                if y != x and h('reach', g, 1 << r) == h('reach', g2, 1 << r):
                    count['same_step_different_closure'] += 1
                if y & ~x:
                    count['grew'] += 1
                if x & ~y:
                    count['shrunk'] += 1
                count['failed_reverse_without_reset'] += int(h('reach', g, h('reach', g, y)) != x)
                cases.append(((g, r, x, tree), p, y))
    policies = {}
    for mode in ('full', 'reuse', 'tree', 'repair'):
        cost = collections.Counter({k:0 for k in ['step', 'resets', 'wrong_delete', 'wrong_insert']})
        begin = perf_counter_ns()
        start = h.budget
        arr = [edited(h, st, p, mode, cost) for st, p, _ in cases]
        timing[mode+'_policy_ns'] = perf_counter_ns() - begin
        cost['vm_ticks'] = h.budget - start
        audit_t = perf_counter_ns()
        for ((g, r, x, tree), p, y), (new, r0, got, w) in zip(cases, arr):
            require(r0 == r and new == (g ^ (1 << p)))
            if y != got:
                cost['wrong_delete' if g & (1 << p) else 'wrong_insert'] += 1
                require(mode == 'reuse')
            if mode in ('tree', 'repair'):
                require(verify(new, r, got, w))
        timing[mode+'_audit_ns'] = perf_counter_ns()-audit_t
        if mode == 'repair':
            # All ordered pairs, including repeated toggles and a changed witness.
            second = collections.Counter()
            for st in arr:
                for p in range(9):
                    g2, i, z, t = edited(h, st, p, mode, second)
                    require(verify(g2, i, z, t) and z == oracle(g2, i))
                    count['chain2'] += 1
        policies[mode] = dict(cost)
    require([count[k] for k in ('base','edits','changes','same_step_different_closure','failed_reverse_without_reset','chain2')]
            == [1536, 13824, 3072, 768, 1536, 124416])
    require(policies['tree']['resets'] == 1920 and policies['reuse']['wrong_delete'] == 1536)
    # Independent certificate audit over all possible masks and trees.
    valid = 0
    total = 0
    for g in range(512):
        for i in range(3):
            true = oracle(g, i)
            for w in range(512):
                for x in range(8):
                    total += 1
                    if verify(g, i, x, w):
                        require(x == true)
                        valid += 1
    return dict(totals=dict(count), initial_witness=dict(init), policies=policies,
                cert_audit=dict(possible=total, accepted=valid, wrong_accepted=0))


def nearest(x):
    return math.floor(x + Fraction(1,2))


def numeric(h):
    def recurrence(ys):
        val = 0
        path = [0]
        for t, y in enumerate(ys, 1):
            val = nearest(val + (Fraction(y,10)-val)/(t+1))
            path.append(val)
        return path
    out = collections.Counter()
    for ys in itertools.product(range(21), repeat=3):
        expected = nearest(Fraction(sum(ys),40))
        a = 0
        for t, y in enumerate(ys, 1):
            a = h('update', a, y, 1)
            require(a == 1024*t + sum(ys[:t]))
        require(h('publish', a) == expected)
        out['traces'] += 1
        path = recurrence(ys)
        out['rounded_step_wrong'] += int(path[-1] != expected)
        out['reverse_changed'] += int(path[-1] != recurrence(ys[::-1])[-1])
        for j, y in enumerate(ys):
            b = h('update', a, y, 0)
            require(b == 2048+sum(ys)-y and h('publish', b) == nearest(Fraction(sum(ys)-y, 30)))
            require(h('update', b, y, 1) == a)
            out['single_remove_restore'] += 1
    exact = [49,49,-98]
    naive = [nearest(Fraction(x,100)) for x in exact]
    options = []
    for z in itertools.product((-1,0,1), repeat=3):
        ok = h('feasible', *(1+q for q in z))
        require(ok == int(sum(z)==0 and 10*z[0]>=4))
        if ok:
            options.append([sum((100*i-j)**2 for i,j in zip(z,exact)), list(z)])
    options.sort()
    require(options[0]==[5006,[1,0,-1]] and len(options)==2)
    return dict(stats=dict(out), unit='tenths', order_12_1=recurrence([12,1]), order_1_12=recurrence([1,12]),
                exact_pair='13/30', packed_pair=h('publish', 2061), exact_delta_100=exact, round_delta=naive,
                rounded_protected_sum=sum(naive), representable_27=options, exact_integer_errors=0)




def interleavings(h):
    """All shuffles of two ordered three-phase actors. Requests both bind generation zero."""
    initial = STATE.pack(0,34,0,7,0,0,34)
    A = REQUEST.pack(1,0,1,1,12,0)
    tests = {'distinct': REQUEST.pack(2,0,1,5,1,0), 'alias': REQUEST.pack(1,0,1,5,1,0), 'identical': A}
    out = {}
    for arm, B in tests.items():
        counts = collections.Counter()
        for actor1 in itertools.combinations(range(6),3):
            order = [int(k not in actor1) for k in range(6)]
            commits = {}
            now = initial
            cache = [None,None]
            results = []
            for t, actor in enumerate(order):
                phase = order[:t].count(actor)
                raw = [A,B][actor]
                key, expect, _, p, y, _ = check_req(raw)
                if phase == 0:
                    cache[actor] = now
                elif phase == 1:
                    seq, g, r, x, st, q, w = decode(cache[actor])
                    if seq != expect:
                        cache[actor] = None
                    else:
                        g2, r, new, ww = edited(h,(g,r,x,w),p,'repair',collections.Counter())
                        zz = h('update',st,y,1)
                        cache[actor] = STATE.pack(seq+1,g2,r,new,zz,h('publish',zz),ww)
                        counts['evaluations'] += 1
                else:
                    if key in commits:
                        result = 'duplicate' if commits[key] == raw else 'reuse'
                    elif decode(now)[0] != expect:
                        result = 'stale'
                    else:
                        require(cache[actor] is not None)
                        now = cache[actor]
                        commits[key] = raw
                        result = 'committed'
                    results.append(result)
            require(len(commits)==1 and decode(now)[0]==1)
            require(results==['committed',{'distinct':'stale','identical':'duplicate','alias':'reuse'}[arm]])
            actual = next(iter(commits.values()))
            _,_,_,winner,y,_ = check_req(actual)
            require(decode(now)[1:5] == (34^(1<<winner),0,oracle(34^(1<<winner),0),1024+y))
            counts['orders'] += 1
            counts['would_accept_two_if_only_checked_at_read'] += int(all(o is not None for o in cache))
        require(counts['orders']==20 and counts['would_accept_two_if_only_checked_at_read']==18)
        out[arm] = dict(counts)
    return out

class Denied(ValueError):
    pass


def decode(raw):
    if type(raw) is not bytes or len(raw) != STATE.size:
        raise Denied('state length')
    gen, g, r, x, stamp, q, w = STATE.unpack(raw)
    n, s = divmod(stamp, 1024)
    if not verify(g,r,x,w) or not n <= CAP or not s <= 20*n or q != nearest(Fraction(s,10*(1+n))):
        raise Denied('state invalid')
    return gen, g, r, x, stamp, q, w


def check_req(raw):
    if type(raw) is not bytes or len(raw) != REQUEST.size:
        raise Denied('request length')
    key, expect, op, p, y, target = REQUEST.unpack(raw)
    if not (0 < key < 2**63 and expect < 2**63-1 and target < 2**63):
        raise Denied('identifier')
    if op == 1 and 0 <= p <= 8 and 0 <= y <= 20 and target == 0:
        return REQUEST.unpack(raw)
    if op == 0 and p == y == 0 and 0 < target != key:
        return REQUEST.unpack(raw)
    raise Denied('request shape')


def connect(path):
    c = sqlite3.connect(path, timeout=8, isolation_level=None)
    c.execute('PRAGMA temp_store=MEMORY')
    c.execute('PRAGMA synchronous=FULL')
    return c


def initdb(path):
    c = connect(path)
    try:
        require(c.execute('PRAGMA journal_mode=DELETE').fetchone()[0]=='delete')
        c.execute('CREATE TABLE current(pk INTEGER PRIMARY KEY,state BLOB NOT NULL)')
        c.execute('CREATE TABLE journal(id INTEGER PRIMARY KEY,req BLOB NOT NULL,before BLOB NOT NULL,after BLOB NOT NULL)')
        # 0->1->2
        c.execute('INSERT INTO current VALUES(1,?)',(STATE.pack(0,34,0,7,0,0,34),))
    finally:
        c.close()


def snapshot(path):
    c = connect(path)
    try:
        c.execute('BEGIN')
        raw = c.execute('SELECT state FROM current WHERE pk=1').fetchone()[0]
        rows = c.execute('SELECT id,req,before,after FROM journal').fetchall()
        # Independent, graph by BFS and numeric by rational replay of the full history.
        gen, g, r, x, st, q, w = decode(raw)
        require(gen==len(rows))
        by_gen = sorted(rows, key=lambda row: decode(row[3])[0])
        prior = STATE.pack(0,34,0,7,0,0,34)
        active = {}
        last = None
        for key, req, before, after in by_gen:
            k, expect, op, p, y, target = check_req(req)
            a, old_g, root, _, _, _, _ = decode(before)
            b, new_g, root2, mem, total, pub, t = decode(after)
            require(k==key and prior==before and a==expect and b==a+1 and root==root2)
            if op:
                active[key]=(p,y)
                last = key
            else:
                require(target == last and last in active)
                p, y = active.pop(last)
                last = None
            goal = sum(z for _, z in active.values())
            require(new_g==old_g ^ (1 << p) and mem == oracle(new_g, root))
            require(total==1024*len(active)+goal and pub==nearest(Fraction(goal,10*(len(active)+1))))
            prior = after
        require(prior==raw)
        return raw
    finally:
        c.close()


def submit(path, h, req, fail=0):
    """Local write, visibility and immutable receipt in one SQLite transaction."""
    key, expect, op, p, y, target = check_req(req)
    c = connect(path)
    try:
        c.execute('BEGIN IMMEDIATE')
        now = c.execute('SELECT state FROM current WHERE pk=1').fetchone()[0]
        gen, g, r, x, stats, q, w = decode(now)
        row = c.execute('SELECT req,before,after FROM journal WHERE id=?',(key,)).fetchone()
        if row is not None:
            if row[0] != req:
                raise Denied('reused id')
            require(decode(row[1])[0] == expect and decode(row[2])[0] == expect+1 <= gen)
            c.execute('COMMIT')
            # Receipt identifies the old operation. Return current state, never the old output.
            return 'duplicate', expect+1, now
        if gen != expect:
            raise Denied('stale')
        if op:
            if stats//1024 == CAP:
                raise Denied('full')
        else:
            old = c.execute('SELECT req,before,after FROM journal WHERE id=?',(target,)).fetchone()
            if not old or old[2] != now:
                raise Denied('not latest')
            orig, base, prevop, p, y, prior_target = check_req(old[0])
            if orig != target or not prevop or base+1 != gen:
                raise Denied('not edit')
        new, root, bits, witness = edited(h, (g,r,x,w), p, 'repair',collections.Counter())
        stamp = h('update', stats, y, op)
        pub = h('publish', stamp)
        if not op:
            prev = decode(old[1])
            require(prev[0]+1 == gen and prev[1:6] == (new,root,bits,stamp,pub))
            witness = prev[6]
        data = STATE.pack(gen+1,new,root,bits,stamp,pub,witness)
        decode(data)
        if fail == 1:
            os._exit(71)
        require(c.execute('UPDATE current SET state=? WHERE pk=1 AND state=?',(data,now)).rowcount == 1)
        if fail == 2:
            os._exit(72)
        c.execute('INSERT INTO journal VALUES(?,?,?,?)',(key,req,now,data))
        if fail == 3:
            os._exit(73)
        c.execute('COMMIT')
        if fail == 4:
            os._exit(74)
        return 'committed', gen+1, data
    finally:
        c.close()


def expect_deny(path, h, raw, cause):
    before = snapshot(path)
    try:
        submit(path, h, raw)
    except Denied as ex:
        require(str(ex)==cause and snapshot(path)==before, cause)
        return
    raise AssertionError('accepted invalid operation')


def storage_test(h, base, deps, times):
    import subprocess
    A = REQUEST.pack(1,0,1,1,12,0)
    B = REQUEST.pack(2,0,1,5,1,0)
    alias = REQUEST.pack(1,0,1,5,1,0)
    undo = REQUEST.pack(3,1,0,0,0,1)
    summary = collections.Counter()
    times['submit_and_commit_ns'] = []
    for i in range(12):
        path = base/('duel%d.db'%i)
        initdb(path)
        barrier = threading.Barrier(2)
        def contender(raw):
            barrier.wait(8)
            try:
                return submit(path,h,raw)[0]
            except Denied as ex:
                return str(ex)
        # SQLite serializes the calls to h in the write transaction.
        other = (B,A,alias)[i%3]
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            results = sorted(pool.map(contender, (A, other)))
        rule = ('stale','duplicate','reused id')[i%3]
        require(results == sorted(['committed',rule]))
        require(decode(snapshot(path))[0]==1)
        summary['race_'+rule.replace(' ', '_')] += 1

    path = base/'undo.db'
    initdb(path)
    start = snapshot(path)
    _, g0, one = submit(path,h,A)
    require(decode(one)[1:6] == (32,0,1,1036,1))
    expect_deny(path,h,B,'stale')
    expect_deny(path,h,alias,'reused id')
    expect_deny(path,h,A[:-1],'request length')
    for req in (REQUEST.pack(4,1,1,9,0,0), REQUEST.pack(4,1,1,8,21,0), REQUEST.pack(4,1,3,0,0,0)):
        expect_deny(path,h,req,'request shape')
    expect_deny(path,h,REQUEST.pack(4,1,0,0,0,999),'not latest')
    _, g1, back = submit(path,h,undo)
    require(g0==1 and g1==2 and decode(back)[1:]==decode(start)[1:])
    require(submit(path,h,A)==('duplicate',1,back) and submit(path,h,undo)==('duplicate',2,back))
    expect_deny(path,h,B,'stale')
    expect_deny(path,h,REQUEST.pack(5,2,0,0,0,1),'not latest')
    expect_deny(path,h,REQUEST.pack(6,2,0,0,0,3),'not edit')
    for i in range(CAP):
        req = REQUEST.pack(10+i,2+i,1,i%9,20,0)
        t = perf_counter_ns()
        submit(path,h,req)
        times['submit_and_commit_ns'].append(perf_counter_ns()-t)
    expect_deny(path,h,REQUEST.pack(400,18,1,1,12,0),'full')
    summary['single_denials'] = 11
    summary['replay_after_undo_no_stale_output'] = 2
    summary['after_capacity_rows'] = decode(snapshot(path))[0]
    times['sqlite_file_bytes_after_capacity_close'] = path.stat().st_size

    # Two updates. Replaying a non-idempotent effect after an acknowledgement loss changes both fields.
    once = h('update',0,12,1)
    twice = h('update',once,12,1)
    twice_edge = h('toggle', h('toggle',34,2),2)
    require([once, twice, twice_edge] == [1036,2072,34])
    summary['naive_retry_stamp'] = twice
    summary['naive_retry_restored_removed_edge'] = int(twice_edge==34)
    summary['naive_retry_hidden_by_same_q'] = int(h('publish',once)==h('publish',twice))
    # All 4 failure points on edit and undo in a new Python process.
    points = []
    for op in ('edit','undo'):
        for stage in range(1,5):
            path = base/(op+str(stage)+'.db')
            initdb(path)
            req = A if op=='edit' else undo
            before, expected = (start,one) if op=='edit' else (one,back)
            if op=='undo':
                require(submit(path,h,A)[2]==one)
            cmd = [sys.executable,'-I','-B','-c',
                   'import sys,runpy;runpy.run_path(sys.argv.pop(1),run_name="__main__")',
                   str(ROOT/'witness.py'),str(deps),'--child',str(path),str(stage),req.hex()]
            proc = subprocess.run(cmd,cwd=ROOT,timeout=40,stdin=subprocess.DEVNULL,capture_output=True)
            require(proc.returncode==70+stage, 'child failure %d %s'%(proc.returncode,proc.stderr[-400:]))
            current = snapshot(path)
            require(current==(expected if stage==4 else before))
            status, gid, data = submit(path,h,req)
            require(status==('duplicate' if stage==4 else 'committed') and data==expected)
            require(snapshot(path)==expected and submit(path,h,req)==('duplicate',gid,expected))
            points.append(dict(op=op,point=stage,returncode=proc.returncode,
                               visible_after_exit=int(current==expected),retry=status,
                               evaluations=1+int(stage!=4), generation=gid))
    return dict(totals=dict(summary), process_exits=points,
                bytes=dict(state=STATE.size, without_witness=STATE.size-2, request=REQUEST.size,
                           journal_payload=REQUEST.size+2*STATE.size,
                           journal_without_witness=REQUEST.size+2*(STATE.size-2)))


def main():
    os.umask(0o077)
    deps = Path(sys.argv[1]).resolve()
    count = verify_deps(deps)
    h = Hia(deps)
    if len(sys.argv)>2 and sys.argv[2]=='--child':
        path = Path(sys.argv[3]).resolve()
        require(path.parent.parent==ROOT and path.parent.name.startswith('private-witness-'))
        require(1 <= int(sys.argv[4]) <= 4)
        submit(path,h,bytes.fromhex(sys.argv[5]),int(sys.argv[4]))
        raise AssertionError('missed injection')
    timing = {}
    out = {'v9':dict(modules=count,sha256=h.p.sha256,full_api_checks=h.cross(),
                     backend='hepta.hia_program_runtime._Machine CPU reference interpreter'),
           'graphs':graph(h,timing), 'quantization':numeric(h)}
    out['abstract_concurrency']=interleavings(h)
    out['v9'].update(pre_storage_vm_calls=dict(h.calls),pre_storage_vm_ticks=h.budget,pre_storage_bounded_machines=h.rotations)
    with tempfile.TemporaryDirectory(prefix='private-witness-',dir=ROOT) as tmp:
        out['transactions']=storage_test(h,Path(tmp),deps,timing)
    timing.update(storage_vm_ticks_excluding_children=h.budget-out['v9']['pre_storage_vm_ticks'])
    timing.update(python=sys.version.split()[0],sqlite=sqlite3.sqlite_version)
    for name, obj in [('receipt.json',out),('timing.json',timing)]:
        raw=(json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode('utf8')
        if len(sys.argv)>2 and sys.argv[2]=='--check':
            if name=='receipt.json':
                require((ROOT/name).read_bytes()==raw,'receipt mismatch')
        else:
            with (ROOT/name).open('xb') as f:
                f.write(raw)
        print(name,len(raw),hashlib.sha256(raw).hexdigest())


if __name__=='__main__':
    main()
