"""Deterministic regression. Input is the work root from joint_noisy, not a data corpus."""
import json
import os
import sys
import tempfile
from collections import Counter
from dataclasses import replace
from itertools import combinations
from pathlib import Path

import numpy as np

D = Path(__file__).resolve().parent
E = D.parent
sys.path.insert(0,str(D))
from native import Kernel, Live, Page, Probe, Trace, sha, request, HEADER, CLASSES

PINS = {
    'joint_noisy/policy.py':'5d2f62591e5df627bcd461f652fb0e6b32403da88486a8b66c8e6b32e0e53e17',
    'joint_noisy/robust.py':'a28b03f759cf4d3f042dc58889fc0d04cb62cdf5ff7407dc754131f2b287cb7e',
    'joint_noisy/WRITE.json':'3a76f4733e631aa1a320e9216761229d63b94fa5a16eec2ed889dd7baf320008',
    'joint_noisy/REPLAY.json':'297fa4a80aea30f01d66356cab684df510ef47b14b8cf69d94c1714aa69586d5',
    'joint_noisy/ENUMERATION.json':'0e7578d53830fd98cf147492dd9066a322f5b1cd00caac0f5610499ae6c9dda2',
    'joint_noisy/DENSE.json':'5aeff23c0f22bc63b4b2d804c1befd67381d3eb2105855268b54c2b5ddbde865',
    'joint_expiry/field.py':'0ded283b16abce3812086f5536ab400a52e0cc57f4f29f391a3904919c7ba1a8',
    'joint_expiry/host.py':'6ee2cca3799c8ae5e63698a6df2f3d073576c20f8082bf68f06cb2251617abe5',
    'joint_replay/operator_edit.py':'9d8fd64a0764933558d18e5bb14deb1f94b95beb46cf971138aecd6fb1a56fb5',
    'joint_consumers/archive.py':'ae4b53ed4dcaaede7f9c2a852b2f608a3b384416fefbaadb9ed477fc10c8571a'}
if not __debug__:
    raise RuntimeError('tests require assertions')
for path, digest in PINS.items():
    assert sha((E/path).read_bytes()) == digest
sys.path[:0] = [str(E/'joint_noisy'), str(E/'joint_replay')]
from robust import Robust, evolve
from field import Probe as OldProbe, Trace as OldTrace
from host import Hidden


def saved(name):
    return json.loads((E/'joint_noisy'/(name+'.json')).read_bytes())


def pages(work,kernel):
    data = saved('WRITE')['rounds']
    assert [r['round'] for r in data] == list(range(9))
    result = [Page(kernel,(work/'expiry'/f'robust{i}.u8').read_bytes(),i+5,row['bits'])
              for i,row in enumerate(data)]
    last = Page(kernel,(work/'expiry/robust_dense.u8').read_bytes(),13,saved('DENSE')['bits'])
    assert result[-1].raw == last.raw
    result[-1] = last
    return result


def reference(page):
    return Robust(np.frombuffer(page.raw,'u1').reshape(2560,28),page.epoch)


def ancestor_streams(model, floating, host):
    # Same stream as the frozen replay. Only the current receipt is sent to each new reader.
    rng = np.random.default_rng(6218056)
    seq = []
    for c in range(32):
        st = model.initial()
        sign = age = 0
        stream = []
        for j in range(48):
            x = rng.uniform(-1,1,32)
            x[0] = int(rng.choice([-1,0,1],p=[.12,.76,.12]))
            dt = int(rng.choice([0,1,2,3,9,15,16,1074,1075,1000000]))
            y, st, _ = model.step(x,st,elapsed=dt,native=floating)
            pulse = (-1,1,0)[int(np.argmax(y[20:24]))] if st.receipt_cursor == j else 0
            assert pulse == x[0]
            if pulse:
                age, sign = 0, pulse
            else:
                age += dt
            stream.append((pulse,dt,host.score(c,age,sign)))
        seq.append(stream)
    return seq


def compare_episode(page,old,c,floating,seq,stats,counts=None):
    reader = Trace(page,c)
    baseline = OldTrace(old,c,floating)
    pulse = age = 0
    _, index, *_ = page.state(c)
    lo, hi = index % 16, index // 16
    for j,(obs,dt,target) in enumerate(seq,1):
        if obs:
            age, pulse = 0, obs
        elif pulse:
            age += dt
        v, scores, binary = reader.step(page,c,j,obs,dt,bits=True)
        assert reader.state == (min(age,1075),{0:0,-1:1,1:2}[pulse],j)
        prev = baseline.step(old,c,obs,dt)
        exact = (2 if not pulse or age > hi else 3 if age > lo else int(pulse > 0))
        assert exact == prev == v
        truth = baseline.w @ np.r_[baseline.z,1.]
        assert np.array_equal(np.asarray(binary,dtype='<u8'),truth.view('<u8'))
        stats['identical_binary64'] += 1
        reproduction = np.array(scores,dtype='f8') / (1<<40)
        err = float(np.max(np.abs(truth-reproduction)))
        assert err <= 2.**-21 and (age > 20 or err == 0)
        stats['max_score_error'] = max(stats['max_score_error'],err)
        stats['exact_q40' if not err else 'different_q40'] += 1
        stats['decisions'] += 1
        stats['cold_steps'] += int(not pulse)
        if counts is not None:
            counts[0 if target == v else 1 if v == 3 else 2] += 1


def replay(cells,model,floating):
    host = Hidden()
    seq = ancestor_streams(model,floating,host)
    stages, writes = [], []
    stats = Counter()
    live = Live(cells[0])
    for i,page in enumerate(cells):
        old = reference(page)
        assert page.version == old.version and live.snapshot().raw == page.raw
        grid, stream = [0]*3,[0]*3
        feedback, shadow = [], []
        for c in range(32):
            node, index, cmd, z, o, k, ordinal = page.state(c)
            assert (cmd,z,o) == old.state(c) and index == old.index(c)
            assert node == (int(old.words[1260+c]) & 255)
            assert (k,ordinal) == (cmd&15,8-(cmd>>20))
            q = page.ask(c)
            if q is None:
                assert old.ask(c) is None
            else:
                oq = OldProbe(q.parent,q.epoch,c,q.age)
                assert old.ask(c) == oq
                _, truth = host.respond(oq)
                bit = truth != (c%6 == i)
                feedback.append((q,bit))
                shadow.append((oq,bit))
            compare_episode(page,old,c,floating,seq[c],stats,stream)
            for sign in (-1,1):
                run = [(sign if not t else 0,int(t>0),host.score(c,t,sign)) for t in range(32)]
                compare_episode(page,old,c,floating,run,stats,grid)
        assert grid[2] == stream[2] == 0
        stages.append(dict(epoch=page.epoch,grid=grid,stream=stream))
        assert len(feedback) == saved('WRITE')['rounds'][i]['remaining']
        if i == len(cells)-1:
            assert not feedback
            break
        child = live.apply(live.snapshot(),feedback)
        assert child.raw == evolve(old,shadow).bits.tobytes() == cells[i+1].raw
        assert page.evolve(reversed(feedback)).raw == child.raw
        delta = np.bitwise_xor(np.frombuffer(page.raw,'u1'),np.frombuffer(child.raw,'u1')).reshape(2560,28)
        changed = np.flatnonzero(delta.any(axis=1))
        legal = {1024+slot+q.context for q,_ in feedback for slot in (800,1260)}
        assert set(changed) <= legal and not delta[:,8:].any()
        row = saved('WRITE')['rounds'][i+1]
        assert int(delta.sum()) == row['logicalChanges'] and len(feedback) == row['observations']
        writes.append(dict(epoch=child.epoch,bits_changed=int(delta.sum()),rows_changed=len(changed),
                           observations=len(feedback),sha256=child.digest))
    prior = saved('REPLAY')
    assert stages == prior['stages'] and cells[-1].version == prior['version']
    assert floating.calls == prior['hia']
    return dict(stages=stages,writes=writes,metrics=stats,reference_hia_calls=floating.calls,
                dense_last=cells[-1].digest,first=cells[0].digest,queries=32*len(cells))


def native_grid(p,old,c):
    # Only real cells are used. Evaluate every representable saturated age and both signs.
    width = 1076
    age = np.arange(width,dtype='<i4')
    result = np.empty((width,12),dtype='<u8')
    rounded = 0
    w = old.weights(c).astype('<f8')
    for wire in (1,2):
        for i in range(width):
            cmd = request(p.epoch,p.version,c,2,0,i,2,1,0,wire)
            result[i] = p.kernel.run(p.model,cmd)[9:]
        residual = np.zeros((3,width),dtype='<f8')
        residual[2] = 1
        residual[wire-1] = np.ldexp(1.,-age)
        reference_scores = np.ascontiguousarray((w@residual).T)
        assert np.array_equal(result[:,0],age) and np.all(result[:,1] == wire)
        assert np.all(result[:,2] == 2)
        assert np.array_equal(result[:,3],reference_scores.argmax(1))
        assert np.array_equal(result[:,8:],reference_scores.view('<u8'))
        error = np.abs(result[:,4:8].astype('f8')/(1<<40)-reference_scores)
        assert error.max() == 2.**-21 and not error[:21].any()
        rounded += int((error.max(1)>0).sum())
    return rounded


def all_nodes(root, floating):
    # All Boolean prefixes, including every distinct route to a shared policy node.
    todo = [(root,[])]
    reached = set()
    edges = set()
    stats, leaves = Counter(),Counter()
    prefixes = empty_gaps = rounded = 0
    while todo:
        p,path = todo.pop()
        prefixes += 1
        node,index,cmd,z,o,k,ordinal = p.state(0)
        assert ordinal == len(path) == 8-(cmd>>20)
        expected = [0,0]
        for d in range(16):
            lies = sum((d>=q) != b for q,b in path)
            if lies <= 1:
                expected[lies] |= 1 << d
        assert [z,o] == expected and not (z&o)
        possible = [d for d in range(16) if ((z|o)>>d)&1]
        assert index == min(possible) + 16*max(possible)
        old = reference(p)
        assert (cmd,z,o) == old.state(0) and index == old.index(0)
        if node not in reached:
            reached.add(node)
            rounded += native_grid(p,old,0)
            empty_gaps += int(len(possible) != max(possible)-min(possible)+1)
            for sign in (-1,1):
                run = [(0,1000000,None),(sign,1000000,None)]
                last = 0
                for t in (*range(1,23),31,1074,1075,1000000):
                    run.append((0,t-last,None))
                    last = t
                # Reset over a stale pulse, allow zero elapsed time, change sign.
                run.extend([(-sign,0,None),(0,0,None),(sign,1,None)])
                compare_episode(p,old,0,floating,run,stats)
        query = p.ask(0)
        if k:
            assert query and query.age == k and 1 <= k <= 15 and len(possible) > 1
            for bit in (False,True):
                child = p.evolve([(query,bit)])
                target = ((cmd>>(12 if bit else 4))&255)-1
                assert 0 <= target < 135 and child.state(0)[0] == target
                edges.add((node,target,bit))
                todo.append((child,path+[(k,bit)]))
        else:
            assert query is None and len(possible) == 1
            leaves[str(len(path))] += 1
    assert reached == set(range(135))
    ideal = dict(nodes=len(reached),leaves=dict(leaves))
    assert ideal == saved('ENUMERATION')['ideal']
    return dict(**ideal,branches=len(edges),prefixes=prefixes,nonconvex_nodes=empty_gaps,
                metrics=stats,all_ages=dict(cases=2*1076*len(reached),different_q40=rounded,
                different_binary64=0,classification_errors=0))


def all_deadlines(root):
    outcomes, pairs, correct, plans = Counter(),Counter(),Counter(),Counter()
    failures = {}
    steps = 0
    for d in range(16):
        for flip in [()] + [(j,) for j in range(8)] + list(combinations(range(8),2)):
            c = d
            p = root
            history = []
            for j in range(8):
                query = p.ask(c)
                if query is None:
                    break
                assert query.ordinal == j
                bit = (d >= query.age) != (j in flip)
                child = p.evolve([(query,bit)])
                history.append([query.age,bit])
                _,index,_,z,o,_,_ = child.state(c)
                actual_errors = sum(f <= j for f in flip)
                if actual_errors <= 1:
                    assert (z if not actual_errors else o) & (1<<d)
                    assert index%16 <= d <= index//16
                else:
                    assert not ((z|o)&(1<<d))
                p = child
                steps += 1
            assert p.ask(c) is None
            _,index,_,_,_,_,_ = p.state(c)
            k = index%16
            assert k == index//16
            plans[len(flip)] += 1
            if len(flip) < 2:
                assert k == d
            # A scheduled error after early termination is not a second actual error.
            if flip and flip[-1] >= len(history):
                continue
            outcomes[len(flip)] += 1
            if len(flip) <= 1:
                correct[str(len(history))] += 1
            else:
                direction = 'higher' if k > d else 'lower' if k < d else 'correct'
                pairs[direction] += 1
                # The first age where the true and learned cutoffs disagree.
                age = min(d,k)+1
                reader = Trace(p,c)
                reader.step(p,c,1,1,0)
                v, _ = reader.step(p,c,2,0,age)
                truth = 1 if age <= d else 2
                assert v != truth
                failures.setdefault(direction,dict(actual=d,learned=k,history=history,
                        flips_zero_based=list(flip),positive_age=age,
                        expected=CLASSES[truth],observed=CLASSES[v]))
    result = dict(valid=dict(correct),doubleError=dict(pairs),transitions=steps)
    assert result == saved('ENUMERATION')['real']
    return dict(**result,plans=dict(plans),actually_reached=dict(outcomes),
                counterexamples=failures)


def guards(cells):
    p = cells[0]
    kernel = p.kernel
    rejected = []
    controls = []
    raw = p.raw
    q = p.ask(0)

    def reject(name, function):
        try:
            function()
        except ValueError:
            rejected.append(name)
        else:
            raise AssertionError('accepted: '+name)

    def flip(raw, off, mask=1):
        return raw[:off] + bytes([raw[off]^mask]) + raw[off+1:]

    def wire(name, model, cmd, width=168):
        status,dst = kernel.invoke(model,cmd,width)
        assert status == 1
        assert dst == (b'\0' if width == 168 else b'\xff')*width
        controls.append(name)

    def edited(index,mask):
        return flip(p.model,HEADER.size+8*index,mask)

    # Full branch, node, mask, slot and sequence validation at the actual HIA boundary.
    def req(c=0,mode=0,*args):
        return request(p.epoch,p.version,c,mode,*args)

    ask = req()
    answer = req(0,1,q.age,0,q.ordinal)
    for offset in (0,8,16,24,32,40,47):
        wire('request_header_'+str(offset),p.model,flip(ask,offset))
    wire('model_header',flip(p.model,0),ask)
    for size in (-1,1):
        wire('size_request_'+str(size),p.model,ask[:-1] if size < 0 else ask+b'x')
        wire('size_weights_'+str(size),p.model[:-1] if size < 0 else p.model+b'x',ask)
        wire('size_output_'+str(size),p.model,ask,168+size)
    for name,cmd in {
        'context':req(32),'unknown_mode':req(0,3),'dirty_query':req(0,0,0,0,1),
        'dirty_feedback':req(0,1,q.age,0,q.ordinal,1),'question':req(0,1,q.age-1),
        'answer':req(0,1,q.age,2),'ordinal':req(0,1,q.age,1,q.ordinal+1),
        'receipt':req(0,2,3,0,1),'elapsed':req(0,2,0,1000001,1),
        'sequence_zero':req(0,2,0,0,0),'sequence_skip':req(0,2,0,0,2),
        'sequence_overflow':req(0,2,0,0,1<<32,(1<<32)-1),
        'age':req(0,2,0,0,1,0,1076,1),'unobserved_age':req(0,2,0,0,1,0,1,0),
        'previous_pulse':req(0,2,0,0,1,0,0,3)}.items():
        wire(name,p.model,cmd)
    for name,index,mask,cmd in [
        ('node_pointer',1260,255,ask),('cover_mismatch',800,1,ask),
        ('child_posterior',832,16,answer),('child_mask',836,1,answer),
        ('disjoint',834,1,ask),('rate',774,1,req(0,2,0,0,1)),
        ('gain',768,1,req(0,2,0,0,1)),('bias',512+240,1,req(0,2,0,0,1))]:
        wire(name,edited(index,mask),cmd)
    for index in (800,1260):
        wire('wrong_type_'+str(index),flip(p.model,HEADER.size+8*index+1),ask)
    last = cells[-1]
    wire('terminal',last.model,request(last.epoch,last.version,0,1,0,1,last.state(0)[6]))
    high = req(0,2,1,0,(1<<32)-1,(1<<32)-2)
    assert kernel.run(p.model,high)[11] == (1<<32)-1

    # Host-level checks and atomic publication/undo. Invalid batches cannot change the live page.
    reject('raw_digest',lambda:Page(kernel,flip(raw,0),5,p.digest))
    reject('input_not_binary',lambda:Page(kernel,flip(raw,0,2),5,sha(flip(raw,0,2))))
    reject('protected_prefix',lambda:Page(kernel,flip(raw,0),5,sha(flip(raw,0))))
    reject('empty',lambda:p.evolve([]))
    reject('int_not_bool',lambda:p.evolve([(q,1)]))
    reject('bool_context',lambda:p.ask(True))
    reject('negative_context',lambda:p.ask(-1))
    reject('duplicate',lambda:p.evolve([(q,False),(q,True)]))
    reject('old_reply',lambda:cells[1].evolve([(q,False)]))
    reject('wrong_ordinal',lambda:p.evolve([(replace(q,ordinal=1),True)]))
    live = Live(p)
    stale = replace(p.ask(1),epoch=4)
    reject('one_bad_batch',lambda:live.apply(p,[(q,True),(stale,False)]))
    assert live.snapshot() is p
    child = live.apply(p,[(q,True)])
    reject('stale_parent',lambda:live.apply(p,[(q,False)]))
    assert live.snapshot() is child
    restored = live.undo(child)
    assert restored.raw == raw and restored.version == p.version and restored.epoch == p.epoch+2
    reject('stale_after_undo',lambda:live.apply(restored,[(q,True)]))
    reject('repeated_undo',lambda:live.undo(restored))
    r = Trace(p,0)
    assert r.step(p,0,1,1,999)[0] == 1
    prev = r.state
    for name,args in {
        'stale_trace':(child,0,2,0,0),'old_trace_after_undo':(restored,0,2,0,0),
        'other_context':(p,1,2,0,0),'replayed_step':(p,0,1,0,0),
        'gap':(p,0,3,0,0),'boolean_event':(p,0,2,True,0),
        'negative_duration':(p,0,2,0,-1),'too_long':(p,0,2,0,1000001)}.items():
        reject(name,lambda:r.step(*args))
        assert r.state == prev
    assert r.step(p,0,2,0,1000000)[0] == 2 and r.state == (1075,2,2)
    assert r.step(p,0,3,-1,0)[0] == 0 and r.state == (0,1,3)

    # Explicit counterexample to overclaiming identity. A reply re-labelled with another
    # legal context having the same question cannot be distinguished from a real reply.
    other = p.ask(1)
    assert replace(q,context=1) == other
    assert p.evolve([(other,False)]).raw == p.evolve([(replace(q,context=1),False)]).raw
    return dict(wire_rejected=controls,api_rejected=rejected,undo_epoch=restored.epoch,
                relabelled_legal_question_indistinguishable=True,
                valid_upper_sequence=(1<<32)-1)


def checked_ancestor(work, output):
    # Different Linux linkers can wrap an identical x86-64 object into different shared objects.
    # Accept only two known ELF digests and compare both input and machine identities upstream.
    from operator_edit import Archive, PARENT, NATIVE
    source = work/'main0157'
    folder = source/'tools/hcsn'
    pins = {
        'leased_stem_20261230/HIA_KERNEL_QUALIFICATION.json':
            '0ad2b7762180c6358d854b6e4debffb655400f738ecad2a8799e2d7eae709686',
        'leased_stem_20261230/model.py':
            '9a43c839ee50747c1157ec40f3a5eb969a3ab822f1e8d7de2ee4f64bd91f484b',
        'leased_stem_20261230/hia_kernel.py':
            '1401a4eec111d49e335221090e362cff11a616df32ffe3b7f948d4d9d36650ad',
        'replayed_feature_edit_20261230/SOURCE_DEPENDENCIES.json':
            'ab1debad79d70948bac59836861893b225711986ee0f135ba7ee39a302b29a74',
        'replayed_feature_edit_20261230/QUALIFICATION.json':
            'fa3cbc1c7c91f1b7f8e206a63845392640cf2b20a309650ba95e4cd4e61d2c09'}
    for path, expected in pins.items():
        assert sha((folder/path).read_bytes()) == expected
    f = folder/'replayed_feature_edit_20261230'
    for item in json.loads((f/'SOURCE_DEPENDENCIES.json').read_bytes())['files']:
        assert sha((source/item['path']).read_bytes()) == item['sha256']
    manifest = json.loads((f/'QUALIFICATION.json').read_bytes())
    assert sha((f/'editor.py').read_bytes()) == manifest['source_sha256']['editor.py']
    sys.path.insert(0,str(source))
    from tools.hcsn.leased_stem_20261230.model import Stem
    from tools.hcsn.leased_stem_20261230.hia_kernel import NativeAffineStep, compile_kernel
    ancestor = Stem.loads(Archive.load(work/'joint/read10.u8').parts['lease'])
    assert ancestor.identity == PARENT and ancestor.exact_receipt and ancestor.backend == 'hia-f64'
    required = json.loads((folder/'leased_stem_20261230/HIA_KERNEL_QUALIFICATION.json').read_bytes())['build']
    generated = compile_kernel(work/'deps',output)
    for name in required.keys()-{'build'}:
        assert generated[name] == required[name],name
    keys = ('input_sha256','core_sha256','implementation_sha256','machine_text_sha256','object_sha256')
    same = {k:generated['build'][k] for k in keys}
    assert same == {k:required['build'][k] for k in keys}
    artifact = generated['build']['artifact_sha256']
    assert NATIVE == required['build']['artifact_sha256']
    assert artifact in {NATIVE,'8c77d9d3cdbff0fa8e80cbaebc602e6590f1fae32dec0d89754f9a4818331832'}
    identity = dict(**same,artifact=artifact,reference_artifact=NATIVE,identical_elf=artifact == NATIVE)
    return ancestor,NativeAffineStep(output),identity


def test(work):
    with tempfile.TemporaryDirectory(dir=D) as tmp:
        os.environ['TMPDIR'] = tempfile.tempdir = tmp
        root = Path(tmp)
        kernel = Kernel(work/'deps',root)
        cells = pages(work,kernel)
        original = root/'ancestor'
        original.mkdir()
        model, floating, comparison = checked_ancestor(work,original)
        result = dict(deployed=False, build=kernel.identity, comparison=comparison)
        result['replay'] = replay(cells,model,floating)
        result['nodes'] = all_nodes(cells[0],floating)
        result['deadlines'] = all_deadlines(cells[0])
        result['guards'] = guards(cells)
        result['integer_hia_calls'] = kernel.calls
        result['reference_hia_calls'] = floating.calls
        return result


if __name__ == '__main__':
    print(json.dumps(test(Path(sys.argv[1]).resolve()),indent=1,sort_keys=True))
