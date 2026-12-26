"""Subprocess used for transaction interruption and overlapping delivery requests."""

import argparse
import json
import os
from pathlib import Path

import log_fixture as fixture


def cut(phase, request, service, log, port):
    if phase == "reading":
        read = port.read
        def interrupt(*args):
            if not read(*args):
                raise ArithmeticError("expected segment")
            os._exit(77)
        port.read = interrupt
    if phase == "rendering":
        render = service.render
        def interrupt(*args):
            if len(render(*args))!=4:
                raise ArithmeticError("obligations")
            os._exit(77)
        service.render = interrupt
    actual, _ = log.advance(request,service,port)
    if phase != actual:
        raise ArithmeticError(("checkpoint",phase,actual,request))
    os._exit(77)


def work(folder, assets, native, family, phase, request):
    _,service,log,port = fixture.reopen(folder,assets,native,family)
    if phase not in ("forward", "reverse", "cold"):
        cut(phase,request,service,log,port)
    order = list(range(service.n))
    if phase == "reverse":
        order.reverse()
    if phase == "cold":
        import random
        random.Random(1731).shuffle(order)
        def forbidden(*args):
            raise AssertionError("side effect on replay")
        port.read = forbidden
        service.render = forbidden
    counts = {"delivered":0, "reused":0}
    for i in order:
        name, _ = log.final(i,service,port)
        counts[name] += 1
    print(json.dumps({
        "attempts": port.attempts, "bytes": port.bytes, "render": service.renders,
        **counts,
    }))
    port.close()
    log.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("folder","assets","native"):
        p.add_argument(name,type=Path)
    p.add_argument("family",choices=("market","heads"))
    p.add_argument("phase")
    p.add_argument("request",type=int)
    os.umask(0o077)
    work(**vars(p.parse_args()))
