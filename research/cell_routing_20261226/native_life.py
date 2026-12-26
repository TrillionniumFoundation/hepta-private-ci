"""Streaming parent for native_life.rs. Only process public simulated numeric projections."""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
from subprocess import Popen, PIPE
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

WIDTH = 64
Q = 1 << 24
Z = [0] * (WIDTH + 1)


def need(cond, why):
    if not cond:
        raise ValueError(why)


def packet(doc):
    return json.dumps(doc, separators=(",", ":"), allow_nan=False).encode("ascii")


def ref_input(folder):
    """Independent labels remain in the parent, never in the predictor's wire frame."""
    from pipe_replay import examples
    from prefix import DOMAINS, encode, project
    source = {}
    for d in DOMAINS:
        trials = []
        for group, _, e in examples(folder, d):
            rows = []
            for _, prefix, action in project(e, d):
                mask = sum(int(v) << i for i, v in enumerate(encode(prefix)[:WIDTH]))
                rows.append([mask, int(action != 0)])
            trials.append([group % 3 != 0, e["reward_info"]["reward"] == 1, rows])
        source[d] = trials
    return source


def stats(rows):
    out = [0] * 130
    for x, y in rows:
        need(type(x) is int and 0 < x < 2**64 and x & 1 and type(y) is int and y in (0, 1), "pair")
        out[0] += 1
        out[1] += y
        while x:
            one = x & -x
            j = 1 + one.bit_length()
            out[j] += 1
            out[j + WIDTH] += y
            x ^= one
    return out


def as_counts(v):
    return dict(n=v[0], y=v[1], x=v[2:66], xy=v[66:])


def exact(rows):
    """Class count products via direct enumeration, independent of stats()."""
    def trunc(a, b):
        return (1 if a >= 0 else -1) * (abs(a) // b)
    n = len(rows)
    pos = sum(y for _, y in rows)
    weights = []
    shift = 0
    for j in range(WIDTH):
        hits = [y for x, y in rows if (x >> j) & 1]
        positive = sum(hits)
        negative = len(hits) - positive
        num = positive * (n - pos) - negative * pos
        w = trunc(Q * num, WIDTH * (n + 8)**2)
        weights.append(w)
        shift -= w * len(hits)
    return weights + [trunc(shift, max(n, 1))]


class Ledger:
    def __init__(self):
        self.totals = stats([])
        self.active = {}
        self.high = 0

    def apply(self, change):
        self.totals = [a+b for a, b in zip(self.totals, change, strict=True)]

    def after(self, key, grant, success, rows):
        need(type(key) is int and key == self.high + 1, "order")
        need(type(grant) is bool and type(success) is bool and rows, "terminal")
        delta = stats(rows)
        self.high = key
        if not grant or not success:
            return False
        self.active[key] = tuple(map(tuple, rows))
        self.apply(delta)
        return True

    def revoke(self, key):
        need(type(key) is int and key in self.active, "unknown")
        self.apply([-x for x in stats(self.active.pop(key))])
        need(self.totals == stats(self.rows()), "subtract")

    def rows(self):
        return [r for trial in self.active.values() for r in trial]


@contextmanager
def child(bin_path, directory, mode, session):
    with Popen([str(bin_path), mode], cwd=directory, stdin=PIPE, stdout=PIPE,
               env={"LANG":"C"}, close_fds=True) as p:
        def send(x):
            p.stdin.write(packet(x)+b"\n")
            p.stdin.flush()

        def read():
            buf = p.stdout.readline(4096)
            need(buf.endswith(b"\n"), "truncated native output")
            return json.loads(buf)
        try:
            send(session)
            yield send, read
            p.stdin.close()
            need(p.wait(10) == (73 if mode == "cut" else 0), "exit")
            need(not p.stdout.read(1), "trailing output")
        finally:
            if p.poll() is None:
                p.kill()

def window(binary, directory, sess, trials, state, last, head, scores):
    rows = [r for _, _, block in trials for r in block]
    need(rows and sess["n"] == len(rows), "size")
    with child(binary, directory, "cut", sess) as (send, read):
        send(rows[0][0])
        pending = read()
        need(pending[:3] == ["pending", 1, 0] and (not head or pending[3] == head), "initial")
    answers = []
    trace = sha256()
    confusion = [0, 0, 0, 0]
    with child(binary, directory, "resume", sess) as (send, read):
        for x, y in rows:
            send(x)
            label, score, semantic, checkpoint = read()
            ref = sum(w for j, w in enumerate(sess["w"][:-1]) if x >> j & 1) + sess["w"][-1]
            need(score == ref and label == int(ref > 0), "selection")
            confusion[2*y+label] += 1
            answers.append([label, score, semantic, checkpoint])
            trace.update(packet(answers[-1]))
            scores.update(packet([x, label, score]))
        resumed = read()
        need(resumed == ["resumed", len(rows)-1, 1, len(rows)], "single execution")
    accepted = credited = revoked = 0
    with child(binary, directory, "inspect", sess) as (send, read):
        for record in answers:
            send(record)
        need(read() == ["ready", len(rows), pending[3]], "independent process readback")
        for grant, success, block in trials:
            if state.after(state.high + 1, grant, success, block):
                accepted += 1
                credited += len(block)
        if sess["round"] == 5:
            state.revoke(min(state.active))
            revoked += 1
        if last:
            for key in reversed(list(state.active)):
                state.revoke(key)
                revoked += 1
        admitted = state.rows()
        need(state.totals == stats(admitted), "rebuild")
        data = as_counts(state.totals)
        send(data)
        generation, artifact, proposed, digest = read()
        need(digest == sha256(packet(data)).hexdigest(), "training data binding")
        need(proposed == exact(admitted) and (not last or proposed == Z), "fit")
        changed = int(proposed != sess["w"])
        need(generation == sess["generation"] + changed, "generation")
        need((artifact != pending[3]) == bool(changed), "candidate")
    sizes = {k:(directory/k).stat().st_size for k in ("journal", "witness", "control")}
    evidence = dict(trials=len(trials), n=len(rows), confusion=confusion, accepted=accepted,
                    credited=credited, revoked=revoked, change=changed, retained=len(admitted),
                    bytes=sizes, trace=trace.hexdigest(), head=artifact, dataset=digest)
    return proposed, generation, artifact, digest, evidence


def run(binary, source, base):
    report = {}
    for d, trials in source.items():
        state = Ledger()
        prior = "0"*64
        head = None
        gen, current = 1, Z
        scores = sha256()
        panels = []
        start = clock()
        for offset in range(0, len(trials), 16):
            batch = trials[offset:offset+16]
            sess = dict(domain=d, round=len(panels)+1, generation=gen, prior=prior,
                        w=current, n=sum(len(v) for _, _, v in batch))
            with TemporaryDirectory(dir=base) as tmp:
                info = window(binary, Path(tmp), sess, batch, state, offset+16 >= len(trials),
                              head, scores)
            current, gen, head, prior, evidence = info
            panels.append(evidence)
        elapsed = clock() - start
        need(not state.active and current == Z, "revoke all")
        report[d] = dict(ns=elapsed, panels=panels, decisions=scores.hexdigest())
    return report


if __name__ == "__main__":
    os.umask(0o077)
    mode, src, dst = sys.argv[1:]
    if mode == "prepare":
        with Path(dst).open("xb") as out:
            out.write(packet(ref_input(Path(src))))
    elif mode == "replay":
        f = Path(dst).resolve()
        print(json.dumps(run(Path(src).resolve(), json.loads(f.read_bytes()), f.parent),
                         separators=(",", ":")))
    else:
        raise ValueError("mode")
