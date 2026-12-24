"""Live bounded binary-tree links for the six-bit eight-bucket primary."""
from contextlib import ExitStack
import os
from pathlib import Path
from secrets import token_bytes
from struct import Struct
from subprocess import PIPE, Popen
import sys

import numpy as np

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[5]))
from neuro_joint.peers.partial.deadlines import Clock, Pipe
from neuro_joint.peers.gossip.transfer.selector import UPLOAD, check, decode
from neuro_joint.peers.gossip.transfer.compact.version import HEADER, Link
from neuro_joint.peers.gossip.transfer.compact.fields import (
    D, N, contribution, deserialize, mean_table, narrow, prediction, serialize)


RECEIPT = Struct("<4I")
STAGES = 4


class Port:
    def __init__(self, token, parent, input_pipe, output_pipe):
        self.rx = Link(token, b"D" if parent else b"U")
        self.tx = Link(token, b"U" if parent else b"D")
        self.reader, self.writer = input_pipe, output_pipe

    def receive(self, epoch, means, stats):
        header = self.reader.read(HEADER.size)
        _, size = self.rx.parse(header, epoch)
        raw = self.rx.decode(epoch, header + self.reader.read(size))
        stats[0] += HEADER.size + size
        return deserialize(raw, 6, 8, means)

    def send(self, epoch, table, means, stats):
        raw = serialize(table, 6, means)
        frame = self.tx.encode(epoch, raw)
        stats[1] += self.writer.write(frame)
        stats[2] += HEADER.size + len(raw)
        stats[3] += 1


def serve(secret, *specs):
    token = bytes.fromhex(secret)
    clock = Clock()
    inputs = Pipe(sys.stdin.buffer, clock)
    reports = Pipe(sys.stdout.buffer, clock)
    with ExitStack() as files:
        parent, children = None, []
        for item in specs:
            direction, r, w = item.split(",")
            channel = Port(token, direction == "P",
                           Pipe(files.enter_context(os.fdopen(int(r), "rb", 0)), clock),
                           Pipe(files.enter_context(os.fdopen(int(w), "wb", 0)), clock))
            if direction == "P":
                check(not parent, "multiple parents")
                parent = channel
            else:
                check(direction == "C" and len(children) < 2, "bad child")
                children.append(channel)
        for epoch in range(STAGES):
            clock.arm(60)
            local = narrow(decode(inputs.read(UPLOAD)))
            stats = [0, 0, 0, 0]
            total = contribution(local[0], 6, 8)
            for child in children:
                total += child.receive(epoch, False, stats)
            if parent:
                parent.send(epoch, total, False, stats)
                table = parent.receive(epoch, True, stats)
            else:
                table = mean_table(total, 6)
            for child in children:
                child.send(epoch, table, True, stats)
            prior = prediction(local, table, 6).prior
            reports.write(RECEIPT.pack(*stats) + prior.astype("<f8").tobytes())


def execute(snapshots):
    check(len(snapshots) == STAGES, "fixture stages")
    args = [sys.executable, "-I", "-B", str(Path(__file__).resolve()), token_bytes(8).hex()]
    env = dict(OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1")
    jobs, report = [], []
    clock = Clock()
    with ExitStack() as children:
        with ExitStack() as held:
            ports = [[] for _ in range(N)]
            for i in range(1, N):
                up, write_up = os.pipe()
                down, write_down = os.pipe()
                for fd in (up, down, write_up, write_down):
                    held.callback(os.close, fd)
                ports[(i - 1) // 2].append(("C", up, write_down))
                ports[i].append(("P", down, write_up))
            for spec in ports:
                fds = tuple(fd for _, r, w in spec for fd in (r, w))
                flags = [f"{kind},{r},{w}" for kind, r, w in spec]
                job = children.enter_context(Popen(
                    [*args, *flags], env=env, stdin=PIPE, stdout=PIPE, pass_fds=fds, bufsize=0))
                children.callback(job.kill)
                jobs.append(job)
        check(len({job.pid for job in jobs}) == N, "distinct workers")
        channels = [(Pipe(job.stdin, clock), Pipe(job.stdout, clock)) for job in jobs]
        for packets, expected, reference in snapshots:
            clock.arm(60)
            local = 0
            for (writer, _), data in zip(channels, packets, strict=True):
                check(len(data) == UPLOAD, "fixture packet")
                local += writer.write(data)
            counters, actual = [], []
            for _, reader in channels:
                size = RECEIPT.size + D * 8
                block = reader.read(size)
                local += len(block)
                check(len(block) == size, "receipt")
                counters.append(RECEIPT.unpack_from(block))
                actual.append(np.frombuffer(block, dtype="<f8", offset=RECEIPT.size))
            incoming, outgoing, cold, frames = map(sum, zip(*counters, strict=True))
            check(incoming == outgoing == reference["bytes"] and cold == reference["cold"] and
                  frames == reference["frames"] == 2 * (N - 1), "tree traffic mismatch")
            error = float(np.abs(expected - np.stack(actual)).max())
            check(error < 1e-12, "different tree result")
            report.append(dict(processes=N, bytes=outgoing, frames=frames, cold=cold,
                               fixture_bytes=local, max_difference=error))
        for job in jobs:
            check(job.wait(timeout=clock.remaining()) == 0 and not job.stdout.read(1), "peer exit")
    return report


if __name__ == "__main__":
    serve(*sys.argv[1:])
