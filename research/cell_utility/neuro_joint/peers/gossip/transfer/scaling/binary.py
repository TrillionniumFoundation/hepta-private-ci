"""POSIX tree. The harness has separate fixture I/O and no peer descriptors."""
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
from neuro_joint.peers.gossip.transfer.selector import K, UPLOAD, check, decode
from neuro_joint.peers.gossip.transfer.scaling.optimize import grouped
from neuro_joint.peers.gossip.transfer.scaling.sketch import Codec, quantize, split


RECEIPT = Struct("<4Q")


class Actor:
    def __init__(self, codec, parent, children):
        self.codec, self.parent, self.children = codec, parent, children
        self.frames = self.incoming = self.outgoing = self.steps = 0

    def send(self, channel, op, step, row):
        frame = self.codec.pack(row, op, step)
        self.outgoing += channel.write(frame)
        self.frames += 1

    def receive(self, channel, op, step):
        frame = channel.read(self.codec.frame)
        self.incoming += len(frame)
        return self.codec.unpack(frame, op, step)

    def __call__(self, step, local):
        check(step == self.steps and len(local) == 1, "local protocol step")
        self.steps += 1
        total = local[0].copy()
        for reader, _ in self.children:
            total += self.receive(reader, b"U", step)
        if self.parent:
            reader, writer = self.parent
            self.send(writer, b"U", step, total)
            total = self.receive(reader, b"D", step)
        if step == 0:
            check(total[0] == self.codec.n, "membership count")
        for _, writer in self.children:
            self.send(writer, b"D", step, total)
        return total


def serve(n, bits, limit, key, *ports):
    n, bits, limit = int(n), int(bits), int(limit)
    codec = Codec(n, bits, bytes.fromhex(key))
    clock = Clock()
    clock.arm(60)
    receipt = Pipe(sys.stdout.buffer, clock)
    local = decode(Pipe(sys.stdin.buffer, clock).read(UPLOAD))
    q = quantize(local[0][None, :], bits)
    with ExitStack() as files:
        parent, children = None, []
        for arg in ports:
            kind, r, w = arg.split(",")
            check(kind in ("P", "C"), "direction")
            channels = (Pipe(files.enter_context(os.fdopen(int(r), "rb", 0)), clock),
                        Pipe(files.enter_context(os.fdopen(int(w), "wb", 0)), clock))
            if kind == "P":
                check(not parent, "multiple parents")
                parent = channels
            else:
                children.append(channels)
        check(len(children) <= 2, "degree")
        actor = Actor(codec, parent, children)
        buckets, me = split(q, limit, actor)
        result, = grouped([local], q, bits, buckets, me)
        receipt.write(RECEIPT.pack(actor.frames, actor.incoming, actor.outgoing, actor.steps) +
                      result.prior.astype("<f8").tobytes())


def execute(packets, bits, limit, expected):
    """Fixture gives each client only its own private model and validation moments."""
    n = len(packets)
    nonce = token_bytes(8)
    codec = Codec(n, bits, nonce)
    check(1 <= n <= 48 and expected.shape == (n, K), "local demo size")
    env = dict(OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1")
    args = [sys.executable, "-I", "-B", str(Path(__file__).resolve()),
            str(n), str(bits), str(limit), nonce.hex()]
    clock = Clock()
    jobs = []
    with ExitStack() as children:
        with ExitStack() as held:
            ports = [[] for _ in range(n)]
            for i in range(1, n):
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
                    [*args, *flags], env=env, stdin=PIPE, stdout=PIPE,
                    close_fds=True, pass_fds=fds, bufsize=0))
                children.callback(job.kill)
                jobs.append(job)
        # The fixture now has only local injection and audit pipes.
        check(len({job.pid for job in jobs}) == n, "distinct workers")
        clock.arm(60)
        local = 0
        for job, data in zip(jobs, packets, strict=True):
            check(len(data) == UPLOAD, "input size")
            local += Pipe(job.stdin, clock).write(data)
        counters, priors = [], []
        for job in jobs:
            block = Pipe(job.stdout, clock).read(RECEIPT.size + K * 8)
            check(len(block) == RECEIPT.size + K * 8, "short receipt")
            local += len(block)
            counters.append(RECEIPT.unpack_from(block))
            priors.append(np.frombuffer(block[RECEIPT.size:], dtype="<f8"))
        for job in jobs:
            check(job.wait(timeout=clock.remaining()) == 0 and not job.stdout.read(1), "peer exit")
    frames, incoming, outgoing, steps = zip(*counters, strict=True)
    check(len(set(steps)) == 1 and sum(frames) == 2 * (n - 1) * steps[0] and
          sum(incoming) == sum(outgoing) == sum(frames) * codec.frame, "traffic mismatch")
    err = float(np.abs(np.stack(priors) - expected).max())
    check(err <= 1e-12, "distributed vs serial")
    return dict(processes=n, groups=steps[0], frames=sum(frames), peer_bytes=sum(outgoing),
                fixture_bytes=local, max_difference=err)


if __name__ == "__main__":
    serve(*sys.argv[1:])
