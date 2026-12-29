"""Behavioral checks of exact payload identity and lineage rejection."""
from dataclasses import replace
import hashlib
import json
import time
from adapter import MemoryIdentity, WriteHoldMemory


def check_adapter():
    start = time.perf_counter()
    identity = MemoryIdentity('scope', 'session-a', 'artifact', 'q12-two-slot',
                              'last-legitimate-write', 'source-cut', 1, 1)
    owner = WriteHoldMemory(identity)
    event = hashlib.sha256(b'fixture-event').hexdigest()
    def send(operation, address=None, value=None):
        prior = owner.checkpoint
        return owner.step(identity=identity, sequence=1 if prior is None else prior.sequence + 1,
            monotonic_micros=1 if prior is None else prior.monotonic_micros + 17,
            predecessor='0' * 64 if prior is None else prior.digest, event_digest=event,
            operation=operation, address=address, payload_q12=value)
    send('write', 0, -4096)
    saved = send('write', 1, 4096)
    payload = saved.payload_q12
    for _ in range(10001):
        after = send('hold')
        assert after.payload_q12 is payload and after.valid == (True, True)
    assert owner.read(identity, 0) == -4096 and owner.read(identity, 1) == 4096
    recovered = WriteHoldMemory(identity)
    recovered.restore(after)
    rejected = []
    for name, value in [('session', 'other'), ('artifact', 'other'), ('codec', 'other'),
                        ('objective', 'other'), ('source_frontier', 'other'),
                        ('generation', 2), ('writer_epoch', 2)]:
        try:
            WriteHoldMemory(replace(identity, **{name: value})).restore(after)
        except ValueError:
            rejected.append(name)
        else:
            raise AssertionError(name)
    invalid = [dict(sequence=after.sequence), dict(sequence=after.sequence + 2),
               dict(monotonic_micros=after.monotonic_micros), dict(predecessor='f' * 64),
               dict(operation='hold', payload_q12=0), dict(operation='reset'),
               dict(operation='write', address=0, payload_q12=4097)]
    for index, change in enumerate(invalid):
        args = dict(identity=identity, sequence=after.sequence + 1,
            monotonic_micros=after.monotonic_micros + 1, predecessor=after.digest,
            event_digest=event, operation='hold')
        args.update(change)
        try:
            owner.step(**args)
        except ValueError:
            rejected.append('invalid-event-' + str(index))
        else:
            raise AssertionError(change)
        assert owner.checkpoint == after
    try:
        recovered.restore(replace(after, payload_q12=(0, 0)))
    except ValueError:
        rejected.append('corrupt-payload')
    else:
        raise AssertionError('corrupt payload accepted')
    reset = WriteHoldMemory(replace(identity, session='session-b'))
    try:
        reset.read(reset.identity, 0)
    except ValueError:
        rejected.append('new-session-uninitialized')
    else:
        raise AssertionError('new session reused payload')
    return dict(schema='hepta.memory-hold.adapter-check.v1', actual_hold_steps=10001,
        exact_payload_identity=True, read_after_restore=recovered.read(identity, 0) == -4096,
        rejected_cases=rejected, rejected_count=len(rejected),
        checkpoint_body_json_bytes=len(json.dumps(after.body(), sort_keys=True).encode()),
        numeric_packed_state_bytes=8, elapsed_seconds=time.perf_counter() - start)
