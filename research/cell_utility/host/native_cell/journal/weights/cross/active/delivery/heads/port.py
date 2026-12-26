"""Use the approved native session with an exactly fixed load frame."""
from contextlib import contextmanager
import select
import subprocess
from time import perf_counter_ns as clock

from prefix import encoded
from stream_owner import require
from ...port import exchange
from ..model import forward


def frame(bundle):
    packet = dict(weights=list(bundle.weights), manifest=bundle.manifest,
                  generation=bundle.stamp.generation, pin=bundle.pin, source=bundle.stamp.source)
    raw = encoded({"Load": packet})
    require(len(bundle.weights) == 74 and len(raw) <= 1023, "fixed size")
    return raw.ljust(1023, b" ")+b"\n", 1023-len(raw)


@contextmanager
def session(binary, bundle, check, meter):
    start = clock()
    check()
    with subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env={},
                          stderr=subprocess.DEVNULL) as p:
        try:
            version = bundle.stamp.generation
            wire, padding = frame(bundle)
            p.stdin.write(wire)
            p.stdin.flush()
            require(select.select([p.stdout], [], [], 15)[0], "load timeout")
            out = p.stdout.readline(64)
            require(out == str(version).encode("ascii")+b"\n", "generation")
            check()
            meter.update(loads=1, load_ns=clock()-start, load_sent=len(wire),
                         load_received=len(out), padding=padding)

            def predict(x, key):
                begin = clock()
                check()
                before = clock()
                reply = exchange(p, [version, x], meter, key)
                after = clock()
                require(reply["q24"] == forward(bundle.weights, x) and reply["resident"] > 0
                        and reply["bit"] == int(reply["q24"] >= 0), "native result")
                check()
                meter.update({key+"_n": 1, key+"_ns": clock()-begin,
                              key+"_rpc_ns": after-before})
                meter["max_resident"] = max(meter["max_resident"], reply["resident"])
                return 2*reply["bit"]-1

            yield predict
        finally:
            end = clock()
            p.stdin.close()
            require(p.wait(timeout=20) == 0, "worker exit")
            meter.update(close_ns=clock()-end)
