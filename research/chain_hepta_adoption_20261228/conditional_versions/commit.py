"""Conditional replacement of a prepared model version on one local filesystem."""
from pathlib import Path
from contextlib import contextmanager
from time import monotonic_ns as clock
import fcntl
import hashlib
import json
import os


def need(ok, label):
    if not ok:
        raise ValueError(label)


def wire(v):
    return json.dumps(v, sort_keys=True, separators=(',', ':')).encode()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def sync(d):
    fd = os.open(d, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


@contextmanager
def gate(d, exclusive):
    with (d / 'gate').open('rb') as f:
        fcntl.flock(f, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
        yield


def pointer(refs, seq, name):
    need(type(seq) is int and seq > 0, 'generation')
    v = refs[name]
    return dict(seq=seq, version=name, receipt=v['receipt'], expanded=v['expanded'])


def read_locked(d):
    refs = json.loads((d / 'contract.json').read_bytes())['versions']
    b = (d / 'active').read_bytes()
    p = json.loads(b)
    need(b == wire(pointer(refs, p['seq'], p['version'])), 'reference')
    need(sha((d / (p['expanded'] + '.bin')).read_bytes()) == p['expanded'], 'published body')
    return p, refs


def snapshot(d):
    with gate(d, False):
        p, _ = read_locked(d)
        return [p['seq'], sha(wire(p))]


def reconcile(d):
    """The sole temporary file is disposable. Only active is a decision record."""
    with gate(d, True):
        p, _ = read_locked(d)
        stage = d / '.conditional-next'
        discarded = stage.exists()
        if discarded:
            stage.unlink()
        sync(d)
        return dict(removed_pending=discarded, seq=p['seq'], ptr=sha(wire(p)), version=p['version'])


def publish(d, parent, name, checkpoint=lambda stage: None):
    start = clock()
    with gate(d, True):
        locked = clock()
        old, refs = read_locked(d)
        seen = [old['seq'], sha(wire(old))]
        row = dict(start=start, locked=locked, expected=parent, observed=seen, target=name)
        if parent != seen:
            return dict(row, outcome='stale', end=clock())
        new = pointer(refs, old['seq'] + 1, name)
        need(sha((d / (new['expanded'] + '.bin')).read_bytes()) == new['expanded'], 'staged body')
        b = wire(new)
        stage = d / '.conditional-next'
        # Reconciliation after a lost writer is explicit and also takes the gate.
        with stage.open('xb') as f:
            f.write(b)
            f.flush()
            os.fsync(f.fileno())
        checkpoint('written')
        os.replace(stage, d / 'active')
        renamed = clock()
        checkpoint('replaced')
        sync(d)
        checkpoint('synced')
        return dict(row, outcome='published', result=[new['seq'], sha(b)], renamed=renamed, end=clock())
