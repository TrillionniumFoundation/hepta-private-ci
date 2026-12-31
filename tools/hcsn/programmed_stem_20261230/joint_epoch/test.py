"""CPU-only local experiments. Each test stream and worker uses a disposable directory."""
from pathlib import Path
from itertools import product
from tempfile import TemporaryDirectory
import json
import multiprocessing as mp
import os
import sqlite3
import struct
import subprocess
import sys

if not __debug__:
    raise RuntimeError('enable assertions')
D = Path(__file__).resolve().parent
W = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(D),str(W/'np')]
for var in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[var]='1'
os.environ['TMPDIR']=str(D)
import numpy as np
from runtime import Runtime, TOKEN, CMD, MAGIC, MAX_SEQ, MAX_EPOCH, STATE, durations, request
from book import Book, POINTS, SLOT, SEAL_BYTES, payload
from controls import local, decode, prefer

DOMAIN = b'demo-domain-0001'
CONTEXT = mp.get_context('fork')
Q = ((0,0,0,0),)
BEGIN = ((0,0,2,0),(0,0,3,0))
CANCEL = ((0,0,4,0),)


def reject(fn,*args,**kwargs):
    try:
        fn(*args,**kwargs)
    except (ValueError,sqlite3.DatabaseError):
        return True
    raise AssertionError('expected rejection')


def direct(e,s,m,action,count):
    if action==0 and 1<=count<=4096 and s+count<=MAX_SEQ:
        return e,s+count,m
    if count or e==MAX_EPOCH:
        return None
    if action in (1,2) and not m:
        return e,s,action
    if action==3 and m:
        return e+1,s,0
    if action==4 and (not m or e<MAX_EPOCH-1):
        return e+1,s,m
    return None


def gate_tests(rt):
    accept = refused = 0
    factors = ([0,1,127,MAX_EPOCH-1,MAX_EPOCH],[0,1,MAX_SEQ-4096,MAX_SEQ-1,MAX_SEQ],
               range(3),range(6),[0,1,2,4096,4097])
    probe = rt.gate.invoke
    for e,s,m,action,count in product(*factors):
        token = TOKEN.pack(MAGIC,DOMAIN,e,s,m,bytes(32))
        command = token+CMD.pack(action,count)
        expected = direct(e,s,m,action,count)
        if expected:
            assert probe(token,command)==expected
            accept += 1
        else:
            reject(probe,token,command)
            refused += 1
    token = TOKEN.pack(MAGIC,DOMAIN,9,91,1,bytes(32))
    command = token+CMD.pack(3,0)
    assert probe(token,command)==(10,91,0)
    for i in range(8*len(token)):
        bad = bytearray(command)
        bad[i//8] ^= 1<<(i%8)
        reject(probe,token,bytes(bad))
    for a,b in [(token[:-1],command),(token,command[:-1]),(token,command+b'e'),(token+b'e',command)]:
        reject(probe,a,b)
    return dict(total=accept+refused,accepted=accept,refused=refused,wrong=0,
                mutated_tokens=8*len(token),bad_lengths=4)


def patch_edge(b,e,s):
    # Artificial boundary states, never used to advance any real event stream.
    row = b.inspect()
    frame = row.frame[:40]+struct.pack('<Q',s)+row.frame[48:]
    value = payload(b.domain,e,frame,row.last)
    with b.transaction() as db:
        db.execute('UPDATE entry SET cell=?',(value,))


def edges(root,rt):
    b = Book(root/'edge',rt,DOMAIN).create()
    patch_edge(b,MAX_EPOCH-1,MAX_SEQ-1)
    v,_ = b.apply(b.inspect().token,1)
    reject(b.apply,v,4)
    v,_ = b.apply(v,0,Q)
    assert b.inspect().rank==(MAX_EPOCH-1,MAX_SEQ,1)
    reject(b.apply,v,0,Q)
    v,_ = b.apply(v,3)
    assert b.inspect().rank==(MAX_EPOCH,MAX_SEQ,0)
    for cmd in range(1,5):
        reject(b.apply,v,cmd)
    assert v==b.inspect().token
    return dict(seq=MAX_SEQ,cycle=MAX_EPOCH,overflow_rejected=True,final_undo=True)


def cycles(root,rt):
    b = Book(root/'cycles',rt,DOMAIN).create()
    k,_ = b.apply(b.inspect().token,0,BEGIN)
    parents = [b.inspect()]
    children = []
    for i in range(128):
        assert k==parents[-1].token
        k,_ = b.apply(k,1)
        children.append(b.inspect())
        if i:
            reject(b.apply,children[i-1].token,3)
        k,_ = b.apply(k,3)
        reject(b.apply,parents[-1].token,1)
        parents.append(b.inspect())
    assert len({v.frame for v in parents})==len({v.frame for v in children})==1
    assert len({v.token for v in parents+children})==257
    assert len({v.last for v in parents})>1
    # Without the cycle counter a model- and state-bound token is literally equal.
    assert len({v.token[:24]+v.token[32:] for v in parents})==1
    assert len({v.token[:24]+v.token[32:] for v in children})==1
    # Deliberately reduce the cycle counter to seven bits.
    def weak(v):
        mark = list(TOKEN.unpack(v.token))
        mark[2] %= 128
        return TOKEN.pack(*mark)
    assert weak(parents[0])==weak(parents[128])
    k,_ = b.apply(k,4)
    reject(b.apply,parents[-1].token,1)
    check = Book(root/'independent',rt,b'demo-domain-0002').create()
    check.apply(check.inspect().token,0,BEGIN)
    assert check.inspect().frame==parents[0].frame
    reject(check.apply,parents[0].token,1)
    return dict(cycles=128,unique_frames=2,unique_tokens=257,minimum_additional_bits=8,
                parent_positions=len(parents),parent_aliases_without_cycle=128,
                reduced_7bit_alias=True,late_parent_rejected=128,late_child_rejected=127,
                independent_rejected=True,handoff_rejected_previous=True)


def race_actor(root,rt,barrier,token,command,pipe):
    book = Book(root,rt,DOMAIN)
    assert book.inspect().token==token
    barrier.wait(30)
    try:
        book.apply(token,*command)
        pipe.send(True)
    except ValueError:
        pipe.send(False)
    pipe.close()


def races(root,rt):
    b = Book(root/'race',rt,DOMAIN).create()
    x = b.inspect().token
    batches = [((0,BEGIN),)*4, ((1,()),(2,()),(1,()),(2,())),
               ((0,CANCEL),)*4, ((3,()),)*4, ((1,()),)*4, ((4,()),)*4]
    rows = []
    for commands in batches:
        barrier = CONTEXT.Barrier(len(commands))
        actors = []
        for action in commands:
            parent,child = CONTEXT.Pipe(duplex=False)
            job = CONTEXT.Process(target=race_actor,args=(b.root,rt,barrier,x,action,child))
            job.start()
            child.close()
            actors.append((job,parent))
        votes = []
        for proc,channel in actors:
            proc.join(60)
            assert proc.exitcode==0
            votes.append(channel.recv())
            channel.close()
        assert sum(votes)==1
        action = commands[votes.index(True)]
        assert b.locate(x,*action)=='applied_last'
        reject(b.apply,x,*action)
        x = b.inspect().token
        rows.append(sum(votes))
    final = b.inspect()
    assert final.rank==(2,3,1)
    _,answer = b.apply(x,0,Q)
    assert int(answer[0,0])==2
    return dict(barriers=len(batches),processes=sum(map(len,batches)),winners=rows,
                stale_rejections=sum(map(len,batches))-sum(rows),final_before_query=final.rank,
                cancelled_still_dead=True)


class Stop(Book):
    def point(self,when):
        if when==self.stop_at:
            os._exit(80+POINTS.index(when))


def stop_actor(path,rt,where,token,cmd):
    b = Stop(path,rt,DOMAIN)
    b.stop_at = where
    b.apply(token,*cmd)
    raise AssertionError('expected process exit')


def crashes(root,rt):
    tests = {'event':(0,CANCEL),'promote':(1,()),'undo':(3,()),'handoff':(4,())}
    result = {}
    for label,cmd in tests.items():
        counts = {}
        for i,where in enumerate(POINTS):
            b = Book(root/f'stop-{label}-{i}',rt,DOMAIN).create()
            x,_ = b.apply(b.inspect().token,0,BEGIN)
            if label=='undo':
                x,_ = b.apply(x,1)
            before = b.inspect()
            proc = CONTEXT.Process(target=stop_actor,args=(b.root,rt,where,x,cmd))
            proc.start()
            proc.join(30)
            assert proc.exitcode==80+i
            other = Book(b.root,rt,DOMAIN)
            current = other.inspect()
            status = other.locate(x,*cmd)
            if where=='committed':
                assert status=='applied_last'
                reject(other.apply,x,*cmd)
            else:
                assert status=='unchanged' and current==before
                other.apply(x,*cmd)
            row = other.inspect()
            assert row.rank==direct(*before.rank,cmd[0],len(cmd[1]))
            assert row.last==request(x,*cmd)[1]
            assert other.locate(x,*cmd)=='applied_last'
            reject(other.apply,x,*cmd)
            y,v = other.apply(row.token,0,Q)
            assert int(v[0,0])==(2 if label=='event' else 1)
            assert other.locate(x,*cmd)=='unknown' and y!=row.token
            counts[where] = status
        result[label] = counts
    return result


def detached(book):
    # Capture only with no open transaction. DELETE mode has no committed WAL tail.
    for suffix in ('-wal','-journal'):
        assert not Path(str(book.file)+suffix).exists()
    return book.file.read_bytes()


def restore_cases(root,rt):
    b = Book(root/'restore',rt,DOMAIN).create()
    seed = b.inspect()
    t,_ = b.apply(seed.token,0,BEGIN)
    before = b.inspect()
    image = detached(b)
    t,_ = b.apply(t,1)
    t,_ = b.apply(t,0,CANCEL)
    t,_ = b.apply(t,3)
    target = b.inspect()
    new = detached(b)
    assert target.rank==(1,3,0) and before.rank==(0,2,0)
    reject(b.apply,before.token,0,Q)
    _,actual = b.apply(target.token,0,Q)
    assert int(actual[0,0])==2

    # Only a complete, valid old file at rest. A still-latest external receipt detects this.
    b.file.write_bytes(image)
    assert b.inspect()==before
    reject(b.inspect,floor=target.token)
    reject(b.apply,before.token,0,Q,floor=target.token)
    assert detached(b)==image
    _,wrong = b.apply(before.token,0,Q,floor=seed.token)
    assert int(wrong[0,0])==1
    b.file.write_bytes(new)
    assert b.inspect(floor=target.token)==target

    # Bindings and passive checksums cover damage but cannot establish recency.
    with b.transaction() as db:
        raw = db.execute('SELECT cell FROM entry').fetchone()[0]
        db.execute('UPDATE entry SET cell=?',(raw[:-1]+bytes([raw[-1]^1]),))
    reject(b.inspect)
    b.file.write_bytes(new)
    b.file.rename(b.root/'offline')
    reject(b.inspect)
    assert not b.file.exists()
    (b.root/'offline').rename(b.file)
    reject(Book(b.root,rt,b'demo-domain-0002').inspect)

    # Two divergent valid timelines with the same old prefix. An exact known position
    # detects disagreement at equal rank. A later rank alone is not an ancestry proof.
    b.file.write_bytes(image)
    u,_ = b.apply(before.token,0,CANCEL)
    b.file.write_bytes(image)
    v,_ = b.apply(before.token,0,Q)
    assert u!=v and TOKEN.unpack(u)[2:5]==TOKEN.unpack(v)[2:5]
    reject(b.inspect,floor=u)
    high,_ = b.apply(v,0,Q)
    assert b.inspect(floor=u).token==high
    # A cursor excludes receipt history. Distinct commands may converge.
    b.file.write_bytes(image)
    x,_ = b.apply(before.token,0,((0,0,0,0),))
    a = b.inspect()
    b.file.write_bytes(image)
    y,_ = b.apply(before.token,0,((1,0,0,0),))
    other = b.inspect()
    assert x==y and a.last!=other.last
    assert b.inspect(floor=a.token).last!=a.last
    return dict(stale_rejected_before_restore=True,read_if_not_restored=2,
                restored_with_lagging_floor=1,fresh_floor_rejected_restore=True,
                corrupted_rejected=True,missing_rejected=True,wrong_domain_rejected=True,
                fork_detected_equal_position=True,fork_missed_later_rank=True,
                distinct_last_same_cursor=True)


def oracle(rows,limits):
    states = [0]*64
    result = []
    for c,g,r,dt in rows:
        for i,s in enumerate(states):
            states[i] = local(limits[i//2],s,0,dt)
        t = 2*c+g
        states[t] = local(limits[c],states[t],r,0)
        result.append(prefer(decode(limits[c],states[2*c]),decode(limits[c],states[2*c+1])))
    return result


def exercise(root,rt):
    rng = np.random.default_rng(854061)
    cases = events = reject_count = direct_errors = missed = 0
    limits = [durations(s) for s in rt.weights]
    for i in range(12):
        b = Book(root/f'mixed-{i}',rt,DOMAIN).create()
        token = b.inspect().token
        stream = []
        for action in (0,1,0,3,0,2,0,4,0,3,1,0):
            old = b.inspect()
            batch = []
            if action==0:
                batch = [list(v) for v in BEGIN]+rng.integers(0,[32,2,5,2],(10,4)).tolist()
                if not stream:
                    batch = list(BEGIN)+[(0,0,0,4)]
                stream.extend(batch)
            token,res = b.apply(token,action,batch)
            row = b.inspect()
            assert token==row.token and row.rank==direct(*old.rank,action,len(batch))
            reject(b.apply,old.token,action,batch)
            reject_count += 1
            ref = rt.engine(row.rank[2])
            answer = ref.run(stream)
            assert row.frame==ref.state
            if batch:
                assert np.array_equal(res,answer[-len(batch):])
                direct_class = oracle(stream,limits[row.rank[2]])[-len(batch):]
                direct_errors += int(np.count_nonzero(res[:,0]!=direct_class))
                events += len(batch)
            else:
                assert row.frame[40:]==old.frame[40:] and res is None
            cases += 1
        # An old raw frame survives the return to the original program.
        toy = Book(root/f'raw-{i}',rt,DOMAIN).create()
        k,_ = toy.apply(toy.inspect().token,0,BEGIN)
        saved = toy.inspect()
        k,_ = toy.apply(k,1)
        k,_ = toy.apply(k,0,CANCEL)
        k,_ = toy.apply(k,3)
        reject(toy.apply,saved.token,0,Q)
        _,correct = toy.apply(k,0,Q)
        unguarded = rt.engine(0)
        unguarded.state = saved.frame
        wrong = unguarded.run(Q)
        assert int(wrong[0,0])==1 and int(correct[0,0])==2
        missed += 1
    assert direct_errors==0
    return dict(episodes=12,commands=cases,events=events,replayed_refused=reject_count,
                wrong_fresh_replay=0,wrong_same_information_direct=direct_errors,
                unguarded_accepts_after_cancel=missed,guarded_old_accepts=0)


def worker(root,disk):
    root = Path(root).resolve()
    assert root.parent==D and root.name.startswith('.epoch-')
    entry = json.loads(sys.stdin.buffer.read())
    with TemporaryDirectory(dir=root) as build:
        rt = Runtime(W,Path(build),disk)
        b = Book(root/'restart',rt,DOMAIN)
        current = b.inspect()
        for token in entry['stale']:
            reject(b.apply,bytes.fromhex(token),0,Q)
        assert current.token.hex()==entry['current']
        prior = current.token
        if entry['mode']=='finish':
            current_key,observed = b.apply(prior,0,Q)
            assert int(observed[0,0])==1
            current_key,_ = b.apply(current_key,0,CANCEL)
            current_key,_ = b.apply(current_key,3)
            current_key,_ = b.apply(current_key,1)
            reject(b.apply,prior,0,Q)
        else:
            current_key,_ = b.apply(prior,4)
            reject(b.apply,prior,0,Q)
        current_key,observed = b.apply(current_key,0,Q)
        assert int(observed[0,0])==2
        print(json.dumps(dict(entered=current.rank,left=b.inspect().rank,
                              stale_refused=len(entry['stale'])+1,after_cancel=2)))


def restart(root,rt,disk):
    b = Book(root/'restart',rt,DOMAIN).create()
    history = [b.inspect().token]
    x,_ = b.apply(history[0],0,BEGIN+((0,0,0,4),))
    history.append(x)
    x,_ = b.apply(x,1)
    result = []
    for stage in ('finish','handoff'):
        record = dict(stale=[s.hex() for s in history],current=x.hex(),mode=stage)
        command = [sys.executable,'-IB',str(D/'test.py'),str(W),'--worker',str(root)]
        if disk:
            command.append('--disk')
        raw = subprocess.check_output(command,input=json.dumps(record).encode())
        report = json.loads(raw)
        result.append(report)
        history.append(x)
        x = b.inspect().token
        assert list(b.inspect().rank)==report['left']
    assert result[0]['entered']==[0,3,1] and result[-1]['left']==[2,7,1]
    return result


def run(disk):
    with TemporaryDirectory(prefix='.epoch-',dir=D) as td:
        root = Path(td)
        rt = Runtime(W,root,disk)
        result = dict(runtime=rt.info,slot_bytes=SLOT.size+SEAL_BYTES,token_bytes=TOKEN.size)
        result['gate_tests'] = gate_tests(rt)
        for test in (edges,cycles,races,crashes,restore_cases,exercise):
            result[test.__name__] = test(root,rt)
        result['restarts'] = restart(root,rt,disk)
        return result


if __name__=='__main__':
    disk = '--disk' in sys.argv[2:]
    if '--worker' in sys.argv:
        worker(sys.argv[3],disk)
    else:
        print(json.dumps(run(disk),sort_keys=True,indent=1))
