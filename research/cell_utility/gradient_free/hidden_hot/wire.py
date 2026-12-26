"""Inherited Unix socket pair, JSON metadata and at most one binary block."""
import json
import os
import socket
from struct import Struct
import subprocess
import sys

HEADER = Struct("!II")
CAP = 4*1024**2


def send(sock, obj, body=b""):
    doc = json.dumps(obj, allow_nan=False, separators=(",", ":")).encode()
    if len(doc)+len(body) > CAP:
        raise ValueError("oversized frame")
    frame = HEADER.pack(len(doc), len(body))+doc+body
    sock.sendall(frame)
    return len(frame)


def read(sock, n):
    out = bytearray(n)
    view = memoryview(out)
    while view:
        got = sock.recv_into(view)
        if not got:
            raise EOFError
        view = view[got:]
    return bytes(out)


def receive(sock):
    n, m = HEADER.unpack(read(sock, HEADER.size))
    if n+m > CAP:
        raise ValueError("bad frame length")
    return json.loads(read(sock, n)), read(sock, m), n+m+HEADER.size


class Peer:
    def __init__(self, role, *args):
        a, b = socket.socketpair()
        a.settimeout(180.)
        self.sock = a
        env = os.environ.copy()
        for var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
            env[var] = "1"
        with b:
            cmd = [sys.executable, "-B", "-m", "gradient_free.hidden_hot."+role, str(b.fileno()),
                   *map(str, args)]
            self.proc = subprocess.Popen(cmd, pass_fds=(b.fileno(),), stdin=subprocess.DEVNULL,
                                         stdout=subprocess.DEVNULL, env=env)

    def request(self, doc, body=b""):
        sent = send(self.sock, doc, body)
        obj, blob, incoming = receive(self.sock)
        return obj, blob, sent+incoming

    def close(self):
        self.sock.close()
        try:
            return self.proc.wait(timeout=40.)
        except subprocess.TimeoutExpired:
            self.proc.terminate()
            return self.proc.wait(timeout=10.)
