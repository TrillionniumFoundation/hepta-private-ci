"""Pinned local test peer for the two different HIA calling conventions."""
import ctypes as ct
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import tempfile
import threading

LOCK = "f8c31e811b4f5921bf8eaee00649f78d40e93f0848abfc45c1660cbe3d304046"
H = 8 << 24
GUARD = bytes.fromhex("90c4d64b59a5424eb855d001adfaa475")
ROUNDS = ([1,4,1,3,3], [0,0,4,1,3,3], [4,1,3,3,3,3,4,4,3,3,1,4,1,3,3], [])


def check(ok, why):
    if not ok:
        raise ValueError(why)


def pin(src):
    return sha256(src).hexdigest()


def image(path, item, name, keep):
    data = path.read_bytes()
    check(pin(data) == item["elf"] and len(data) == item["elf_bytes"], "library bytes")
    fd = os.memfd_create("paired-research", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    keep.append(fd)
    check(os.write(fd, data) == len(data), "copy")
    fcntl.fcntl(fd, getattr(fcntl,"F_ADD_SEALS",1033), 15)
    check(fcntl.fcntl(fd, getattr(fcntl,"F_GET_SEALS",1034)) == 15, "seals")
    check(os.pread(fd, len(data), 0) == data, "sealed bytes")
    lib = ct.CDLL(f"/proc/self/fd/{fd}", mode=os.RTLD_LOCAL|os.RTLD_NOW)
    fn = getattr(lib, name)
    start = ct.cast(fn, ct.c_void_p).value - item["symbols"][name]
    check(pin(ct.string_at(start,item["text_bytes"])) == item["text_sha256"], "mapped text")
    fn.restype = ct.c_uint64
    return fn


class Kernels:
    def __init__(self, register, temporal):
        self.fds = []
        raw = Path(__file__).with_name("pair_lock.json").read_bytes()
        check(pin(raw) == LOCK, "manifest")
        lock = json.loads(raw)
        self.register = image(register, lock["register"], "f0", self.fds)
        self.register.argtypes = [ct.c_void_p,ct.c_uint64]*3
        self.temporal = image(temporal, lock["temporal"], "temporal_q24", self.fds)
        self.temporal.argtypes = [ct.c_uint64]*4
        self.text = sum(lock[key]["text_bytes"] for key in ("register","temporal"))

    def close(self):
        for fd in self.fds:
            os.close(fd)
        self.fds.clear()

    def transition(self, source, command):
        check(len(source) == len(command) == 68, "frame")
        old = (source, b"\x6d"*88, command)
        bufs = [ct.create_string_buffer(GUARD+x+GUARD, len(x)+32) for x in old]
        args = [v for b,x in zip(bufs,old) for v in (ct.addressof(b)+16,len(x))]
        ret = self.register(*args)
        check(ret >> 32 == 0, "borrowed buffer admission")
        for buf in bufs:
            check(buf.raw[:16] == buf.raw[-16:] == GUARD, "protected bytes")
        new = [b.raw[16:-16] for b in bufs]
        check((new[0],new[2]) == (source,command), "input stability")
        check(ret == 88, "register rejection")
        return struct.pack("<I",ret)+new[1]

    def step(self, body):
        a,b,t,d = struct.unpack("<qqQQ", body)
        check(abs(a)<=H and abs(b)<=H and 0<t<=86_400_000_000 and d>0, "clock bounds")
        v = self.temporal(a+H,b+H,t,d)-H
        n = t*a+d*b
        check(v == (1 if n>=0 else -1)*(abs(n)//(t+d)), "time step")
        return struct.pack("<q",v)


def read(sock,n):
    buf = bytearray()
    while len(buf)<n:
        part = sock.recv(n-len(buf))
        check(part,"short read")
        buf.extend(part)
    return bytes(buf)


def serve(server, api, rows):
    # The four Rust processes share no socket. Even the last read-only phase
    # must explicitly close an empty session and acknowledge completion.
    for i,expected in enumerate(ROUNDS):
        digest = sha256()
        with server.accept()[0] as peer:
            peer.settimeout(12)
            check(read(peer,1)==bytes([i]), "stage")
            for operation in expected:
                kind = read(peer,1)
                check(kind == (b"T" if operation==0 else b"M"), "next kernel")
                body = read(peer,32 if operation==0 else 136)
                if operation:
                    check(struct.unpack_from("<Q",body,76)[0]==operation, "command")
                    reply = api.transition(body[:68],body[68:])
                else:
                    reply = api.step(body)
                digest.update(kind+body+reply)
                peer.sendall(reply)
            check(read(peer,1)==b"D" and peer.recv(1)==b"", "session boundary")
            peer.sendall(b"Y")
        rows.append(dict(stage=i, register=len(expected)-expected.count(0),
                         trace=expected.count(0), exchange=digest.hexdigest()))


def trial(crate, register, temporal):
    api = Kernels(register,temporal)
    rows, errors = [], []
    try:
        with tempfile.TemporaryDirectory(prefix="hj-") as td, socket.socket(socket.AF_UNIX) as s:
            channel = str(Path(td)/"paired")
            s.bind(channel)
            s.listen(1)
            s.settimeout(300)
            def run():
                try:
                    serve(s,api,rows)
                except Exception as exc:
                    errors.append(exc)
            t = threading.Thread(target=run,daemon=True)
            t.start()
            env = dict(os.environ, HEPTA_TEST_PAIR_SOCKET=channel)
            env.pop("HEPTA_TEST_PAIR_PHASE",None)
            completed = subprocess.run(["just","test","-p","codex-hepta-neuron","--locked"],
                                       cwd=crate,env=env,stdout=sys.stderr,stderr=sys.stderr)
            if errors:
                raise errors[0]
            completed.check_returncode()
            t.join(10)
            check(not t.is_alive() and not errors and len(rows)==4, "missing paired execution")
            return dict(manifest=LOCK, program=pin(Path(__file__).read_bytes()), runs=rows,
                        mapped_text=api.text, sealed=2, live_model=False)
    finally:
        api.close()


if __name__ == "__main__":
    print(json.dumps(trial(*(Path(x).resolve() for x in sys.argv[1:])),sort_keys=True))
