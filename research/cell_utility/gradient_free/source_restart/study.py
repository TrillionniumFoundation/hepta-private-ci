"""SQLite source restart, crash recovery, receipt residue and grouped support witnesses."""
import argparse
from collections import Counter
import json
from pathlib import Path
import platform
import resource
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import numpy as np
import scipy
import sklearn
from threadpoolctl import threadpool_info, threadpool_limits

from .. import clinc as c
from ..removal import algebra as a, study as original
from ..removal.factor import study as prior, triangular as t
from . import codec, ledger, support

HERE = Path(__file__).parent
SEED = 150516


def elapsed(start):
    return (perf_counter_ns()-start)/1e6


def files(path, tags):
    """Only exact matches of the known laboratory checksums, no database page recovery."""
    images = [path.read_bytes()]
    for name in ("-journal", "-wal", "-shm"):
        extra = Path(str(path)+name)
        if extra.exists():
            images.append(extra.read_bytes())
    return dict(main=sum(tag in images[0] for tag in tags),
                auxiliary=sum(any(tag in data for data in images[1:]) for tag in tags),
                auxiliary_files=len(images)-1, bytes=sum(map(len, images)))


def execute_then_exit(path, phase, packet):
    code = 71 if phase == "before" else 72
    result = subprocess.run([sys.executable, "-B", "-m", "gradient_free.source_restart.crash",
                             str(path), phase], input=packet, check=False, stdout=subprocess.DEVNULL)
    if result.returncode != code:
        raise RuntimeError("requested process termination not reached")


def launch_negative(path, tags):
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE bad(slot INTEGER PRIMARY KEY, withdrawn INT, tag BLOB)")
        db.executemany("INSERT INTO bad VALUES(?,0,?)", enumerate(tags))
        db.execute("UPDATE bad SET withdrawn=1")
        count = db.execute("SELECT count(*) FROM bad WHERE withdrawn=1 AND tag IS NOT NULL").fetchone()[0]
    db.close()
    return dict(tag_count=count, main=files(path, tags)["main"])


def fit(total, z):
    gram = total.gram.astype(float)
    gram.flat[::len(gram)+1] += 1.
    return z @ t.solve(gram, total.rhs.astype(float)).w


def reference(x, labels, z, keep, k):
    dense_y = np.eye(k)[labels[keep]]
    gram, rhs = a.moments(x[keep].astype(float), dense_y, 1.)
    scores = z @ t.solve(gram, rhs).w
    gram.flat[::len(gram)+1] -= 1.
    return codec.Counts(gram.astype(np.int32), rhs.astype(np.int32)), scores


def stats():
    return dict(commands=0, responses=0, sent=0, received=0, encode_ms=0., apply_ms=0.,
                child_ms=0., reopen_ms=0., model_ms=0., validation_ms=0., records=0,
                stale_declined=0, peak_db_bytes=0, score_max=0., action_changes=0)


def verify(expected, after, ctx, revision, base_digest, records, ledger_total, scores,
           x, labels, z, keep, bucket):
    start = perf_counter_ns()
    total, correct = reference(x, labels, z, keep, ctx.k)
    stamp = ledger.root(ctx, revision, base_digest, total.encode(), records)
    if (after == expected or after != codec.ACK.pack(revision, stamp)
            or not ledger_total.equal(total)):
        raise ArithmeticError("commitment or whole-source contribution mismatch")
    difference = float(np.max(np.abs(scores-correct)))
    changed = int((scores.argmax(axis=1) != correct.argmax(axis=1)).sum())
    if not np.isfinite(difference) or difference >= 1e-7 or changed:
        raise ArithmeticError("wrong post-restart actions")
    bucket["score_max"] = max(bucket["score_max"], difference)
    bucket["action_changes"] += changed
    bucket["records"] += 1
    bucket["validation_ms"] += elapsed(start)


def trial(folder, mode, x, labels, z, pool, fingerprint):
    path = folder/(mode.decode()+".db")
    keep = np.ones(len(labels), dtype=bool)
    keep[pool] = False
    ctx = codec.Context(fingerprint, mode, x.shape[1], 150, int(keep.sum()))
    start = perf_counter_ns()
    anchor = codec.Counts.build(x[keep], labels[keep], ctx.k)
    receipt = ledger.create(path, ctx, anchor)
    base_digest = codec.digest(anchor.encode())
    setup_ms = elapsed(start)
    initial_bytes = path.stat().st_size
    slots = pool.reshape(codec.SLOTS, codec.SIZE)
    order = np.random.default_rng(SEED).permutation(codec.SLOTS).tolist()
    join, withdraw = stats(), stats()
    tags, discarded = [], []
    records, interruptions, remaining = {}, [], []
    for step, slot in enumerate([*range(codec.SLOTS), *order]):
        joining = step < codec.SLOTS
        bucket = join if joining else withdraw
        rows = slots[slot]
        start = perf_counter_ns()
        if joining:
            packet = ctx.submit(slot, step, x[rows].toarray(), labels[rows])
            records[slot] = (0, packet[-32:])
            tags.append(packet[-32:])
        else:
            packet = ctx.revoke(slot, step)
            records[slot] = (step+1, None)
            discarded.append(tags[slot])
        bucket["encode_ms"] += elapsed(start)
        keep[rows] = joining
        phase = {16: "before", 17: "after"}.get(step)
        if phase:
            start = perf_counter_ns()
            execute_then_exit(path, phase, packet)
            bucket["child_ms"] += elapsed(start)
            bucket["commands"] += 1
            bucket["sent"] += len(packet)
            snapshot = files(path, [tags[slot]])
        start = perf_counter_ns()
        with ledger.Ledger(path) as opened:
            bucket["reopen_ms"] += elapsed(start)
            if phase == "after":
                if opened.revision != step+1 or opened.records.get(slot) != (step+1, None):
                    raise ArithmeticError("missing postcommit withdrawal")
            else:
                opened.check(receipt)
            start = perf_counter_ns()
            before = opened.receipt
            after = opened.apply(packet)
            bucket["apply_ms"] += elapsed(start)
            if phase:
                stable = before == after
                if stable != (phase == "after"):
                    raise ArithmeticError("unexpected retry")
                interruptions.append(dict(phase=phase, status=71 if phase == "before" else 72,
                                          already_committed=stable, before_reopen=snapshot))
        bucket["commands"] += 1
        bucket["responses"] += 1
        bucket["sent"] += len(packet)
        bucket["received"] += len(after)

        start = perf_counter_ns()
        with ledger.Ledger(path, expected=after) as recovered:
            bucket["reopen_ms"] += elapsed(start)
            try:
                recovered.check(receipt)
            except ValueError:
                bucket["stale_declined"] += 1
            else:
                raise ArithmeticError("stale checkpoint accepted")
            if recovered.records != records:
                raise ArithmeticError("wrong residual source records")
            scores, duration = original.timed(fit, recovered.total, z)
            bucket["model_ms"] += duration
            verify(receipt, after, ctx, step+1, base_digest, records, recovered.total, scores,
                   x, labels, z, keep, bucket)
        receipt = after
        bucket["peak_db_bytes"] = max(bucket["peak_db_bytes"], path.stat().st_size)
        if step+1 == codec.SLOTS:
            active = files(path, tags)
            negative = launch_negative(folder/(mode.decode()+"-bad.db"), tags)
        if not joining:
            remaining.append(files(path, discarded))
    with ledger.Ledger(path, expected=receipt) as final:
        if not final.total.equal(anchor):
            raise ArithmeticError("did not restore anchor")
        replay = ctx.submit(0, 2*codec.SLOTS, x[slots[0]].toarray(), labels[slots[0]])
        try:
            final.apply(replay)
        except ValueError:
            pass
        else:
            raise ArithmeticError("reintroduced retired source")
        stored = final.db.execute("SELECT count(*) FROM active").fetchone()[0]
        retained = final.db.execute("SELECT count(tag) FROM slots WHERE retired>0").fetchone()[0]
    residue = dict(initial=active, retained_payloads=stored, retained_tags=retained,
                   max_retired_main=max(r["main"] for r in remaining),
                   max_retired_auxiliary=max(r["auxiliary"] for r in remaining),
                   max_auxiliary_files=max(r["auxiliary_files"] for r in remaining),
                   final=remaining[-1], negative=negative)
    return dict(setup_ms=setup_ms, initial_db_bytes=initial_bytes, join=join, withdraw=withdraw,
                crashes=interruptions, residue=residue, replay_declined=True, restored=True)


def run(root):
    overall = perf_counter_ns()
    release, train, y, mask, test, _ = original.data(root)
    pool = prior.candidates(mask)
    frozen = np.zeros(len(train), dtype=bool)
    frozen[pool] = True
    (x, z, fingerprint), vectors = original.timed(original.representation, train, frozen, test)
    archived = json.loads((HERE.parent/"removal/factor/results.json").read_bytes())
    if archived["features"] != fingerprint or len(pool) != codec.SIZE*codec.SLOTS:
        raise ValueError("previous basis or schedule changed")
    x = (x > 0).astype(np.int32)
    z = (z > 0).astype(float)
    rows = x[pool].toarray()
    risks = [support.profile(rows, y[pool], size) for size in (1, 8, 32, 128)]
    version = codec.digest(b"clinc-support-ridge-v1"+bytes.fromhex(fingerprint))
    paths = {}
    with TemporaryDirectory(prefix="support-restart-") as tmp:
        for name, kind in (("rows", codec.ROW), ("moments", codec.MOMENT)):
            start = perf_counter_ns()
            paths[name] = trial(Path(tmp), kind, x, y, z, pool, version)
            paths[name]["wall_ms"] = elapsed(start)
    threads = [{k: item[k] for k in ("internal_api", "num_threads", "version")}
               for item in threadpool_info()]
    if any(item["num_threads"] != 1 for item in threads):
        raise RuntimeError("multi-thread library")
    sources = ("PLAN.md", "study.py", "codec.py", "ledger.py", "support.py", "crash.py",
               "../clinc.py", "../clinc_freeze.json", "../sparse_core.py", "../removal/study.py",
               "../removal/algebra.py", "../removal/factor/study.py", "../removal/factor/triangular.py",
               "../removal/factor/results.json")
    return dict(release=release, train=len(train), test=len(test), fixed=int((~frozen).sum()),
                classes=150, width=x.shape[1], seed=SEED, size=codec.SIZE, groups=codec.SLOTS,
                risks=risks, paths=paths, prepare_ms=vectors,
                environment=dict(python=platform.python_version(), os=platform.system(),
                                 numpy=np.__version__, scipy=scipy.__version__, sklearn=sklearn.__version__,
                                 sqlite=sqlite3.sqlite_version, threads=threads),
                sources={file: c.digest((HERE/file).read_bytes()) for file in sources},
                peak_parent_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                elapsed_ms=elapsed(overall))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clinc_repo")
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(c.canonical(run(args.clinc_repo)).decode())
