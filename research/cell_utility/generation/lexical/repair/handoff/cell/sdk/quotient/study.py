"""Compare side information under the exact same frozen learner and simulated permissions."""
import asyncio
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns as wall

from host.native_cell.exercise import offline
from .......data import require
from ..cachebit.model import Predictor
from ..cachebit.runner import DONE, observe
from ..cachebit.study import call
from ..observation.model import NTRAIN, NTEST, DETAILS, predict
from ..observation.study import Pipe
from .codec import (ARMS, MAPS, REASONS, STREAMS, Quotient, unpack_map, encode,
                    token, binary, decode_stream, Bits)

HERE = Path(__file__).resolve().parent


class Compiled:
    def __init__(self, training):
        model = Predictor(training)
        self.reason, self.ur, self.raw = {}, {}, {}
        mass = {}
        for r in REASONS:
            group = [(x, y) for reason, x, y in training if reason == r]
            require(group, "supported training reason")
            mass[r] = [sum(x == i for x, _ in group) for i in range(8)]
            reduced = [(x & 3, y) for x, y in group]
            self.ur[r] = [predict(reduced, "UD", j)[0][0] for j in range(4)]
            self.raw[r] = [model.forecast(r, "full", x) for x in range(8)]
            self.reason[r] = model.forecast(r, "none", 0)
        self.q = Quotient(self.raw, mass)
        self.bits = {}
        self.wires = {}
        for k in MAPS:
            candidate = unpack_map(k, self.q.encoder[k])
            widths = []
            for r in REASONS:
                for x in range(8):
                    tx = encode(candidate, k, None if k == "blind" else r, x)
                    got, original = self.q.recover(k, None if k == "sender" else r, token(k, tx))
                    require(got == self.raw[r][x] and tx == original, "full-domain equivalence")
                    widths.append(len(tx))
            self.bits[k] = dict(minimum=min(widths), maximum=max(widths), tested=len(widths))
            self.wires[k] = dict(encoder_bytes=len(self.q.encoder[k]), decoder_bytes=len(self.q.decoder[k]))

    def read(self, k, reason, value):
        if k in MAPS:
            return self.q.recover(k, reason, value)
        if k == "deny":
            return self.reason[reason], ""
        source = self.raw if k == "raw" else self.ur
        return source[reason][value], binary(value, 3 if k == "raw" else 2)


async def train(pipe, clocks):
    require(pipe.read(1) == b"T", "training loaded")
    stamp = wall()
    _, setup = await call(pipe, "setup")
    require(pipe.read(1) == b"K", "scoped cache")
    train = []
    teaching = Counter()
    for _ in range(NTRAIN):
        r, = pipe.read(1)
        x, counts = await call(pipe, "full")
        teaching.update(counts)
        y, = pipe.read(1)
        train.append((r, x, y))
    clocks["teaching_ns"] = wall()-stamp
    t = wall()
    model = Compiled(train)
    clocks["fit_ns"] = wall()-t
    digest = sha256()
    for k in MAPS:
        wire = model.q.encoder[k]
        pipe.send(bytes([len(wire)])+wire)
        digest.update(wire)
        digest.update(model.q.decoder[k])
    for r in REASONS:
        digest.update(bytes([model.reason[r]]+model.raw[r]+model.ur[r]))
    require(pipe.read(2) == bytes([setup["entered"], teaching["entered"]]), "matching approved counts")
    return model, dict(setup=setup, training=teaching, labels=NTRAIN, digest=digest.hexdigest(),
                       domain=model.bits, structure=model.q.structure, tables=model.wires,
                       sent=pipe.sent, received=pipe.received)


async def evaluate(pipe, model, clocks):
    a, b = pipe.sent, pipe.received
    pipe.send(b"A")
    require(pipe.read(1) == b"R", "fresh endpoint")
    links = {k: Counter() for k in ARMS}
    stats = {k: Counter() for k in ARMS}
    codes = {k: [] for k in STREAMS}
    times = Counter()
    reasons = []
    for _ in range(NTEST):
        r, = pipe.read(1)
        reasons.append(r)
        for arm in ARMS:
            t = wall()
            u, v = pipe.sent, pipe.received
            answer = []

            def read(step):
                response = pipe.one(step)
                if step == DETAILS:
                    answer.append(response)
                else:
                    require(response == 0, "no features in binding reply")
                return 0  # the actual projected symbol is held only in this call's answer

            _, receipt = await observe("deny" if arm == "deny" else "full", "none", read)
            pipe.send(bytes([DONE, receipt["entered"], receipt["denied"]]))
            require(len(answer) == int(arm != "deny"), "exactly one permitted symbol or refusal")
            y, word = model.read(arm, None if arm == "sender" else r, answer[0] if answer else None)
            if arm != "deny":
                codes[arm].append(word)
                receipt["reply_bits"] = len(word)
            pipe.send(bytes([y]))
            require(pipe.read(1) == b"K", "answer committed")
            links[arm].update(sent=pipe.sent-u, received=pipe.received-v)
            stats[arm].update(receipt)
            times[arm] += wall()-t
    clocks["online_ns"] = dict(times)
    report = dict(wire=links, operations=stats, sent=pipe.sent-a, received=pipe.received-b)
    start = pipe.received

    def frame():
        return pipe.read(int.from_bytes(pipe.read(2), "big"))

    groups = Bits(frame())
    require([groups.take(2)+1 for _ in reasons] == reasons, "same conditions")
    groups.end()
    for arm in STREAMS:
        contexts = [None]*NTEST if arm == "sender" else reasons
        decoded = decode_stream(model.q, arm, contexts, frame())
        require(decoded == codes[arm], "exact offline packed stream")
    pipe.send(b"K")
    report.update(batch_received=pipe.received-start, batch_sent=1)
    return report


async def program(pipe, stage, clocks):
    model, summary = await train(pipe, clocks)
    if stage == "train":
        pipe.send(b"E")
        return summary
    require(summary == json.loads((HERE/"lock.json").read_text()), "same model before tests")
    return await evaluate(pipe, model, clocks)


def study(repo, stage):
    require(stage in ("train", "test"), "explicit phase")
    started = wall()
    clocks = {}
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+".endpoint", str(repo)],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        pipe = Pipe(child)
        try:
            with offline():
                report = asyncio.run(program(pipe, stage, clocks))
        finally:
            child.stdin.close()
        raw = child.stdout.read()
        child.stdout.close()
        require(child.wait() == 0, "local simulation shutdown")
    result = json.loads(raw)
    report.update(result["summary"])
    clocks.update(result["clock"])
    clocks.update(total_ns=wall()-started, summary_and_clock=len(raw))
    return report, clocks


if __name__ == "__main__":
    report, timing = study(Path(sys.argv[1]), sys.argv[2])
    print(json.dumps(report, sort_keys=True, indent=2))
    print(json.dumps(timing, sort_keys=True, indent=2), file=sys.stderr)
