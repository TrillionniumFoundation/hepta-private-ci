"""Compare a native HIA count kernel against dense moments and a C++ decoder."""
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

import numpy as np

from compact import D, development, moments, solve, q24
from evaluate_compact import locked
from native_residual import PINS
from prefix import DOMAINS, HERE, require


def pack(x,y,actions):
    require(x.shape == (len(y),D) and 1 <= len(y) <= 8192 and 1 <= actions <= 16, "shape")
    require(x.dtype == np.uint8 and (x <= 1).all() and (x[:,-1] == 1).all(), "binary")
    require(y.dtype.kind in "iu" and (y >= 0).all() and (y < actions).all(), "targets")
    row, col = np.nonzero(x)
    # Leave exactly one byte after the active features of each row for its label.
    where = row + np.arange(len(row))
    wire = np.empty(len(row)+len(y),np.uint8)
    wire[where] = col
    wire[where[col == 64]+1] = 65+y
    return bytes([actions])+wire.tobytes()


def kernel(lib,symbol):
    fn = getattr(ct.CDLL(str(lib)),symbol)
    fn.argtypes = [ct.c_void_p,ct.c_uint64]*3
    fn.restype = ct.c_uint64
    return fn


def arguments(data,cap):
    guard = b"guard-v1"
    inputs = (data,b"\xdb"*cap,b"\x27"*32)
    buffers = [ct.create_string_buffer(guard+v+guard) for v in inputs]
    args = [(ct.addressof(b)+len(guard),len(v)) for b,v in zip(buffers,inputs,strict=True)]

    def verify(expected):
        for j,(b,v) in enumerate(zip(buffers,inputs,strict=True)):
            want = (expected+v[len(expected):]) if j==1 else v
            require(b.raw == guard+want+guard+b"\0","output or guard mismatch")
    return tuple(v for pair in args for v in pair), verify


def controls(native):
    rng = np.random.default_rng(52826)
    passed = 0
    for a in range(1,17):
        for n,p in ((1,0),(3,1),(257,0.17),(513,0.51)):
            x = (rng.random((n,D)) < p).astype(np.uint8)
            x[:,-1] = 1
            y = rng.integers(a,size=n)
            raw = pack(x,y,a)
            result = moments(x,y,a).astype("<u2").tobytes()
            for f in native:
                args, verify = arguments(raw,len(result)+9)
                require(f(*args)==0,"valid case rejected")
                verify(result)
            passed += 1
    for x in [np.ones((8192,D),np.uint8),np.eye(1,D,64,dtype=np.uint8).repeat(8192,axis=0)]:
        y = np.full(len(x),15)
        result = moments(x,y,16).astype("<u2").tobytes()
        for f in native:
            args, verify = arguments(pack(x,y,16),len(result))
            require(f(*args)==0,"capacity")
            verify(result)
        passed += 1
    malformed = [b"",bytes([1,64]), bytes([0,64,65]), bytes([17,64,66]),
                 bytes([1,3,2,64,65]), bytes([1,2,2,64,65]), bytes([2,1,67]),
                 bytes([1,64,66]), bytes([1,64,64,65]), bytes([1,64,65,4]),
                 bytes([1,64,65,64]), bytes([1,64,65,65]), bytes([1])+bytes([64,65])*8193,
                 bytes([16])+bytes(range(65))+bytes([80])+bytes([64,81])]
    bad = [(b,10530) for b in malformed]+[(bytes([1,64,65]),130*66-1)]
    for raw,size in bad:
        for f in native:
            args, verify = arguments(raw,size)
            require(f(*args)==1, "invalid case accepted")
            verify(b"")
    return {"valid_per_backend":passed,"refused_per_backend":len(bad)}


def measure(data,native):
    x,y,a = data.x,data.y,data.actions
    expected = moments(x,y,a)
    wire = pack(x,y,a)
    raw = expected.astype("<u2").tobytes()
    args,verify = arguments(wire,len(raw))
    answers = []
    for k in range(-1,9):
        each = {}
        for j in [(k+i)%4 for i in range(4)]:
            tick = clock()
            if j < 2:
                status = native[j](*args)
            elif j==2:
                packed = pack(x,y,a)
            else:
                matrix = moments(x,y,a)
            each[("hia","cpp","pack","dense")[j]] = clock()-tick
            if j < 2:
                require(status==0,"public return")
                verify(raw)
            elif j==2:
                require(packed==wire,"packing")
            else:
                require(np.array_equal(matrix,expected),"dense")
        if k >= 0:
            answers.append(each)
    # Independently copy output from a fresh HIA invocation into the solver.
    args2, verify2 = arguments(wire,len(raw))
    require(native[0](*args2)==0, "fresh return")
    verify2(raw)
    observed = np.frombuffer(ct.string_at(args2[2],len(raw)),dtype="<u2").astype("<i8")
    actual = solve(observed.reshape(expected.shape))
    require(np.array_equal(q24(actual),q24(solve(expected))),"head mismatch")
    return dict(rows=len(y),bytes_in=len(wire),bytes_out=len(raw),
                compact_head_sha256=sha256(actual.tobytes()).hexdigest(),
                counters=len(observed),weight_words=actual.size,
                median_ns={k:median(a[k] for a in answers) for k in answers[0]},
                samples_ns=answers)


def main(root,chain,upstream,boot,checkout):
    file = checkout/"hia_residual_probe.py"
    require(sha256(file.read_bytes()).hexdigest()==PINS[file.name],"probe")
    sys.path.insert(0,str(checkout))
    import hia_residual_probe as loader
    _,exe,_ = loader.pinned_source(chain,upstream,boot/"native-compiler")
    source = (HERE/"sparse_counts.hepta").read_bytes()
    info = {"source_sha256":sha256(source).hexdigest()}
    with TemporaryDirectory() as tmp:
        start = clock()
        so,info["build"] = loader.build_kernel(source,exe,Path(tmp))
        info["hia_build_ns"] = clock()-start
        cpp = Path(tmp)/"reference.so"
        start = clock()
        subprocess.run(["g++","-std=c++17","-O3","-Wall","-Wextra","-Werror","-fPIC",
                        "-shared",str(HERE/"count_reference.cc"),"-o",str(cpp)],check=True)
        info["cpp_build_ns"] = clock()-start
        native = [kernel(so,"f0"),kernel(cpp,"reference")]
        info["controls"] = controls(native)
        for domain in DOMAINS:
            _,data,_ = development(root,domain)
            info[domain] = measure(data,native)
            require(info[domain]["compact_head_sha256"] ==
                    locked()[domain]["digest"]["direct_1_0"],"frozen model")
    print(json.dumps(info,indent=2,sort_keys=True))


if __name__=="__main__":
    main(*(Path(arg).resolve() for arg in sys.argv[1:]))
