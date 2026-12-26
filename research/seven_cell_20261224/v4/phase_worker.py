"""Artificial last-row phase. No formal input, no production dispatch."""
import ctypes as ct
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import resource
import select
import statistics
import subprocess
import sys
import tarfile
import tempfile
import time

from dispatch import LIB, bounded, check, digest, read, save

HERE = Path(__file__).resolve()
UPDATE = "c6c4ed10821f92f5ded74ae07bc4d6840a66457d26c314b004dd51f8c7448300"
SPECS = {"eligibility":(LIB,2120,1736),"update":(UPDATE,5584,592)}
N = 17


def clock():
    return time.monotonic_ns()


def pinned(root):
    for key,(pin,_,_) in SPECS.items():
        check(digest((root/(key+".so")).read_bytes())==pin,"library")
    check(digest(HERE.read_bytes())==read(root/"bindings")["worker"],"source")


def worker(root,run,start,count,deadline,stop):
    # Limits are per process, so the phase worker has 5 s total rather than 5 s per call.
    for name,n in ((resource.RLIMIT_CPU,5),(resource.RLIMIT_CORE,0),
                   (resource.RLIMIT_AS,256*1024**2),(resource.RLIMIT_FSIZE,1024**2)):
        resource.setrlimit(name,(n,n))
    pid = os.getpid()
    pinned(root)
    entries = {}
    for role in SPECS:
        f = ct.CDLL(str(root/(role+".so"))).f0
        f.argtypes = [ct.c_void_p,ct.c_size_t]*3
        f.restype = ct.c_uint32
        entries[role] = f
    save(run/f"worker-{start}.begin",dict(pid=pid,start=start,count=count,deadline=deadline))
    for i in range(start,start+count):
        line = sys.stdin.buffer.readline(256)
        check(line.endswith(b"\n"),"request")
        ix,pin = line.decode().split()
        check(int(ix)==i and clock()<deadline,"request order/deadline")
        where = run/str(i)
        raw = (where/"input").read_bytes()
        role = "eligibility" if i<16 else "update"
        exact,n,m = SPECS[role]
        check(pin==digest(raw) and len(raw)==n,"input")
        pinned(root)
        args = [bounded(b) for b in (raw,b"\xa5"*m,b"\xa5")]
        before = [bytes(a).hex() for a in args]
        save(where/"begin",dict(pid=pid,index=i,pin=pin,role=role,lib=exact,
                                deadline=deadline,before=before))
        fault = stop if i==7 else ""
        if fault=="before":
            return 41
        if fault=="inflight":
            # The observer must time out and reap this child, not wait for a reply.
            sys.stdin.buffer.read(1)
            return 42
        check(clock()<deadline,"late admission")
        t = clock()
        status = int(entries[role](ct.byref(args[0],32),n,ct.byref(args[1],32),m,ct.byref(args[2],32),0))
        ended = clock()
        if fault=="called":
            return 43
        save(where/"returned",dict(index=i,pid=pid,after=[bytes(a).hex() for a in args],
                                   status=status,entered=t,ended=ended))
        if fault=="returned":
            return 44
        if fault=="late":
            time.sleep(max(0,(deadline-clock())/1e9)+0.01)
        pinned(root)
        check(clock()<deadline,"late return")
        print(i if fault!="wrong" else i+1,flush=True)
    check(sys.stdin.buffer.readline(8)==b"close\n","close")
    if stop=="close":
        return 45
    pinned(root)
    check(clock()<deadline,"close deadline")
    save(run/f"worker-{start}.closed",dict(pid=pid,start=start,count=count,deadline=deadline))
    return 0


def validate(where,i,pid,deadline):
    raw = (where/"input").read_bytes()
    role = "eligibility" if i<16 else "update"
    exact,n,m = SPECS[role]
    before = read(where/"begin")
    after = read(where/"returned")
    check(before==dict(pid=pid,index=i,pin=digest(raw),role=role,lib=exact,deadline=deadline,
          before=[bytes(bounded(b)).hex() for b in (raw,b"\xa5"*m,b"\xa5")]),"intent")
    check(after["index"]==i and after["pid"]==pid and after["status"]==m
          and 0<after["entered"]<=after["ended"],"real reply")
    a,b,c = [bytes.fromhex(v) for v in after["after"]]
    check(a==bytes(bounded(raw)) and c==bytes(bounded(b"\xa5"))
          and len(b)==m+64 and b==bytes(bounded(b[32:-32])) and len(raw)==n,"guard")
    return b[32:-32]


def prepare(root,checkout):
    import replay
    replay.unpack(checkout,root)
    parts = (checkout/"research/cell_system_audit_20261223/learn_a1_reader555b_v1"/
             "publication-evidence-v1/parts/A1_READER555B_RAW_V1.tar.gz")
    import io
    import exact_learning
    import wire
    archive = b"".join((parts/f"part{i:03}").read_bytes() for i in range(8))
    check(digest(archive)==replay.A1,"pinned archive")
    with tarfile.open(fileobj=io.BytesIO(archive),mode="r:gz") as tar:
        (root/"update.so").write_bytes(tar.extractfile("inputs/update.so").read())
    save(root/"bindings",dict(worker=digest(HERE.read_bytes())))
    pinned(root)
    rng = random.Random(6122417)
    q = wire.Q
    cases = [dict(id=f"last-row-{j}",query=[q//3,-q//3]*6,key=[-q//4,q//4]*6,
                  theta=[0]*24+[q//2],x=[[rng.randint(-q//65,q//65) for _ in range(12)]
                                           for _ in range(16)]) for j in range(16)]
    return cases,wire,exact_learning


def request(i,cases,wire,credits):
    if i<16:
        return wire.encode_eligibility(cases[i])
    x = cases[0]
    check(len(credits)==16,"incomplete credit")
    return wire.encode_update("last-row-artificial",x["theta"],x["theta"],credits,
                              query=x["query"],key=x["key"])


def remaining(deadline):
    left = (deadline-clock())/1e9
    if left<=0:
        raise TimeoutError("absolute phase deadline")
    return left


def measure(root,folder,mode,inputs,fault=""):
    cases,wire,exact = inputs
    folder.mkdir()
    start = clock()
    deadline = start+(750_000_000 if fault in ("inflight","late") else 12_000_000_000)
    count = N if mode=="phase" else 1
    credits,frames,terminal = [],[],[]
    status = "complete"
    failure = None
    for first in range(0,N,count):
        child = subprocess.Popen([sys.executable,"-B",HERE,"worker",root,folder,
                  str(first),str(count),str(deadline),fault],stdin=subprocess.PIPE,
                  stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0)
        try:
            for i in range(first,first+count):
                where = folder/str(i)
                where.mkdir()
                raw = request(i,cases,wire,credits)
                with (where/"input").open("xb") as f:
                    f.write(raw)
                    f.flush()
                    os.fsync(f.fileno())
                save(where/"request",dict(index=i,input=digest(raw),deadline=deadline))
                remaining(deadline)
                child.stdin.write(f"{i} {digest(raw)}\n".encode())
                ready,_,_ = select.select([child.stdout],[],[],remaining(deadline))
                if not ready:
                    raise TimeoutError("unresolved in-flight request")
                line = os.read(child.stdout.fileno(),32)
                check(line==f"{i}\n".encode(),"acknowledgement sequence")
                out = validate(where,i,child.pid,deadline)
                check((where/"input").read_bytes()==raw,"original request")
                if i<16:
                    geometry = wire.decode_eligibility(raw,out)
                    phi = exact.last_row_credit_from_retained_weights(cases[i]["x"],geometry["weights"])
                    credits.append(dict(phi=phi,score=wire.Q//2,label=wire.Q*int(i%3==0),
                                 source_id=sha256(raw).digest(),eligibility_id=sha256(out).digest()))
                else:
                    decoded = wire.decode_update(raw,out)
                    exact.theta_values(decoded["theta"])
                    check(decoded["theta"]!=cases[0]["theta"],"actual update")
                remaining(deadline)
                frames.append(digest(out))
                save(where/"ack",dict(index=i,output=digest(out)))
            child.stdin.write(b"close\n")
            code = child.wait(timeout=remaining(deadline))
            check(code==0 and child.stdout.read()==b"" and child.stderr.read()==b"","worker terminal")
            opened = read(folder/f"worker-{first}.begin")
            closed = read(folder/f"worker-{first}.closed")
            check(opened==closed==dict(pid=child.pid,start=first,count=count,deadline=deadline),"scope")
            pinned(root)
            remaining(deadline)
        except (RuntimeError,TimeoutError,BrokenPipeError,subprocess.TimeoutExpired) as exc:
            status = "stopped"
            failure = str(exc)
        finally:
            if child.poll() is None:
                child.kill()
            code = child.wait()
            for channel in (child.stdin,child.stdout,child.stderr):
                channel.close()
            terminal.append([first,child.pid,code])
            save(folder/f"worker-{first}.exit",dict(pid=child.pid,code=code,reaped=True))
        if status!="complete":
            break
    elapsed = clock()-start
    if status=="complete":
        check(elapsed<deadline-start and len(frames)==N and all(r[2]==0 for r in terminal),"phase")
    elif not fault:
        raise RuntimeError(failure)
    lower = 0
    pending = 0
    for i in range(N):
        where = folder/str(i)
        if (where/"returned").exists():
            validate(where,i,terminal[i//count][1],deadline)
            lower+=1
        elif (where/"request").exists():
            pending+=1
    return dict(status=status,workers=len(terminal),all_reaped=True,
                confirmed_lower=lower,upper=lower+pending,acks=len(frames),reserved=N,
                wall_ns=elapsed,terminal_codes=[r[2] for r in terminal],automatic_retries=0,
                used_update=status=="complete",outputs=frames)


def study(checkout):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        inputs = prepare(root,checkout)
        pairs = []
        reference = None
        for i in range(4):
            pair = {}
            for mode in (("fresh","phase") if i%2==0 else ("phase","fresh")):
                rec = measure(root,root/f"{mode}-{i}",mode,inputs)
                frames = rec.pop("outputs")
                if reference is None:
                    reference = frames
                check(reference==frames and rec["confirmed_lower"]==N,"all outputs")
                pair[mode] = rec
            pairs.append(pair)
        faults = {}
        for key in ("before","called","returned","wrong","close","inflight","late"):
            r = measure(root,root/key,"phase",inputs,key)
            frames = r.pop("outputs")
            check(frames==reference[:len(frames)] and r["status"]=="stopped" and r["workers"]==1,
                  "stopped prefix")
            expected = (7,8,7) if key in ("before","called","inflight") else (
                (17,17,17) if key=="close" else (8,8,7))
            check((r["confirmed_lower"],r["upper"],r["acks"])==expected,"unresolved accounting")
            faults[key] = r
        med = {k:statistics.median(p[k]["wall_ns"] for p in pairs) for k in ("fresh","phase")}
        return dict(synthetic=True,formal=False,source=digest(HERE.read_bytes()),specs=SPECS,
                    frames=reference,pairs=pairs,faults=faults,medians_ns=med,
                    fresh_over_phase=med["fresh"]/med["phase"])


if __name__=="__main__":
    if sys.argv[1]=="worker":
        raise SystemExit(worker(Path(sys.argv[2]),Path(sys.argv[3]),*map(int,sys.argv[4:7]),sys.argv[7]))
    print(json.dumps(study(Path(sys.argv[1]).resolve()),indent=2,sort_keys=True))
