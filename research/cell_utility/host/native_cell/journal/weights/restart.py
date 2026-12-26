"""Independent restart. The decision process refuses access to the vote column."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from time import perf_counter_ns

from prefix import encoded
from stream_owner import require
from ..bridge import opened
from .codec import Program
from .registry import Registry


def restart(registry, reader, published):
    host = registry.owner
    data = encoded(dict(path=str(host.path), worker=str(host.worker), cell=str(host.cell),
                        head=str(registry.program.path), reader=reader))
    start = perf_counter_ns()
    child = subprocess.run([sys.executable, "-B", "-m", __package__+".restart"], input=data,
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=20, check=True)
    result = json.loads(child.stdout)
    require(result["generation"] == published.stamp.generation and result["pin"] == published.pin,
            "changed after restart")
    registry.current(reader, published)
    return result["answers"], dict(ns=perf_counter_ns()-start, sent=len(data),
                                   received=len(child.stdout), native=result["native"])


def run(packet):
    def authorize(op, table, column, *_):
        if op == sqlite3.SQLITE_READ and table == "cell_counts" and column == "counts":
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    with opened(packet["path"], packet["worker"], packet["cell"]) as host:
        program = Program(Path(packet["head"]))
        registry = Registry(host, program)
        grant = packet["reader"]
        host.db.set_authorizer(authorize)
        try:
            published = registry.current(grant)
            answers = [registry.decide(grant, published, i) for i in range(4)]
        finally:
            host.db.set_authorizer(None)
        return dict(generation=published.stamp.generation, pin=published.pin,
                    answers=answers, native=program.meter)


if __name__ == "__main__":
    sys.stdout.buffer.write(encoded(run(json.loads(sys.stdin.buffer.read(8192)))))
