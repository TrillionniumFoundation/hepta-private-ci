"""Same approved SDK trial, independent reader, one activated partition per comparison."""
from collections import Counter, defaultdict
from contextlib import contextmanager, ExitStack
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now

from host import Controller, LEARN, SHADOW
from host.adapter.receiver import Endpoint
from host.native_cell.exercise import trial
from host.native_cell.utility.reader import catalog
from host.native_cell.utility.replay import enroll, score
from prefix import Q, encoded, root
from stream_owner import require
from .codec import TAGS, NATIVE, PLAIN, PACKED, POOLED, FIXED, encode, measure, model, rows
from .protocol import Metered, permit, readout, PURPOSE, OK, DENY, HEADER, REF, get, put

PARTS = ("L", "M", "B")


class Link:
    def __init__(self, process):
        self.child = process
        self.account = defaultdict(Counter)

    def ask(self, kind, packet):
        tick = now()
        put(self.child.stdin, packet)
        result = get(self.child.stdout)
        self.account[kind].update(n=1, sent=4+len(packet), received=4+len(result), ns=now()-tick)
        return result

    def check(self, kind, packet, result=OK):
        require(self.ask(kind, packet) == result, "consumer response mismatch")

    def totals(self):
        return Counter(json.loads(self.ask("audit", b"T")))


@contextmanager
def consumer():
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+".protocol"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        try:
            yield Link(child)
        finally:
            if child.poll() is None:
                child.stdin.close()
                child.wait(timeout=30)


class Gated:
    """Collect the structural events only after the SDK's pre-generation barrier and terminal check."""
    def __init__(self, child, estimates):
        self.child, self.estimates = child, estimates
        self.intent, self.observed, self.host = [], [], Counter()

    def predict(self, state, hint):
        # Called before ScriptedModel is released for this step, without access to its script.
        values = {k: v[1][state] for k, v in self.estimates.items()}
        self.intent.append((state, hint, values))
        return int(values["L"] > Q//2), values["L"]

    def rpc(self, kind, data):
        if kind == "control" and data == ["abort"]:
            return True
        require(kind == "settle" and data[0] == "settle" and data[2] is True, "terminal only")
        turns = tuple(data[1])
        require(turns[-1] == 0 and len(turns) == len(self.intent), "whole trial window")
        output = []
        for (state, hint, values), (cell, value) in zip(self.intent, rows([turns[:-1]]), strict=True):
            require(state == cell and all(values[k] == v[1][cell] for k,v in self.estimates.items()),
                    "actual pre-generation context")
            y = int(value != 0)
            self.host.update(wrong=int((hint == 1) != y), absent=int(hint == -1), decisions=1)
            loss = int(int(values["L"] > Q//2) != y)
            output.append([cell, hint, {"cell": values["L"]}, y, loss])
        self.observed.append(turns[:-1])
        self.intent.clear()
        return output


class Panel:
    def __init__(self, domain, worker, folder, stack, wire):
        self.link, self.domain = wire, domain
        self.owners, self.grants, self.foreign, self.local = {}, {}, {}, {}
        self.usage, self.training, self.profiles = Counter(), defaultdict(Counter), defaultdict(Counter)
        self.metrics, self.versus, self.timing = defaultdict(Counter), defaultdict(Counter), Counter()
        self.serial = 0
        for name in PARTS:
            path = Path(folder)/name
            host = Controller(path, domain, create=True)
            stack.callback(host.close)
            owner = self.owners[name] = Metered(Endpoint(host, catalog(domain)), worker)
            shadow = self.grants[name] = enroll(owner, SHADOW)
            permit(owner, shadow, True)
            config = dict(name=name, worker=str(owner.worker), domain=domain, path=str(path), shadow=shadow,
                          purpose=PURPOSE, approved=False)
            wire.check("deny", b"I"+encoded(config), DENY)
            config["approved"] = True
            wire.check("attach_"+name, b"I"+encoded(config))

    async def teach(self, name, source, batches, grant, key, duplicate=False):
        owner = self.owners[name]
        result = await trial(owner, grant, key, batches=batches)
        require(result == ("duplicate" if duplicate else "learned"), "terminal admission")
        out = self.training[name+"_"+("repeat" if duplicate else source)]
        out.update(windows=1, rounds=len(batches)+1, functions=sum(batches))

    async def prior(self, examples):
        for name in PARTS:
            tick = now()
            owner = self.owners[name]
            for source in (("gpt", "claude") if name == "B" else ("gpt",)):
                lease = self.foreign[name, source] = enroll(owner, LEARN)
                limit = 16 if name == "M" else 8
                require(len(examples[source]) >= limit, "prior inventory")
                for index, batches in enumerate(examples[source][:limit]):
                    await self.teach(name, source, batches, lease, root(["prior", name, source, index]))
            self.timing[name+"_prior_ns"] += now()-tick
            self.profiles[name+"_prior"].update(owner.work)

    def bind(self, name, before, after, negative):
        self.serial += 1
        key = self.serial
        version, q, counts = after
        if negative:
            bad = q[:]
            bad[0] += 1
            self.link.check("denied_model", b"B"+encoded([key, name, version, bad]), DENY)
            self.link.check("denied_epoch", b"B"+encoded([key, name, before[0], q]), DENY)
        self.link.check("bind_"+name, b"B"+encoded([key, name, version, q]))
        return key

    async def prefix(self, batches, controls):
        estimates, indices, previous = {}, {}, {}
        for name in PARTS:
            tick, owner = now(), self.owners[name]
            before = previous[name] = readout(owner, self.grants[name])
            lease = self.local[name] = enroll(owner, LEARN)
            key = root(["same-trial", self.domain, name, self.serial])
            t = now()
            await self.teach(name, "prefix", batches, lease, key)
            self.timing[name+"_prefix_ns"] += now()-t
            after = readout(owner, self.grants[name])
            require(after[0][-1] == before[0][-1]+1, "fresh approved update")
            require(sum(map(sum, after[2]))-sum(map(sum, before[2])) == len(batches)+1, "one update")
            self.metrics[name].update(prefix_changes=int(before[1] != after[1]))
            await self.teach(name, "prefix", batches, lease, key, True)
            require(readout(owner, self.grants[name]) == after, "repeat changed counts")
            estimates[name] = after
            indices[name] = self.bind(name, before, after, controls)
            self.timing[name+"_prefix_bind_verify_ns"] += now()-tick
        return estimates, indices, previous

    async def observe(self, windows, estimates):
        tick = now()
        gate = Gated(self.link.child, estimates)
        for batches in windows:
            await score(self.owners["L"], self.grants["L"], gate, batches)
        actual = tuple(gate.observed)
        require(actual == tuple(windows), "incomplete Runner projection")
        self.timing["sdk_service_ns"] += now()-tick
        self.metrics["host"].update(gate.host)
        self.usage.update(served=1, windows=len(actual), functions=sum(map(sum, actual)),
                          events=sum(len(w)+1 for w in actual))
        return actual

    def apply(self, name, key, kind, lane, estimates, actual):
        _, q, counts = estimates[name]
        tag = name if kind == NATIVE else name+"_"+TAGS[kind]
        label = tag+("_alt" if lane else "")
        tick = now()
        values = model(kind, q, counts)
        packet = encode(actual, values)
        self.timing[label+"_encode_ns"] += now()-tick
        wire = HEADER.pack(key, kind, lane, len(actual))+packet
        self.link.check("use_"+label, b"P"+wire, OK+bytes([lane]))
        self.link.check("repeat", b"P"+wire, b"D"+bytes([lane]))
        symbols = bytes(y for _, y in rows(actual))
        self.link.check("audit", b"V"+REF.pack(key, kind, lane), OK+symbols)
        self.usage.update(deliveries=1, delivery_events=len(symbols), delivery_windows=len(actual),
                          delivery_calls=len(symbols)-len(actual), delivery_parallel=symbols.count(2))
        self.metrics[label].update(payload=len(packet), frames=1)
        actions = []
        if values is not None:
            scores, actions = measure(actual, values)
            self.metrics[label].update(scores)
        return wire, actions

    def consume(self, actual, estimates, indices):
        outputs = {}
        for name in PARTS:
            key = indices[name]
            u, actions = outputs[name] = self.apply(name, key, NATIVE, 0, estimates, actual)
            v, control = self.apply(name, key, PLAIN, 0, estimates, actual)
            require(v[HEADER.size:] == u[HEADER.size:] and control == actions, "plain counts differ")
            if name in ("L", "B"):
                other, alternative = self.apply(name, key, NATIVE, 1, estimates, actual)
                require(u[HEADER.size:] == other[HEADER.size:] and actions == alternative, "display effect")
            if name == "L":
                for kind in (POOLED, FIXED, PACKED):
                    self.apply(name, key, kind, 0, estimates, actual)
        for name, ref in (("B", "L"), ("B", "M"), ("M", "L")):
            wire, actions = outputs[name]
            before, previous = outputs[ref]
            pair = self.versus[name+"_"+ref]
            pair.update(vectors=int(estimates[name][1] != estimates[ref][1]),
                        payload_changes=int(wire[HEADER.size:] != before[HEADER.size:]),
                        fewer=int(len(wire) < len(before)), more=int(len(wire) > len(before)),
                        equal=int(len(wire) == len(before)), saved_bytes=len(before)-len(wire))
            for (state, y), old, new in zip(rows(actual), previous, actions, strict=True):
                changed = old != new
                pair.update(scores=int(estimates[name][1][state] != estimates[ref][1][state]),
                            corrected=int(changed and new == int(y > 0)),
                            lost=int(changed and old == int(y > 0)))
        return {name: data[0] for name, data in outputs.items()}

    def reset(self, sent, previous):
        for name in PARTS:
            require(self.owners[name].host.withdraw(self.local[name][0]) == 1, "local lease removed")
            if sent:
                self.link.check("expired_prefix", b"P"+sent[name], DENY)
                self.usage.update(removed_prefix=1)
            restored = readout(self.owners[name], self.grants[name])
            require(restored[1:] == previous[name][1:], "prefix removal did not restore the prior")

    def finish(self):
        result = json.loads(self.link.ask("audit", b"Z"))
        require(self.link.child.wait(timeout=30) == 0, "consumer closed")
        for k in ("windows", "events", "calls", "parallel", "deliveries"):
            require(result["stats"][k] == self.usage[("delivery_"+k) if k != "deliveries" else k],
                    "duplicate or missing application")
        for name in PARTS:
            self.profiles[name+"_all"].update(self.owners[name].work)
        return dict(training=self.training, costs=self.link.account, reader=result, native=self.profiles,
                    timing=self.timing, sample=self.usage, metrics=self.metrics, paired=self.versus)


@contextmanager
def session(domain, worker):
    with TemporaryDirectory(prefix="public-switch-") as folder, ExitStack() as stack, consumer() as wire:
        yield Panel(domain, worker, folder, stack, wire)
