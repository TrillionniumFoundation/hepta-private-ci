"""Replay only. No device, RPC, action or credential interface."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))
from delayed import evaluate as v5
from delayed_native.iterator import Delayed, LocalHIA
from feedback_handoff.handoff import Ledger, Packet, Rejected, digest, output_hash


PINS = {
    'delayed/LOCK.json':'33e83ce7737faf0675e2e78dcbe55bcd626951ee924caa998245dcb2f86ab398',
    'delayed/RESULTS.json':'a106c5073952b4e9329a2b6e8b26b2927faf815f7425a052a7d5b455783619f4',
    'delayed_native/iterator.py':'41f346446085871224b8f58246be74114d421e60073b2d59ee54d4861b44a997',
    'delayed_native/RESULTS.json':'1c97c34f18c6bbdd1cb063edb7dd681afe9867cdb62c774b54566c83f6ebc572',
}
CUTS = (0,1,4,5,6,119,120,124,125,126,127,128,129,130,131,140,249,250,251,254,255)


def check(condition):
    if not condition:
        raise AssertionError('handoff consistency violation')


def rejected(operation, expected):
    try:
        operation()
    except expected:
        return
    raise AssertionError('invalid operation accepted')


def pending(raw):
    return sorted(l.pending[0] for l in Delayed.restore(raw).lanes if l.pending is not None)


def negative_and_recover(hub, frames, marks, start, sibling, packets):
    failures = []
    other = Ledger()
    other.commit(packets[0])
    cross = other.fork(other.mark())
    source = hub.source_frame()

    def deny(reason, operation, error=Rejected):
        before = dict(hub._branches)
        rejected(operation, error)
        check(hub.source_frame() == source and hub._branches == before)
        failures.append(reason)

    def send(branch, *images):
        hub.deliver(branch, tuple(images))

    def get(t):
        return hub.delivery(start,t)

    checkpoint = marks[125]
    old_sibling = hub.state(sibling)
    check(old_sibling.frame == frames[125])
    check(pending(frames[125]) == [120,121,122,123,124])
    deny('production context', lambda:Ledger(scope='production'), PermissionError)
    deny('claimed authority', lambda:Ledger(authorized=True), PermissionError)
    deny('execution', lambda:hub.execute('proposal'), PermissionError)
    deny('duplicate source', lambda:hub.commit(packets[254]))
    deny('foreign checkpoint', lambda:hub.fork(other.mark()))
    deny('unregistered checkpoint', lambda:hub.fork(replace(checkpoint)))
    deny('foreign child packet', lambda:send(start,other.delivery(cross,0)))
    deny('sibling delivery', lambda:send(start,hub.delivery(sibling,125)))
    deny('future rollback', lambda:hub.rollback(start,marks[130]))
    deny('unreleased clock', lambda:hub.delivery(start,255))
    deny('catch-up beyond end',lambda:hub.catch_up(start,256))
    deny('empty batch', lambda:send(start))
    stale = get(125)
    send(start,stale,get(126))
    check(hub.state(start).frame == frames[127])
    descendant = hub.split(start)
    check(pending(hub.state(descendant).frame) == [122,123,124,125,126])
    deny('parent packet at matching child clock', lambda:send(descendant,get(127)))
    deny('late duplicate',lambda:send(start,get(126)))
    deny('gap at first packet',lambda:send(start,get(128)))
    deny('gap after valid prefix',lambda:send(start,get(127),get(129)))
    deny('duplicate after valid prefix',lambda:send(start,get(127),get(127)))
    p = get(128)
    idx, y = p.packet.feedback
    bad = replace(p,packet=replace(p.packet,feedback=(idx,1-y)))
    deny('conflicting label in batch',lambda:send(start,get(127),bad))
    deny('missing label in batch',lambda:send(start,get(127),replace(p,packet=replace(p.packet,feedback=None))))
    obs = p.packet.observation
    changed = (obs[0],obs[1]^1,obs[2],obs[3])
    deny('misrouted observation',lambda:send(start,get(127),replace(p,packet=replace(p.packet,observation=changed))))
    check(hub.state(start).frame == frames[127])
    hub.catch_up(start,140)
    check(hub.state(start).frame == frames[140] and hub.state(sibling) == old_sibling)
    hub.rollback(start,checkpoint)
    check(hub.state(start).frame == frames[125])
    check(hub.state(descendant).frame == frames[127])
    hub.catch_up(descendant,130)
    check(hub.state(descendant).frame == frames[130] and hub.state(start).frame == frames[125])
    deny('stale generation at matching clock',lambda:send(start,stale))
    hub.catch_up(start,140)
    check(hub.state(start).frame == frames[140])

    # Explicit fault injection in private test state. The byte layout still parses.
    damaged = bytearray(old_sibling.frame)
    damaged[1+32+140+1] ^= 1
    damaged = bytes(damaged)
    check(Delayed.restore(damaged).frame() == damaged and damaged != frames[125])
    old_queued = hub.delivery(sibling,140)
    hub._branches[sibling] = replace(old_sibling,frame=damaged)
    deny('damaged but parseable frame',lambda:hub.catch_up(sibling,140))
    deny('inheritance from damaged branch',lambda:hub.split(sibling))
    deny('damaged checkpoint',lambda:hub.repair(sibling,replace(checkpoint,frame=damaged),140))
    deny('repair past frontier',lambda:hub.repair(sibling,checkpoint,256))
    trusted = hub._records[136]
    try:
        hub._records[136] = replace(trusted,prediction=bytes(32))
        deny('bad suffix output during recovery',lambda:hub.repair(sibling,checkpoint,140))
        hub._records[136] = replace(trusted,after=bytes(32))
        deny('bad suffix state during recovery',lambda:hub.repair(sibling,checkpoint,140))
    finally:
        hub._records[136] = trusted
    hub.repair(sibling,marks[124],140)
    check(hub.state(sibling).frame == frames[140])
    deny('stale after repair at matching clock', lambda:send(sibling,old_queued))
    for branch in (start,sibling,descendant):
        hub.catch_up(branch,255)
        check(hub.state(branch).frame == frames[255])
    check(hub.source_frame() == source and hub.authority is False)

    # Two counterexamples without the ledger. A well-formed but wrong key and an
    # altered valid label are both accepted by a bare transducer and diverge.
    kernel = LocalHIA()
    t = next(j for j in range(125,250) if packets[j-5].observation[0])
    p = packets[t]
    raw = Delayed.restore(frames[t],kernel)
    lane = raw.lanes[t%5]
    event, key, v = lane.pending
    lane.pending = (event,key^1,v)
    raw = Delayed.restore(raw.frame(),kernel)
    raw.step(p.observation,p.feedback)
    check(raw.frame() != frames[t+1])
    raw = Delayed.restore(frames[t],kernel)
    raw.step(p.observation,(event,1-p.feedback[1]))
    check(raw.frame() != frames[t+1])
    raw = Delayed.restore(frames[t],kernel)
    raw.lanes[t%5].pending = None
    rejected(lambda:raw.step(p.observation,p.feedback), ValueError)
    failures.append('bare transducer missing pending record')
    return dict(rejections=failures, rejection_count=len(failures), rollback=[140,125,140,255],
                recovery=[124,140,255], source_and_sibling_isolated=True, rejected_batches_atomic=True,
                pending_at_125=pending(frames[125]), descendant_pending_at_127=pending(frames[127]),
                descendant_isolated_and_caught_up=True, divergent_raw_clock=t,
                wrong_key_diverges=True, wrong_valid_feedback_diverges=True)


def run(signals, target, expected):
    hub = Ledger()
    oracle = Delayed()
    source_frames = [oracle.frame()]
    marks = {0:hub.mark()}
    released = []
    output = sha256()
    for t in range(255):
        branch = hub.fork(marks[t])
        rejected(lambda:hub.delivery(branch,t), Rejected)
        rejected(lambda:hub.catch_up(branch,t+1), Rejected)
        packet = Packet(t, signals[t] if t < 250 else None, (t-5,int(target[t-5])) if t>=5 else None)
        if t == 125:
            # Split before any of the five pre-cut feedback entries have arrived.
            first, second = hub.fork(marks[125]), hub.fork(marks[125])
            rejected(lambda:hub.commit(replace(packet,clock=t+1)),Rejected)
            rejected(lambda:hub.commit(replace(packet,feedback=None)),ValueError)
            check(hub.frontier == 125 and hub.source_frame() == source_frames[-1])
        read = oracle.step(packet.observation,packet.feedback)
        check(hub.commit(packet) == output_hash(read))
        output.update(output_hash(read))
        released.append(packet)
        source_frames.append(oracle.frame())
        check(hub.source_frame() == source_frames[-1])
        hub.deliver(branch,(hub.delivery(branch,t),))
        check(hub.state(branch).frame == oracle.frame())
        marks[t+1] = hub.mark()
    trace = sha256(b''.join(source_frames)).hexdigest()
    check(trace == expected['frame_digest'])
    check(pending(source_frames[250]) == list(range(245,250)))
    check(not pending(source_frames[255]))
    suffix_steps = 0
    for cut in CUTS:
        child = hub.fork(marks[cut])
        check(hub.state(child).frame == source_frames[cut])
        hub.catch_up(child,255)
        check(hub.state(child).frame == source_frames[-1])
        suffix_steps += 255-cut
    check(hub.state(first).frame == hub.state(second).frame == source_frames[125])
    handling = negative_and_recover(hub,source_frames,marks,first,second,released)
    return dict(source_frames_sha256=trace, predictions_and_drain_sha256=output.hexdigest(),
                state_bytes=len(source_frames[0]), checked_one_step_forks=255,
                early_dispatch_rejections=255, early_catchup_rejections=255,
                malformed_source_rejections_at_split=2, complete_suffix_cuts=CUTS,
                completed_suffix_steps=suffix_steps, pending_at_250=pending(source_frames[250]),
                end_state_sha256=digest(source_frames[-1]).hex(), handling=handling)


def main(root, checkpoint):
    for name, expected in PINS.items():
        check(sha256((ENGINE/name).read_bytes()).hexdigest()==expected)
    check(v5.pinned()==json.loads((ENGINE/'delayed/LOCK.json').read_text()))
    native = json.loads((ENGINE/'delayed_native/RESULTS.json').read_text())
    baseline = json.loads((ENGINE/'delayed/RESULTS.json').read_text())
    cal = json.loads((ENGINE/'FEEDBACK_LOCK.json').read_text())
    check(v5.f.freeze(root,checkpoint) == cal)
    x,y = v5.f.read_rows(root,'test')
    scores = v5.f.load_pen(checkpoint).logits(x)
    rows = v5.pair(y)
    result = {}
    for speaker, (pcm,length,label) in v5.samples(root).items():
        check(np.array_equal(label,[int(n[0]) for n in v5.groups()[speaker]]))
        idx = rows[speaker]
        check(sha256(np.asarray(idx,'>i4').tobytes()).hexdigest()==baseline['speakers'][speaker]['row_digest'])
        pen = scores[idx]
        voice = v5.transfer.logits(pcm,length)
        signals = [v5.f.observation(a,b,cal) for a,b in zip(pen,voice)]
        target = (pen.argmax(1)==y[idx]) & (voice.argmax(1)==label) & (y[idx]==label)
        check(v5.run(signals,target)[0]['prediction_digest'] == native['speakers'][speaker]['frozen_digest'])
        result[speaker] = run(signals,target,native['speakers'][speaker])
    check(set(result) == set(baseline['speakers']))
    return dict(speakers=result, source_sha256=PINS, independent_new_examples=0, scope='offline',
                authorized=False, production_changes=False, device_actions=0, adopted=False)


if __name__ == '__main__':
    print(json.dumps(main(*map(Path,sys.argv[1:])),sort_keys=True,indent=2,allow_nan=False))
