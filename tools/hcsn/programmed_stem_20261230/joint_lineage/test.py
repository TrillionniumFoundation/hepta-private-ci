"""Disposable synthetic streams. Each witness read or vote runs in an independent child."""
from pathlib import Path
from itertools import product
from tempfile import TemporaryDirectory
from hashlib import sha256
import os
import sys
import json
import sqlite3
import subprocess

if not __debug__:
    raise RuntimeError('assertions required')
D = Path(__file__).resolve().parent
W = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(D),str(W/'np')]
for var in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[var]='1'
os.environ['TMPDIR']=str(D)
from lineage import (Runtime, Stream, DOMAIN, CTX, PHASES, read_node, origin, encode, consume,
                     live_token, floor_check, witness, VoteInterrupted, TOKEN, SLOT, SEAL_BYTES)
from runtime import request, durations
from controls import local, decode, prefer

Q0 = (0,((0,0,0,0),))
Q1 = (0,((1,0,0,0),))
BEGIN = (0,((0,0,2,0),(0,0,3,0)))
CANCEL = (0,((0,0,4,0),))
UP = (1,())
BACK = (3,())
HAND = (4,())


def reject(fn,*args):
    try:
        fn(*args)
    except (ValueError,sqlite3.DatabaseError,OSError):
        return
    raise AssertionError('unwanted acceptance')


def epoch_token(node):
    return live_token(DOMAIN,node.rank[0],node.frame)


def propose(rt,data,cmd):
    op,receipt = encode(read_node(DOMAIN,data).token,*cmd)
    child,y = consume(rt,DOMAIN,data,op)
    assert receipt==read_node(DOMAIN,child).last
    return data,op,child,y


def snapshot(s):
    for tail in ('-journal','-wal'):
        assert not Path(str(s.main)+tail).exists()
    return s.main.read_bytes(),(s.vote/'head').read_bytes()


def replace(s,image):
    # Only closed, disposable test files. No live writer may be running.
    a,b = image
    s.main.write_bytes(a)
    (s.vote/'head').write_bytes(b)


def variants(root,rt):
    # For fixed depth, one bit per binary query is both necessary and sufficient.
    levels = [[(origin(rt,DOMAIN),0)]]
    for _ in range(8):
        children = []
        for old,value in levels[-1]:
            for bit,cmd in enumerate((Q0,Q1)):
                _,_,node,y = propose(rt,old,cmd)
                assert y[0]==2
                children.append((node,2*value+bit))
        levels.append(children)
    outputs,full,oldst,frames,code = set(),set(),set(),set(),set()
    for old,value in levels[-1]:
        _,_,node,y = propose(rt,old,Q0)
        current = read_node(DOMAIN,node)
        # Complete legacy Book row after a common final query, including the old last request.
        before = read_node(DOMAIN,old)
        legacy_last = request(epoch_token(before),*Q0)[1]
        oldst.add((epoch_token(current),current.frame,legacy_last))
        outputs.add(y)
        frames.add(current.frame)
        full.add(current.token)
        code.add(value)
    assert len(outputs)==len(oldst)==len(frames)==1
    assert len(full)==len(code)==256
    exact = {2**i-1+code for i,group in enumerate(levels) for _,code in group}
    all_tips = {read_node(DOMAIN,x).token[-32:] for group in levels for x,_ in group}
    assert len(exact)==len(all_tips)==511
    # The compact exact code can itself be the checker for this restricted tree.
    equiv = small = 0
    for x,y in product(range(256),repeat=2):
        if x!=y:
            equiv += 1
            small += int((x%128)==(y%128))
    return dict(depth=8,paths=len(code),with_common_query_legacy_rows=len(oldst),
                new_heads=len(full),ordered_different_pairs=equiv,ordered_seven_bit_aliases=small,
                fixed_bits=8,all_depths_positions=len(exact),variable_bits=9)


def forks(root,rt):
    main = Stream(root/'live',rt).create()
    other = Stream(root/'detached',rt).create()
    a,_ = main.apply(main.inspect().token,*BEGIN)
    second,_ = other.apply(other.inspect().token,*BEGIN)
    assert a==second
    p0,v0 = snapshot(main)
    b,_ = main.apply(a.token,*CANCEL)
    p1,v1 = snapshot(main)
    r,_ = other.apply(second.token,*Q0)
    r,_ = other.apply(r.token,*Q0)
    forked,_ = snapshot(other)
    floor_check(epoch_token(r),epoch_token(b))
    source = rt.engine(0)
    source.state = r.frame
    wrong = int(source.run(Q0[1])[0,0])
    source.state = b.frame
    correct = int(source.run(Q0[1])[0,0])
    assert (wrong,correct)==(1,2)
    for image in ((p0,v1),(p1,v0),(forked,v1)):
        replace(main,image)
        reject(main.inspect)
        reject(main.recover)
        reject(main.apply,b.token,*Q0)
    replace(main,(p0,v0))
    assert main.inspect()==a
    old_result = main.apply(a.token,*Q0)[1][0]
    assert old_result==1
    # Two resets to an observationally identical state, different last requests.
    replace(main,(p0,v0))
    x,_ = main.apply(a.token,*Q0)
    x,_ = main.apply(x.token,*Q0)
    left = snapshot(main)
    replace(main,(p0,v0))
    y,_ = main.apply(a.token,*Q1)
    y,_ = main.apply(y.token,*Q0)
    right = snapshot(main)
    assert epoch_token(x)==epoch_token(y) and x.frame==y.frame and x.token!=y.token
    floor_check(epoch_token(x),epoch_token(y))
    reject(main.apply,x.token,*Q0)
    replace(main,(left[0],right[1]))
    reject(main.inspect)
    reject(main.recover)
    replace(main,left)
    assert main.inspect()==x
    # This is the same information available to the witness after a joint rollback.
    return dict(primary_older_rejected=True,witness_older_rejected=True,
                later_fork_legacy_floor_accepted=True,later_fork_new_rejected=True,
                later_fork_wrong=wrong,correct=correct,equal_frame_equal_time=True,
                converged_inputs_same_legacy=True,converged_wrong_ticket_rejected=True,
                converged_cross_pair_rejected=True,dual_rollback_wrong=old_result)


def transaction_actor(folder,rt,token,cmd,where,repair=False):
    s = Stream(folder,rt)
    try:
        if repair:
            s.recover(where)
        else:
            s.apply(token,*cmd,mode=where)
    except VoteInterrupted:
        # The application got no decision. Simulate losing this process too.
        os._exit(70+PHASES.index(where))
    raise AssertionError('halt not observed')


def halt(s,token,cmd,where,repair=False):
    actor = CTX.Process(target=transaction_actor,args=(s.root,s.runtime,token,cmd,where,repair))
    actor.start()
    actor.join(40)
    assert actor.exitcode==70+PHASES.index(where)


def interruptions(root,rt):
    rows = {}
    for name,cmd in [('event',CANCEL),('upgrade',UP),('undo',BACK),('handoff',HAND)]:
        rows[name] = []
        for j,phase in enumerate(PHASES):
            s = Stream(root/f'crash-{name}-{j}',rt).create()
            previous,_ = s.apply(s.inspect().token,*BEGIN)
            if name=='undo':
                previous,_ = s.apply(previous.token,*UP)
            old = s._row()[0]
            _,_,after,reply = propose(rt,old,cmd)
            halt(s,previous.token,cmd,phase)
            if phase in PHASES[2:-1]:
                reject(s.inspect)
                reject(s.apply,previous.token,*cmd)
            recovered,decision = Stream(s.root,rt).recover()
            expected = 'clean' if phase in ('computed','stage_open','published') else (
                'complete' if j>=PHASES.index('tip_swapped') else 'discard')
            assert decision==expected
            if j>=PHASES.index('tip_swapped'):
                assert recovered==s.node(after)
                reject(s.apply,previous.token,*cmd)
            else:
                assert recovered==previous
                new,y = s.apply(previous.token,*cmd)
                assert new==s.node(after) and y==reply
            assert s.recover()==(s.node(after),'clean')
            rows[name].append(decision)
    extra = []
    for pending,repair in product(('staged','voted'),('publish_open','published')):
        s = Stream(root/(pending+'-'+repair),rt).create()
        n = s.inspect()
        halt(s,n.token,BEGIN,pending)
        halt(s,n.token,BEGIN,repair,True)
        node,decision = s.recover()
        assert node.rank==(0,2 if pending=='voted' else 0,0)
        extra.append([pending,repair,decision])
    return dict(order=PHASES,outcomes=rows,second_interruption=extra,operations=36)


def race_worker(folder,rt,mode,token,cmd,params,barrier,channel):
    s = Stream(folder,rt)
    barrier.wait(30)
    try:
        if mode=='apply':
            s.apply(token,*cmd)
            channel.send('won')
        elif mode=='recover':
            channel.send(s.recover()[1])
        else:
            witness(s.vote,rt,DOMAIN,'advance',params)
            channel.send('won')
    except ValueError:
        channel.send('rejected')
    channel.close()


def compete(s,mode,token,commands):
    barrier = CTX.Barrier(len(commands))
    actors = []
    for cmd in commands:
        params = propose(s.runtime,s._row()[0],cmd) if mode=='CAS' else None
        parent,child = CTX.Pipe(duplex=False)
        actor = CTX.Process(target=race_worker,args=(s.root,s.runtime,mode,token,cmd,params,barrier,child))
        actor.start()
        child.close()
        actors.append((actor,parent))
    votes = []
    for proc,conn in actors:
        proc.join(60)
        assert proc.exitcode==0
        votes.append(conn.recv())
        conn.close()
    return sorted(votes)


def races(root,rt):
    s = Stream(root/'race',rt).create()
    trials = []
    for cmds in ([Q0,Q1,Q0,Q1],[UP,(2,()),UP,(2,())],[BACK]*4):
        t = s.inspect()
        outcomes = compete(s,'apply',t.token,cmds)
        assert outcomes==['rejected']*3+['won']
        trials.append(outcomes)
    halt(s,s.inspect().token,BEGIN,'voted')
    repaired = compete(s,'recover',None,[None]*4)
    assert repaired==['clean']*3+['complete']
    s.inspect()
    # Independent CAS-only race deliberately omits the primary stage.
    other = Stream(root/'direct-race',rt).create()
    raw = compete(other,'CAS',None,[Q0,Q1,Q0,Q1])
    assert raw==['rejected']*3+['won']
    reject(other.recover)
    return dict(writers=trials,repairs=repaired,independent_cas=raw,
                unstaged_independent_advance_unrecoverable=True)


def tiny(root,rt):
    from lineage import expand,binary_command
    states = []
    for i in range(255):
        code = bytes([i])
        version = expand(code,rt,DOMAIN)
        states.append(version)
        if i:
            p,bit = divmod(i-1,2)
            parent = states[p]
            assert consume(rt,DOMAIN,parent,binary_command(bit))[0]==version
    assert len(set(states))==255
    assert len({read_node(DOMAIN,v).token for v in states})==255
    # Exercise actual one-byte persistence and eight successive independent reads.
    s = Stream(root/'small',rt,compact=True).create()
    path = s.vote/'head'
    code = 0
    current = s.inspect()
    for i,cmd in enumerate((Q0,Q1,Q0,Q1,Q1,Q1,Q0)):
        current,_ = s.apply(current.token,*cmd)
        code = 2*code+1+int(cmd==Q1)
        assert path.read_bytes()==bytes([code])
        assert s.inspect()==current==s.node(states[code])
        if i==1:
            # The compact domain cannot represent a promotion.
            reject(s.apply,current.token,*UP)
            assert s.recover()==(current,'discard')
    reject(s.apply,current.token,*Q0)
    assert s.recover()==(current,'discard')
    path.write_bytes(bytes([255]))
    reject(s.inspect)
    path.write_bytes(bytes([code-1]))
    reject(s.recover)
    path.write_bytes(bytes([code]))
    assert s._row()[0]==expand(path.read_bytes(),rt,DOMAIN)
    return dict(max_depth=7,positions=len(states),legal_edges=254,saved_bytes=path.stat().st_size,
                unrepresentable_refused=True,overflow_refused=True,wrong_prefix_refused=True,
                all_distinct=True)


def failures(root,rt):
    s = Stream(root/'faults',rt).create()
    p0,v0 = snapshot(s)
    assert len(v0)==32
    vote = s.vote/'head'
    old = s._row()[0]
    a = propose(rt,old,BEGIN)
    b = propose(rt,old,Q0)
    # All inputs are local synthetic commands. The witness re-evaluates the transition.
    wrong = [(old,a[1],b[2],a[3]),(old,a[1],a[2],b[3]),
             (old,a[1],a[2],a[3][:-1]),(old,a[1]+b'\x00',a[2],a[3]),
             (old,a[1][:-1],a[2],a[3]),(old,b[1],a[2],a[3]),
             (b[2],a[1],a[2],a[3])]
    for record in wrong:
        reject(witness,s.vote,rt,DOMAIN,'advance',record)
        assert snapshot(s)==(p0,v0)
    vote.rename(s.vote/'offline')
    reject(s.inspect)
    reject(s.recover)
    assert not vote.exists()
    (s.vote/'offline').rename(vote)
    for raw in (v0[:-1],bytes(32),v0+b'X'):
        vote.write_bytes(raw)
        reject(s.recover)
    vote.write_bytes(v0)
    x = s.inspect()
    halt(s,x.token,BEGIN,'voted')
    staged,confirmed = snapshot(s)
    assert confirmed!=v0
    with s.db() as db:
        db.execute('UPDATE stream SET proposal=?',(b[1],))
    reject(s.recover)
    replace(s,(staged,confirmed))
    assert s.recover()[1]=='complete'
    # If the one new vote disappears before the primary finishes, recovery
    # cannot distinguish this combination from an ordinary pre-vote interruption.
    replace(s,(staged,v0))
    after,mode = s.recover()
    assert mode=='discard' and after==x
    return dict(steady_bytes=len(v0),transient_head_files_bytes=64,invalid_transitions=len(wrong),
                missing_refused=True,damaged_heads_refused=3,staged_mismatch_refused=True,
                lost_only_new_vote_loses_unacknowledged_intent=True)


def direct(stream,limits):
    states = [0]*64
    results = []
    for c,g,r,dt in stream:
        for i,v in enumerate(states):
            states[i] = local(limits[i//2],v,0,dt)
        slot = 2*c+g
        states[slot] = local(limits[c],states[slot],r,0)
        results.append(prefer(decode(limits[c],states[2*c]),decode(limits[c],states[2*c+1])))
    return results


def controls(root,rt):
    import numpy as np
    rng = np.random.default_rng(901228)
    s = Stream(root/'controls',rt).create()
    node = s.inspect()
    events = []
    operations = arrivals = 0
    for action in [0,1,0,3,0,2,0,4,0,3]*2:
        rows = rng.integers(0,[32,2,5,2],(24,4)).tolist() if not action else []
        events.extend(rows)
        old = node
        node,y = s.apply(node.token,action,rows)
        reject(s.apply,old.token,action,rows)
        ref = rt.engine(node.rank[2])
        whole = ref.run(events)
        assert node.frame==ref.state
        if rows:
            answers = direct(events,durations(rt.weights[node.rank[2]]))
            assert y==whole[-len(rows):].tobytes()
            assert list(y[::5])==answers[-len(rows):]
            arrivals += len(rows)
        else:
            assert y==b'' and node.frame[40:]==old.frame[40:]
        operations += 1
    return dict(operations=operations,events=arrivals,wrong_direct=0,wrong_hia=0,late_refused=operations)


def worker(root,disk):
    root = Path(root).resolve()
    assert root.parent==D and root.name.startswith('.lineage-')
    with TemporaryDirectory(dir=root) as source:
        rt = Runtime(W,Path(source),disk)
        s = Stream(root/'restart',rt)
        reject(s.inspect)
        current,how = s.recover()
        assert current.rank==(0,2,1) and how=='complete'
        current,_ = s.apply(current.token,*CANCEL)
        current,_ = s.apply(current.token,*BACK)
        current,output = s.apply(current.token,*Q0)
        assert output[0]==2
        print(json.dumps(dict(recovered=how,rank=current.rank,read=int(output[0]))))


def restart(root,rt,disk):
    s = Stream(root/'restart',rt).create()
    node,_ = s.apply(s.inspect().token,*BEGIN)
    halt(s,node.token,UP,'tip_swapped')
    cmd = [sys.executable,'-IB',str(D/'test.py'),str(W),'--worker',str(root)]
    if disk:
        cmd.append('--disk')
    report = json.loads(subprocess.check_output(cmd))
    assert list(s.inspect().rank)==report['rank']
    reject(s.apply,node.token,*Q0)
    return report


def main(disk):
    with TemporaryDirectory(prefix='.lineage-',dir=D) as tmp:
        root = Path(tmp)
        rt = Runtime(W,root,disk)
        result = dict(gate=rt.info['gate']['core'],disk=disk,token_bytes=TOKEN.size,
                      active_bytes=SLOT.size+SEAL_BYTES,
                      pending_bytes=[16,16+4096*8])
        for fn in (variants,forks,interruptions,races,tiny,failures,controls):
            result[fn.__name__] = fn(root,rt)
        result['restart'] = restart(root,rt,disk)
    return result


if __name__=='__main__':
    disk = '--disk' in sys.argv
    if '--worker' in sys.argv:
        worker(sys.argv[3],disk)
    else:
        print(json.dumps(main(disk),sort_keys=True,indent=1))
