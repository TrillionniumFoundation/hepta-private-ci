"""Compare two ways to start one Linux child per synthetic HIA call."""
import ctypes as ct
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import statistics
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve()
LIB = "be34e0c89ed0d670de1922dc5969e2339743aa47c6c4367e7a34bbe5f8ca10c8"
FAULTS = {"intent":61, "called":62, "returned":63, "expired":64}
SIZE = 32


def check(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def digest(raw):
    return sha256(raw).hexdigest()


def save(path, value):
    with path.open("xb") as file:
        file.write(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())
        file.flush()
        os.fsync(file.fileno())
    directory = os.open(path.parent, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def read(path):
    return json.loads(path.read_bytes())


def bounded(buf):
    return ct.create_string_buffer(b"\xd3"*32 + buf + b"\x3d"*32, len(buf)+64)


def child(root, dest, index, request_sha, deadline, stop):
    if time.monotonic_ns() >= deadline:
        return FAULTS["expired"]
    resource.setrlimit(resource.RLIMIT_CORE, (0,0))
    resource.setrlimit(resource.RLIMIT_CPU, (5,5))
    resource.setrlimit(resource.RLIMIT_AS, (256*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024**2,)*2)
    lib = root/"eligibility.so"
    raw = (root/f"request{index}").read_bytes()
    check(digest(raw)==request_sha and len(raw)==2120 and digest(lib.read_bytes())==LIB, "pins")
    entry = ct.CDLL(str(lib)).f0
    entry.argtypes = [ct.c_void_p,ct.c_size_t]*3
    entry.restype = ct.c_uint32
    source, output, work = [bounded(body) for body in (raw,b"\xa5"*1736,b"\xa5")]
    before = [bytes(v) for v in (source,output,work)]
    intent = dict(pid=os.getpid(), index=index, input_sha256=request_sha, library=LIB,
                  before=[v.hex() for v in before], deadline_ns=deadline)
    save(dest/"begin", intent)
    if stop=="intent":
        return FAULTS[stop]
    check(time.monotonic_ns()<deadline, "entry too late")
    args = [ct.byref(source,32),2120,ct.byref(output,32),1736,ct.byref(work,32),0]
    start = time.perf_counter_ns()
    returned = int(entry(*args))
    duration = time.perf_counter_ns()-start
    if stop=="called":
        return FAULTS[stop]
    save(dest/"return", dict(index=index,pid=os.getpid(),status=returned,native_ns=duration,
         after=[bytes(v).hex() for v in (source,output,work)]))
    if stop=="returned":
        return FAULTS[stop]
    check(digest(lib.read_bytes())==LIB and time.monotonic_ns()<deadline, "late or changed")
    return 0


def validate(root, dest, index, pid, deadline):
    raw = (root / f"request{index}").read_bytes()
    first, last = read(dest/"begin"), read(dest/"return")
    check(first["index"]==last["index"]==index and first["pid"]==last["pid"]==pid
          and first["deadline_ns"]==deadline and first["input_sha256"]==digest(raw)
          and first["library"]==LIB and last["status"]==1736, "receipt")
    before = [bytes.fromhex(n) for n in first["before"]]
    after = [bytes.fromhex(n) for n in last["after"]]
    check(before==[bytes(bounded(v)) for v in (raw,b"\xa5"*1736,b"\xa5")], "before")
    check(before[0]==after[0] and before[2]==after[2] and len(after[1])==1800
          and before[1][:32]==after[1][:32] and before[1][-32:]==after[1][-32:], "guard or input")
    out = after[1][32:-32]
    check(out[:8]==b"HPLAEO01" and out[8:192]==raw[8:192], "wire header")
    return out, last["native_ns"]


def supervise(root, trial, mode, faults):
    check(mode in ("fork","fresh") and len(list(Path("/proc/self/task").iterdir()))==1, "supervisor")
    schedule = list(FAULTS) if faults else ["ok"]*SIZE
    for i, stop in enumerate(schedule):
        dest = trial / str(i)
        dest.mkdir()
        deadline = time.monotonic_ns() + (0 if stop=="expired" else 10_000_000_000)
        pin = digest((root / f"request{i}").read_bytes())
        if mode=="fresh":
            task = subprocess.Popen([sys.executable,"-B",HERE,"child",root,dest,str(i),pin,
                                     str(deadline),stop], stdin=subprocess.DEVNULL)
            pid = task.pid
            # On this Python a timed Popen.wait polls with backoff. Both arms
            # must block on child exit. The supervisor timeout is common.
            exitcode = task.wait()
        else:
            pid = os.fork()
            if not pid:
                try:
                    os._exit(child(root,dest,i,pin,deadline,stop))
                except BaseException:
                    os._exit(70)
            _, status = os.waitpid(pid,0)
            exitcode = os.waitstatus_to_exitcode(status)
        finished = time.monotonic_ns()
        check(exitcode==FAULTS.get(stop,0), "unexpected child status")
        if exitcode==0:
            validate(root,dest,i,pid,deadline)
            check(finished<deadline and time.monotonic_ns()<deadline, "late")
        save(dest/"exit", dict(pid=pid, deadline_ns=deadline, finished_ns=finished,
                               status=exitcode, accepted=exitcode==0))


def measure(root, trial, mode, faults=False):
    trial.mkdir()
    start = time.perf_counter_ns()
    subprocess.run([sys.executable,"-B",HERE,"supervisor",root,trial,mode,str(int(faults))],
                   check=True, timeout=90)
    elapsed = time.perf_counter_ns()-start
    calls, native, observed = [], [], {}
    for i, stop in enumerate(list(FAULTS) if faults else ["ok"]*SIZE):
        dest = trial / str(i)
        seen = read(dest/"exit")
        check(seen["status"]==FAULTS.get(stop,0) and seen["accepted"]==(not faults), "exit")
        actual = {p.name for p in dest.iterdir()}
        if stop=="expired":
            check(actual=={"exit"}, "expired entry")
            observed[stop]="refused"
        elif stop in ("intent","called"):
            check(actual=={"begin","exit"}, "unknown call must stay unresolved")
            observed[stop]="unresolved"
        else:
            check(actual=={"begin","return","exit"}, "receipt set")
            out, ns = validate(root, dest, i, seen["pid"], seen["deadline_ns"])
            if stop=="returned":
                observed[stop]="unacknowledged"
            else:
                check(seen["finished_ns"]<seen["deadline_ns"], "expiry")
                calls.append(out)
                native.append(ns)
    if faults:
        return observed
    return calls, {"total_ns":elapsed,"f0_ns":sum(native),"child_exits":len(calls),
                   "output_digest":digest(b"".join(calls))}


def inputs(root, checkout):
    # Keep NumPy, SciPy and their thread pools out of both supervisor types.
    import replay
    replay.unpack(checkout, root)
    import feature_native as feature
    import wire
    directory = root/"feature"
    directory.mkdir()
    batch = feature.begin_features(directory, *replay.synthetic(directory,1,feature))
    for i in range(SIZE):
        out = directory/str(i)
        out.mkdir()
        req = feature.feature_input(out,batch,i,wire)
        raw = Path(req["input"]["path"]).read_bytes()
        wire.verify_binding(raw)
        (root/f"request{i}").write_bytes(raw)


def benchmark(checkout):
    with tempfile.TemporaryDirectory(prefix="hepta-dispatch-") as folder:
        root = Path(folder).resolve()
        inputs(root,checkout)
        expected, records = None, []
        methods = ["fresh","fork"]
        for j in range(4):
            order = methods if j%2==0 else methods[::-1]
            pair = {"order":order}
            for mode in order:
                calls, stats = measure(root,root/f"{j}-{mode}",mode)
                if expected is None:
                    expected = calls
                check(len(calls)==SIZE and calls==expected, "matched output")
                pair[mode]=stats
            records.append(pair)
        interruptions = {mode:measure(root,root/f"stop-{mode}",mode,True) for mode in methods}
        medians = {mode:statistics.median(p[mode]["total_ns"] for p in records) for mode in methods}
        return {"scope":"isolated synthetic Linux child transport only", "python":sys.version.split()[0],
                "paired_blocks":records, "medians_ns":medians, "interruptions":interruptions,
                "fresh_over_fork":medians["fresh"]/medians["fork"], "library":LIB,
                "total_children":4*2*SIZE+2*len(FAULTS), "accepted":4*2*SIZE, "mismatches":0}


if __name__=="__main__":
    if sys.argv[1]=="child":
        sys.exit(child(Path(sys.argv[2]),Path(sys.argv[3]),int(sys.argv[4]),
                       sys.argv[5],int(sys.argv[6]),sys.argv[7]))
    elif sys.argv[1]=="supervisor":
        supervise(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4],bool(int(sys.argv[5])))
    else:
        print(json.dumps(benchmark(Path(sys.argv[1])),indent=2,sort_keys=True,allow_nan=False))
