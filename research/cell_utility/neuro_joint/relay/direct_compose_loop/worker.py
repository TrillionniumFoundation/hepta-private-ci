"""One sender interpreter for a single projected simulation archive."""
from time import process_time_ns,perf_counter_ns
import sys,socket,json
from ..direct_repeated.study import check
from ..direct_compose_state.simulator import env,Action
from ..direct_compose_rank.candidate import Candidate,frame
from ..direct_compose_schema.codec import Codec,schema
from .wire import Stream,BEGIN,GET,ACK,END,FIN,DECISION,difference,pack,MODES
from prefix import encoded


def reply(engine,fixture):
    writes = tuple(Action(name,args) for name,args in fixture[0])
    run = engine.replay(writes)
    return Candidate(len(writes),len(run.end),fixture[1],any(run.errors),encoded(run.end))


def serve(stream,engine,fixtures,codec,cache):
    reports = []
    while True:
        command = stream.code()
        if command==FIN:
            stream.message(FIN)
            return reports
        check(command==BEGIN,"start")
        mode = MODES[stream.code()]
        stream.message(ACK)
        before = stream.counts()
        started = process_time_ns()
        service = encode = 0
        last = -1
        calls = packets = writes = 0
        while True:
            idx = stream.code()
            if idx==END:
                diff = difference(before,stream.counts())
                diff[1] -= 1
                reports.append(dict(counts=diff,cpu_ns=process_time_ns()-started,
                   service_ns=service,encode_ns=encode,calls=calls,packets=packets,writes=writes))
                stream.message(END)
                break
            check(last<idx<len(fixtures)<=DECISION,"dispatch")
            last = idx
            t = process_time_ns()
            c = cache[idx] if cache is not None else reply(engine,fixtures[idx])
            metadata = frame(c,"local")+(pack(">I",len(c.delta)) if c.rows else b"")
            calls += 1
            writes += c.count
            service += process_time_ns()-t
            stream.send(metadata)
            step = stream.code()
            if step==GET:
                check(c.rows>0,"nonempty")
                t = process_time_ns()
                body = codec.encode(c.delta,mode)
                encode += process_time_ns()-t
                stream.send(body)
                check(stream.code()==ACK,"receipt")
                packets += 1
                step = stream.code()
            check(DECISION<=step<DECISION+3,"selection")


def worker(fd,archive,domain,slot,prepared):
    t0,p0 = perf_counter_ns(),process_time_ns()
    stream = Stream(socket.socket(fileno=int(fd)))
    body = sys.stdin.buffer.read()
    fixtures = json.loads(body)
    engine = env(archive,domain)
    codec = Codec(schema(engine.base))
    c = process_time_ns()
    cache = [reply(engine,item) for item in fixtures] if prepared=="cache" else None
    cache_cpu = process_time_ns()-c
    marker = stream.receive(4)
    check(marker==bytes([1,int(slot),int(domain=="retail"),int(prepared=="cache")]),"profile")
    opening = dict(wall_ns=perf_counter_ns()-t0,cpu_ns=process_time_ns()-p0,
                   cache_cpu_ns=cache_cpu,bootstrap=len(body),cached=len(cache) if cache else 0,
                   cache_writes=sum(t.count for t in cache) if cache else 0)
    stream.message(ACK)
    try:
        result = serve(stream,engine,fixtures,codec,cache)
        return dict(opening=opening,blocks=result,total=stream.counts())
    finally:
        stream.peer.close()


if __name__=="__main__":
    print(encoded(worker(*sys.argv[1:])).decode())
