"""Anonymous pipes only. Each Rust lane has one local block and the peer's prior activations."""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
import select
import struct
import subprocess


def data(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")


def digest(value):
    return sha256(data(value)).hexdigest()


def read_exact(proc, n):
    assert 0 < n <= 32768
    result = bytearray()
    while len(result) < n:
        ready = select.select([proc.stdout], [], [], 45)[0]
        if not ready:
            raise TimeoutError("worker timeout")
        block = os.read(proc.stdout.fileno(), n - len(result))
        if not block:
            raise EOFError("closed peer")
        result.extend(block)
    return bytes(result)


def recv(proc):
    return read_exact(proc, struct.unpack("<I", read_exact(proc, 4))[0])


def send(proc, body):
    frame = struct.pack("<I", len(body)) + body
    proc.stdin.write(frame)
    proc.stdin.flush()
    return len(frame)


@contextmanager
def workers(exe, *modes):
    procs = []
    try:
        for mode in modes:
            procs.append(subprocess.Popen(
                [exe, mode], cwd=exe.parent, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            ))
        assert len({p.pid for p in procs}) == len(procs)
        yield procs
    finally:
        for proc in procs:
            proc.stdin.close()
        for proc in procs:
            try:
                status = proc.wait(timeout=45)
            except subprocess.TimeoutExpired:
                proc.terminate()
                proc.wait()
                raise
            finally:
                proc.stdout.close()
            assert status in (0, 73)


def bootstrap(observer, stream):
    for x in stream[:3]:
        send(observer, data(x))
    return json.loads(recv(observer))


def observe(observer, age, x, reps=0):
    send(observer, data(dict(age=age, input=x, reps=reps)))
    out = json.loads(recv(observer))
    assert out["seq"] == age + 1
    return out


def identity(origin, prior, x, seq):
    return [origin["model"], origin["digest"], digest(prior), digest(x), seq]


def route(pair, origin, prior, raw, seq, mode="none", old_frames=None):
    context = identity(origin, prior, raw, seq)
    local_bytes = 0
    peer_bytes = 0
    for i, proc in enumerate(pair):
        x = raw[8*i:8*i+8] + raw[16+8*i:24+8*i]
        request = dict(seq=seq, context=context, state=prior[i], peer=prior[1-i][16:24],
                       input=x, fault=mode)
        local_bytes += send(proc, data(request))
    old = None
    for phase in (1, 2, 4):
        if phase == 4 and mode == "stop":
            assert pair[0].wait(timeout=45) == 73
            try:
                recv(pair[0])
            except EOFError:
                return {"refusal": "peer interrupted"}
            raise AssertionError("unexpected result")
        frames = [recv(p) for p in pair]
        assert all(108 <= len(buf) <= 128 and buf[:2] == bytes([i, phase])
                   for i, buf in enumerate(frames))
        if phase == 1:
            old = frames
        replay = old_frames is not None and phase == 1
        for i in (1, 0):
            inbound = old_frames[i] if replay else frames[i]
            # Count both crossings of the anonymous pipes via the relay.
            peer_bytes += len(frames[i])+4
            peer_bytes += send(pair[1-i], inbound)
        if replay:
            replies = [json.loads(recv(p)) for p in pair]
            assert replies == [{"refusal":"sequence"}] * 2
            return replies[0]
    blocks = []
    totals = []
    for i, proc in enumerate(pair):
        reply = recv(proc)
        local_bytes += len(reply)+4
        value = json.loads(reply)
        assert value["context"] == context and value["lane"] == i and value["seq"] == seq
        assert len(value["block"]) == 48
        blocks.append(value["block"])
        totals.append(value["total"])
    assert totals[0] == totals[1]
    return dict(context=context, seq=seq, state=blocks, total=totals[0],
                frames=old, peer_bytes=peer_bytes, local_bytes=local_bytes)


def compare(candidate, origin, prior, raw, gold):
    state_ok = candidate["state"] == gold["state"]
    mass_ok = candidate["total"] == gold["total"]
    bound = candidate["context"] == identity(origin, prior, raw, gold["seq"])
    delta = sum(a != b for x, y in zip(candidate["state"], gold["state"])
                for a, b in zip(x, y))
    return dict(peer=True, mass=mass_ok, full=state_ok, source=bound,
                joint=(mass_ok and state_ok and bound), different=delta,
                reported_minus_expected=candidate["total"] - gold["total"])
