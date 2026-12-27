"""Buffered count, phase or indexed contexts on one TCP sender."""
import socket,sys,json
from time import perf_counter_ns,process_time_ns
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_compose_state.simulator import env
from ..direct_compose_schema.codec import Codec
from ..direct_compose_loop.wire import BEGIN,END,ACK,FIN,difference
from ..direct_compose_loop.worker import reply
from ..direct_compose_wave.worker import Active
from ..direct_compose_wave.wire import Counted
from .compact import Context,Reader,FORMATS


def serve(peer,fetch,size,codec):
    reports = []
    while True:
        code = peer.code()
        if code==FIN:
            peer.message(FIN)
            return reports
        check(code==BEGIN,"begin")
        flag = peer.code()
        check(flag<6,"profile")
        batch = Active(fetch,size,codec,("raw","zlib")[flag%2])
        context = Context(FORMATS[flag//2],size)
        source = Reader(peer)
        peer.message(ACK)
        before,sent = peer.counts(),peer.sends
        start = process_time_ns()
        while True:
            commands = context.decode(source.byte)
            if commands is None:
                break
            data = b"".join(batch.apply(k,c) for k,c in commands)
            if data:
                peer.send(data)
        context.close()
        check(source.pos==len(source.buf),"post-barrier data")
        row = batch.finish()
        row.update(cpu_ns=process_time_ns()-start,counts=difference(before,peer.counts()),
                   sends=peer.sends-sent,escapes=context.escapes,reads=source.reads)
        row["counts"][1] -= 1
        reports.append(row)
        peer.message(END)


def worker(fd,archive,domain,slot):
    t,cpu = perf_counter_ns(),process_time_ns()
    peer = Counted(socket.socket(fileno=int(fd)))
    try:
        data = sys.stdin.buffer.read()
        fixtures = json.loads(data)
        engine = env(archive,domain)
        codec = Codec()
        check(peer.receive(4)==bytes([3,int(slot),int(domain=="retail"),0]),"setup")
        opening = dict(bootstrap=len(data),wall_ns=perf_counter_ns()-t,cpu_ns=process_time_ns()-cpu)
        peer.message(ACK)
        blocks = serve(peer,lambda i:reply(engine,fixtures[i]),len(fixtures),codec)
        return dict(opening=opening,blocks=blocks,total=peer.counts())
    finally:
        peer.peer.close()


if __name__=="__main__":
    print(encoded(worker(*sys.argv[1:])).decode())
