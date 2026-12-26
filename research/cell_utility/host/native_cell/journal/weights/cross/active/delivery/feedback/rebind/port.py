"""Three accounting paths. Only an installed, host-approved publication can predict."""
from collections import Counter, defaultdict
from contextlib import contextmanager
import json
import select
import subprocess
from time import perf_counter_ns as clock

from prefix import encoded
from stream_owner import require
from ...model import forward

PATHS = ("cold", "full", "bind")


def counter():
    return defaultdict(Counter)


def receive(process):
    require(select.select([process.stdout], [], [], 20)[0], "handoff timeout")
    out = process.stdout.readline(2048)
    require(out.endswith(b"\n"), "no complete acknowledgment")
    return out


class Worker:
    def __init__(self, binary, mode):
        require(mode in PATHS, "mode")
        self.binary = binary
        self.mode = mode
        self.process = None
        self.active = None
        self.held = None

    def start(self, meter):
        t = clock()
        self.process = subprocess.Popen([self.binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         stderr=subprocess.DEVNULL, env={})
        ready = receive(self.process)
        require(json.loads(ready) == "ready", "startup")
        meter["start"].update(received=len(ready), ns=clock()-t, n=1)

    def rpc(self, request, meter):
        t = clock()
        payload = encoded(request)+b"\n"
        self.process.stdin.write(payload)
        self.process.stdin.flush()
        out = receive(self.process)
        response = json.loads(out)
        meter.update(sent=len(payload), received=len(out), ns=clock()-t, n=1)
        return response

    def load(self, bundle, kind, meter):
        require(self.active is None, "must retire old publication")
        if self.process is None:
            self.start(meter)
        t = clock()
        fields = meter[kind]
        use = self.held is not None and self.held == bundle.weights
        require(not use or self.mode == "bind", "unpermitted retention")
        packet = dict(source=bundle.stamp.source, generation=bundle.stamp.generation,
                      pin=bundle.pin, manifest=bundle.manifest)
        if not use:
            packet["weights"] = list(bundle.weights)
        out = self.rpc({"Install": packet}, fields)
        require(out["generation"] == bundle.stamp.generation and out["cached"] == int(use),
                "new native receipt")
        fields.update(cached=int(use), raw=0 if use else len(bundle.weights),
                      parse_ns=int(out["parse_ns"]), setup_ns=int(out["setup_ns"]),
                      native_ns=int(out["native_ns"]), check_ns=clock()-t)
        self.held = None
        self.active = bundle

    def read(self, bundle, x, meter):
        require(self.active == bundle, "current registration")
        out = self.rpc({"Read": dict(generation=bundle.stamp.generation, x=x)}, meter["predict"])
        require(out["resident"] > 0 and out["q24"] == forward(bundle.weights, x)
                and out["bit"] == int(out["q24"] >= 0), "native integer decision")
        return out["q24"]

    def inactive(self, retired, meter):
        if self.process is not None:
            reply = self.rpc({"Read": dict(generation=retired, x=0)}, meter["audit"])
            require(reply == {"inactive": True}, "old version")
        else:
            meter["audit"].update(exited=1)

    def stop(self, meter):
        t = clock()
        self.active = self.held = None
        if self.process is not None:
            p, self.process = self.process, None
            p.stdin.close()
            status = p.wait(timeout=20)
            p.stdout.close()
            require(status == 0, "worker exit")
            meter["close"].update(ns=clock()-t, n=1)

    def retire(self, meter, *, permit_hold=False):
        require(type(permit_hold) is bool, "explicit cache setting")
        old = self.active
        require(old is not None, "empty retire")
        if self.mode == "cold" or (self.mode == "bind" and not permit_hold):
            self.stop(meter)
        else:
            keep = self.mode == "bind" and permit_hold is True
            version = old.stamp.generation
            reply = self.rpc({"Retire": dict(generation=version, keep=keep)}, meter["retire"])
            require(reply == [version, len(old.weights) if keep else 0], "numerical cache")
            self.active = None
            self.held = old.weights if keep else None


class Group:
    def __init__(self, binary, index):
        self.offset = index
        self.jobs = [Worker(binary, key) for key in PATHS]
        self.generation = None

    def order(self):
        shift = self.offset % 3
        self.offset += 1
        return self.jobs[shift:]+self.jobs[:shift]

    def bind(self, owner, current, meter, kind):
        begin = clock()
        owner.check(current)
        meter["host"]["approval"].update(bind_ns=clock()-begin)
        old = self.generation
        if old is not None:
            require(old < current.bundle.stamp.generation, "new version")
        for task in self.order():
            task.load(current.bundle, kind, meter[task.mode])
            if old is not None:
                task.inactive(old, meter[task.mode])
        begin = clock()
        owner.check(current)
        meter["host"]["approval"].update(bind_ns=clock()-begin, bind=1)
        self.generation = current.bundle.stamp.generation

    def read(self, owner, current, x, meter):
        begin = clock()
        owner.check(current)
        meter["host"]["approval"].update(read_ns=clock()-begin)
        replies = [task.read(current.bundle, x, meter[task.mode]) for task in self.order()]
        require(replies[0] == replies[1] == replies[2], "independent workers")
        begin = clock()
        owner.check(current)
        meter["host"]["approval"].update(read_ns=clock()-begin, read=1)
        return int(replies[0] >= 0)

    def retire(self, owner, current, meter, *, permit_hold=False):
        begin = clock()
        owner.check(current)
        meter["host"]["approval"].update(retire_ns=clock()-begin, retire=1)
        for task in self.order():
            task.retire(meter[task.mode], permit_hold=permit_hold)
            task.inactive(self.generation, meter[task.mode])

    def stop(self, meter):
        for task in self.jobs:
            task.stop(meter[task.mode])


@contextmanager
def group(binary, index, meter):
    obj = Group(binary, index)
    try:
        yield obj
    finally:
        obj.stop(meter)
