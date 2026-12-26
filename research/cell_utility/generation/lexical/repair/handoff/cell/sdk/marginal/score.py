"""The SDK host sees compact answers, preassigned model and dispatch acknowledgements."""
import asyncio
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns as wall

from host.native_cell.exercise import offline
from .......data import require
from ..... import fit
from ...bridge import bill, reader
from ..accounting.score import LocalRule
from .protocol import ARMS, PANELS, ASK, FINISH, COUNTERS, CLOSE
from .sdk import service
from .train import HERE, prepare, seeds


class Pipe:
    def __init__(self, child):
        self.child = child
        self.received = self.sent = 0

    def write(self, block):
        require(self.child.stdin.write(block) == len(block), "local request")
        self.child.stdin.flush()
        self.sent += len(block)

    def read(self, n):
        block = self.child.stdout.read(n)
        require(len(block) == n, "local reply")
        self.received += n
        return block

    def ask(self):
        self.write(bytes([ASK]))
        code, preference, consent = self.read(3)
        return code, bool(preference), bool(consent)

    def effect(self, slot):
        self.write(bytes([slot]))
        require(self.read(1) == b"K", "local dispatch receipt")

    def seal(self, status, counts):
        self.write(bytes([FINISH])+CLOSE.pack(status, *(counts[k] for k in COUNTERS)))
        require(self.read(1) == b"K", "slot complete")


async def replay(binary, pipe, models, schedules):
    native = {k: [] for k in ARMS}
    for i in schedules:
        for _ in PANELS:
            for name in ARMS:
                if name in ("H", "deny"):
                    status, counts = await service(LocalRule(), pipe)
                else:
                    with reader(binary, native[name]) as host:
                        host.allow_mock_mms((models[i][name],)*3)
                        status, counts = await service(host, pipe)
                pipe.seal(status, counts)
    return {k: bill(v) for k, v in native.items()}


def study(repo, binary):
    start = wall()
    schedule = seeds()
    training, elapsed, models = prepare(repo)
    require(training == json.loads((HERE/"lock.json").read_text()), "frozen SDK teaching run")
    stamp = wall()
    with subprocess.Popen([sys.executable, "-B", "-m",
                           "generation.lexical.repair.handoff.cell.sdk.marginal.endpoint", str(repo)],
                          stdout=subprocess.PIPE, stdin=subprocess.PIPE) as child:
        try:
            pipe = Pipe(child)
            require(pipe.read(1) == b"R", "simulator ready")
            loaded = wall()
            with offline():
                native = asyncio.run(replay(binary, pipe, models, schedule))
        finally:
            child.stdin.close()
        payload = child.stdout.read()
        require(child.wait() == 0, "isolated verifier")
    result, load_ns = json.loads(payload[8:]), int.from_bytes(payload[:8], "little")
    result.update(native=native, pipe=dict(sdk_sent=pipe.sent, sdk_received=pipe.received,
                                          summary_and_time=len(payload)))
    return result, dict(total_ns=wall()-start, training_ns=elapsed, startup_ns=loaded-stamp,
                        inputs_ns=load_ns, sdk_and_verification_ns=wall()-loaded)


if __name__ == "__main__":
    result, timing = study(Path(sys.argv[1]), Path(sys.argv[2]))
    print(json.dumps(timing, indent=2, sort_keys=True), file=sys.stderr)
    fit.emit(result)
