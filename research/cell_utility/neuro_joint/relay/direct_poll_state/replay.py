import resource,socket
from multiprocessing import get_context
from .interface import ct,stamp,elapsed,check
from .machine import frame,scenario


def read(sock,n):
    buf = bytearray()
    while len(buf)<n:
        part = sock.recv(n-len(buf))
        if not part:
            return None
        buf.extend(part)
    return bytes(buf)


def worker(kernel,child,parent,interrupted):
    parent.close()
    try:
        reply = ct.create_string_buffer(3)
        child.sendall(b"R")
        while True:
            item = read(child,3)
            if item is None:
                check(interrupted,"short read")
                return
            check(kernel(item,3,reply,3)==0,"step")
            raw = reply.raw
            child.sendall(raw)
            if raw[2]>>5>=2:
                break
        child.sendall(b"D")
        check(read(child,1)==b"A","close acknowledgment")
    finally:
        child.close()


def child_cpu():
    info = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round(1e9*(info.ru_stime+info.ru_utime))


def replay(kernel,n,mismatch=False,interrupted=False):
    t = stamp()
    plan = scenario(n,mismatch)
    preparation = elapsed(t)
    before = child_cpu()
    t = stamp()
    ctx = get_context("fork")
    parent,child = socket.socketpair(socket.AF_UNIX,socket.SOCK_STREAM)
    parent.settimeout(10)
    child.settimeout(10)
    job = ctx.Process(target=worker,args=(kernel,child,parent,interrupted))
    job.start()
    child.close()
    try:
        check(read(parent,1)==b"R","ready")
        startup = elapsed(t)
        t = stamp()
        if interrupted:
            parent.sendall(bytes(2))
            parent.shutdown(socket.SHUT_WR)
            check(parent.recv(1)==b"","no reply")
            io = elapsed(t)
            t = stamp()
            totals = dict(bytes=3,steps=0,partial=2,terminal=None)
        else:
            raw = frame(0,0,n,0)
            for tag,expected in plan:
                tx = raw[:2]+bytes([(raw[2]&31)+tag*32])
                parent.sendall(tx)
                raw = read(parent,3)
                check(raw==expected,"dependent round")
            io = elapsed(t)
            t = stamp()
            check(read(parent,1)==b"D","complete")
            parent.sendall(b"A")
            totals = dict(bytes=6*len(plan)+3,steps=len(plan),partial=0,terminal=raw[2]>>5)
    finally:
        parent.close()
        job.join(10)
        if job.is_alive():
            job.terminate()
            job.join(10)
        check(job.exitcode==0,"clean child")
        job.close()
    return totals,dict(preparation=preparation,startup=startup,turns=io,close=elapsed(t),
                       child_cpu=child_cpu()-before)


def driver(ops,x,y,reverse):
    t = stamp()
    tx = ct.create_string_buffer(x,len(x))
    empty = b"\xff"*len(y)
    rx = ct.create_string_buffer(empty,len(y))
    drive = ops["drive"]
    dur = elapsed(t)
    times = {k:[] for k in ("empty","c","hia")}
    for j in range(7):
        for name in (list(times)[::-1] if (j+reverse)%2 else list(times)):
            rx.raw = empty
            fn = ops[name]
            t = stamp()
            status = drive(fn,tx,len(x),rx,len(y))
            times[name].append(elapsed(t))
            check(status==0 and tx.raw==x and rx.raw==(empty if name=="empty" else y),"whole corpus")
    return dict(setup=dur,times=times)


def measured(ops,n,reverse):
    samples = {"c":[],"hia":[]}
    reports = {}
    for j in range(7):
        for name in (list(samples)[::-1] if (j+reverse)%2 else list(samples)):
            counts,timing = replay(ops[name],n)
            samples[name].append(timing)
            check(reports.setdefault("complete",counts)==counts,"same counters")
    for name in samples:
        for tag,options in (("lost",dict(interrupted=True)),("mismatch",dict(mismatch=True))):
            counts,_ = replay(ops[name],n,**options)
            check(reports.setdefault(tag,counts)==counts,"same failure")
    return reports,samples
