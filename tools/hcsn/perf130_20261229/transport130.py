"""Ownerless image transport. Linux, same pre-verified libtest executable only."""
from contextlib import contextmanager
import fcntl
from hashlib import sha256
import os
import subprocess
from time import monotonic_ns

EMIT = "authbus_dispatch::tests::empty_schema::reg130::fresh_batch_transport"
TX, RX = "HEPTA_REG130_TX", "HEPTA_REG130_RX"
MAGIC = b"HP130v1\0"
LIMIT = 16 << 20
# Linux UAPI include/uapi/linux/fcntl.h. Some CPython builds omit these names.
SEALS = 0x8 | 0x2 | 0x4 | 0x1
ADD_SEALS = getattr(fcntl, "F_ADD_SEALS", 1033)
GET_SEALS = getattr(fcntl, "F_GET_SEALS", 1034)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unpack(raw, nonce, digest):
    require(sha256(raw).hexdigest() == digest, "image digest")
    require(raw[:8] == MAGIC and raw[8:40] == nonce and len(nonce) == 32 and any(nonce), "frame")
    pos = 40
    images = []
    for _ in range(2):
        size = int.from_bytes(raw[pos:pos + 8], "little")
        require(4096 <= size <= LIMIT, "image length")
        pos += 8
        image = raw[pos:pos + size]
        require(len(image) == size and image.startswith(b"SQLite format 3\0"), "SQLite")
        images.append(image)
        pos += size
    require(len(raw) == pos + 32 and any(raw[pos:]), "frontier")
    return (*images, raw[pos:])


def receive(fd, nonce, digest):
    require(fcntl.fcntl(fd, GET_SEALS) & SEALS == SEALS, "unsealed")
    size = os.fstat(fd).st_size
    require(8280 <= size <= 2 * LIMIT + 88, "wire length")
    return unpack(os.pread(fd, size + 1, 0), nonce, digest)


@contextmanager
def exchange(emit):
    require(TX not in os.environ and RX not in os.environ, "unexpected template")
    nonce = os.urandom(32)
    fd = os.memfd_create("batch130", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    try:
        require(fd > 2 and os.getpid() > 1, "fd or pid")
        digest = emit(fd, nonce)
        fcntl.fcntl(fd, ADD_SEALS, SEALS)
        memory, evidence, frontier = receive(fd, nonce, digest)
        spec = f"{os.getpid()} {fd} {nonce.hex()} {digest}"
        report = dict(nonce=nonce.hex(), sha256=digest, seals=SEALS,
                      lengths=[len(memory), len(evidence)], frontier=frontier.hex())
        yield spec, report
    finally:
        os.close(fd)


def produce(program, fd, nonce):
    env = dict(os.environ, RUST_TEST_THREADS="2")
    for key in list(env):
        if key.startswith("HEPTA_PUBLISHED_TEST_"):
            del env[key]
    env[TX] = f"{fd} {nonce.hex()}"
    result = subprocess.run([program, "--exact", EMIT, "--nocapture"], env=env,
                            pass_fds=(fd,), stdin=subprocess.DEVNULL, capture_output=True,
                            timeout=35, check=True)
    lines = result.stdout.decode().splitlines()
    require(sum("1 passed; 0 failed" in x for x in lines) == 1, "builder status")
    [record] = [x for x in lines if x.startswith("REG130_GENERATED ")]
    _, token, digest = record.split()
    require(token == nonce.hex(), "emitter nonce")
    return digest


@contextmanager
def prepare(mode, program, usage):
    require(mode in ("R", "T") and TX not in os.environ and RX not in os.environ, "dirty init")
    if mode == "R":
        yield None
        return
    before = usage()
    t0 = monotonic_ns()
    with exchange(lambda fd, nonce: produce(program, fd, nonce)) as (spec, meta):
        meta.update(wall_ns=monotonic_ns() - t0, cpu_before=before["usage_usec"],
                    cpu_after=usage()["usage_usec"])
        os.environ[RX] = spec
        try:
            yield meta
        finally:
            del os.environ[RX]
