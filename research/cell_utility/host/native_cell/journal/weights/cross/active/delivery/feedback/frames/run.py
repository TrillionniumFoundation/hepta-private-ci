"""Paired live SDK replay. Two decoders, the same owner and actual terminal per trial."""
import asyncio
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now

from host.native_cell.exercise import offline
from prefix import DOMAINS
from stream_owner import require
from ..drift.panel import load
from ..drift.run import Arm, client, serve
from ..drift.wire import ARMS, OK, source
from .codec import check_request, greet, recover, request, split
from .reader import Capture


class CompactLink:
    def __init__(self, proc):
        self.child = proc
        self.account = defaultdict(Counter)
        self.common = None

    def send(self, method, blob, original):
        require(check_request(blob, self.common) == original, "nonreversible request")
        log = Capture(self.child.stdout)
        t = now()
        self.child.stdin.write(blob)
        self.child.stdin.flush()
        answer = recover(log)
        self.account[method].update(n=1, sent=len(blob), received=len(log.packet), ns=now()-t)
        return answer

    def ask(self, method, msg):
        if self.common is None:
            require(msg[:1] == b"I", "missing initialization")
            shared = split(json.loads(msg[1:]))
            require(self.send("common", greet(shared), shared) == OK, "prelude")
            self.common = shared
        t = now()
        blob = request(msg, self.common)
        encode_ns = now()-t
        result = self.send(method, blob, msg)
        self.account[method].update(encode_ns=encode_ns)
        return result


@contextmanager
def short_client():
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+".reader"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        try:
            yield CompactLink(proc)
        finally:
            if proc.poll() is None:
                proc.stdin.close()
                proc.wait(timeout=30)


class Pair:
    def __init__(self, original, compact):
        self.original = original
        self.compact = compact
        self.child = original.child
        self.checked = 0

    def ask(self, method, msg):
        order = [self.original, self.compact]
        if self.checked % 2:
            order.reverse()
        a, b = [wire.ask(method, msg) for wire in order]
        require(a == b, "different registration, receipt or audit")
        self.checked += 1
        return a

    def check(self, method, msg, answer=OK):
        require(self.ask(method, msg) == answer, "unexpected confirmation")


def comparison(arms, original, compact):
    work = []
    for channel in (original, compact):
        stats = json.loads(channel.ask("close", b"Z"))
        require(channel.child.wait(timeout=30) == 0, "consumer status")
        work.append(stats)
    out = {}
    for name, arm in arms.items():
        i = arm.i
        a, b = work[0][i], work[1][i]
        require(all(b[k] == v for k, v in a.items() if not k.endswith("_ns")),
                "different native work")
        arm.wire = original
        classical = arm.result(a)
        ipc = {k.split("/")[1]: v for k, v in compact.account.items() if k.startswith(name+"/")}
        out[name] = dict(payload=classical["groups"]["all"]["payload"],
                         tests=classical["groups"]["all"]["trials"],
                         source=classical["training"], sender=classical["sender"],
                         old=classical["ipc"], short=ipc, old_reader=a, short_reader=b)
    return out


async def experiment(domain, worker, students, held):
    with TemporaryDirectory() as tmp, ExitStack() as stack, client() as old, short_client() as new:
        pair = Pair(old, new)
        arms = {name: Arm(name, Path(tmp), worker, domain, stack, pair) for name in ARMS}
        for name, arm in arms.items():
            await arm.teach(students[source(name)])
        sdk, phases = await serve(arms, held, pair)
        for arm in arms.values():
            arm.revoke()
        table = comparison(arms, old, new)
        return dict(arms=table, sdk=sdk, phases=phases, paired_messages=pair.checked,
                    common=new.account["common"], old_close=old.account["close"],
                    short_close=new.account["close"])


def run(worker, archive):
    require(version("openai-agents") == "0.28.0", "SDK")
    begin = now()
    report = {}
    for domain in DOMAINS:
        summary, students, held = load(archive, domain)
        # Use the scoped project directory selected before clearing the environment.
        with offline():
            result = asyncio.run(experiment(domain, Path(worker), students, held))
        report[domain] = dict(inventory=summary, **result)
    return dict(domains=report, elapsed_ns=now()-begin)


if __name__ == "__main__":
    from tempfile import gettempdir
    gettempdir()
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":")))
