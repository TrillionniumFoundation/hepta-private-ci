"""Paired local short-wire and bounded-rank receivers; unchanged owner, reader and ticket semantics."""
import asyncio
from collections import Counter
from contextlib import closing, contextmanager, ExitStack
from importlib.metadata import version
import json
import subprocess
import sys
from tempfile import gettempdir
from time import perf_counter_ns, process_time_ns
from unittest.mock import patch

from host.native_cell.exercise import offline
from prefix import encoded
from stream_owner import require
from . import short, shortwire as w, rank


def timed(meter, operation, packet):
    if packet[:1] != b"B":
        return packet
    start,cpu = perf_counter_ns(),process_time_ns()
    output = operation(packet)
    duration,work = perf_counter_ns()-start,process_time_ns()-cpu
    flags = packet[rank.flag_index(packet)]
    meter.update(ns=duration,cpu_ns=work,bindings=1,filtered=int(bool(flags & 32)),
                 changed=int(output != packet), saved=abs(len(packet)-len(output)))
    return output


class RankPipe(w.Pipe):
    def __init__(self, child):
        super().__init__(child,"rank")
        self.codec = Counter()

    def ask(self, kind, data):
        t = perf_counter_ns()
        first = w.request(data,self.table)
        message = w.frame("rank",timed(self.codec,rank.pack,first))
        self.child.stdin.write(message)
        self.child.stdin.flush()
        reply = w.receive("rank",self.child.stdout)
        answer = w.expand(reply)
        self.account[kind].update(n=1, sent=len(message), received=len(w.frame("rank",reply)),
                                  ns=perf_counter_ns()-t)
        w.remember(self.table,data,answer)
        if data == b"Z":
            report = json.loads(answer)
            totals = sum((v for k,v in self.account.items() if k != "close"), Counter())
            seen = report["processed"]
            require((seen["n"],seen["sent"],seen["received"]) ==
                    (totals["n"],totals["received"],totals["sent"]), "wire totals")
            for field in ("changed","saved","bindings","filtered"):
                require(self.codec[field] == report["decoder"][field], "transform counters")
        return answer


class Pair(w.Compare):
    def ask(self, kind, packet):
        if packet != b"Z":
            return super().ask(kind,packet)
        self.results = {p.style: json.loads(p.ask(kind,packet)) for p in self.pipes}
        reference, actual = self.results["cached"], self.results["rank"]
        require(reference["stats"] == actual["stats"], "delivery counters")
        actual["encoder"] = dict(self.pipes[1].codec)
        for key in ("Score_in","Score_out","Score_processes"):
            require(reference["work"][key] == actual["work"][key], "reader budget")
        return encoded(reference)


@contextmanager
def channels():
    pipes = []
    with ExitStack() as stack:
        try:
            for module,mode in ((".shortwire","cached"),(".rank_replay","reader")):
                child = stack.enter_context(subprocess.Popen(
                    [sys.executable,"-B","-m",__package__+module,mode],
                    stdin=subprocess.PIPE,stdout=subprocess.PIPE))
                pipes.append(w.Pipe(child,"cached") if mode == "cached" else RankPipe(child))
            yield Pair(pipes)
        finally:
            for pipe in pipes:
                if pipe.child.poll() is None:
                    pipe.child.stdin.close()
                    pipe.child.wait(timeout=30)


def serve():
    table, traffic, meter = {}, Counter(), Counter()
    with closing(w.Reader()) as reader:
        while True:
            data = w.receive("rank",sys.stdin.buffer)
            raw = None
            try:
                ordinary = timed(meter,rank.unpack,data)
                raw = w.restore(ordinary,table)
                require(rank.pack(ordinary) == data, "noncanonical bounded representation")
                answer = reader.accept(raw)
                w.remember(table,raw,answer)
                if raw == b"Z":
                    answer = encoded(dict(**json.loads(answer), processed=traffic,
                                          decoder=meter, prepare=rank.PREPARE))
            except (PermissionError,ValueError,KeyError,w.StructError,OverflowError):
                answer = w.DENY
            reply = w.frame("rank",w.shrink(answer))
            sys.stdout.buffer.write(reply)
            sys.stdout.buffer.flush()
            traffic.update(n=1,received=len(w.frame("rank",data)),sent=len(reply))
            if raw == b"Z":
                return


if __name__ == "__main__":
    if sys.argv[1:] == ["reader"]:
        serve()
    else:
        require(version("openai-agents") == "0.28.0", "pinned SDK")
        gettempdir()
        # Replace only the factory which creates the two independent transports.
        with offline(), patch.object(short,"channels",channels):
            result = asyncio.run(short.study(*sys.argv[1:]))
        result.update(prepare=rank.PREPARE,candidates=rank.SIZE)
        print(json.dumps(result,sort_keys=True,indent=2))
