"""Pipe and folder transport checks only. No Agentd, external service or network."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import diagnostic as d

# Tokens deliberately contain no labels or service records.
TOKEN = """
import sys,json
for i,v in enumerate(sys.argv[1].split()[1:-1],1):
    token=[v[1:], i, "transport-test"]
    if v[0] == '-':
        print(json.dumps(token, separators=(',',':')), flush=True)
    elif json.loads(sys.stdin.readline()) != token:
        raise ValueError("wrong order")
"""

SIDE = """
from pathlib import Path
import sys,diagnostic as d
here, folder, role, token = sys.argv[1:]
d.service = lambda *args: [sys.executable, '-BS', '-c', token, d.STREAM[role]]
d.bridge(Path('.'), Path(folder), 'a'*64, 0, role, 'no-application', here)
"""


def trial():
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.umask(0o077)
    negative = []
    observed = {}
    def rejects(tag, fn):
        try:
            fn()
        except (ValueError, FileExistsError, KeyError):
            negative.append(tag)
        else:
            raise AssertionError(tag)
    with TemporaryDirectory() as tmp:
        ctrl = Path(tmp) / "control"
        peer = Path(tmp) / "peer"
        peer.mkdir()
        ctrl.mkdir()
        for role, sequence in d.STREAM.items():
            sequence = sequence.split()
            def launch(here, folder, stdin):
                return subprocess.Popen([sys.executable, "-BS", "-c", SIDE, here, str(folder),
                                         role, TOKEN], cwd=d.SELF.parent, stdin=stdin,
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            with launch("pump", ctrl, subprocess.PIPE) as a, launch("service", peer, subprocess.DEVNULL) as b:
                for i, token in enumerate(sequence):
                    src, dst = (ctrl, peer) if token.startswith("+") else (peer, ctrl)
                    body = [token[1:], i, "transport-test"]
                    if src == ctrl and i != 0:
                        a.stdin.write(d.wire(body))
                        a.stdin.flush()
                    path = d.packet(src, role, 0, i)
                    deadline = monotonic()+10
                    while not path.exists():
                        d.require(monotonic() < deadline, "missing frame")
                        sleep(0.002)
                    value = json.loads(path.read_bytes())
                    d.publish(d.packet(dst, role, 0, i), value)
                    if dst == ctrl and i != len(sequence)-1:
                        d.require(json.loads(a.stdout.readline()) == body, "control order")
                a.stdin.close()
                d.require(a.wait(timeout=5) == b.wait(timeout=5) == 0, "bridge")
                d.require(not (a.stdout.read() or b.stdout.read() or a.stderr.read() or b.stderr.read()), "extra output")
                observed[role] = len(sequence)
        orig = d.packet(peer, "actor", 0, 2)
        raw = json.loads(orig.read_bytes())
        rejects("duplicate", lambda: d.publish(orig, raw))
        for tag, pin, slot, role, step in [
                ("pin", "b"*64, 0, "actor", 2), ("slot", "a"*64, 1, "actor", 2),
                ("cross_role", "a"*64, 0, "scorer", 2), ("step", "a"*64, 0, "actor", 4)]:
            rejects(tag, lambda:d.take(orig, pin, slot, role, step))
        raw[5][-1] = "bad"
        changed = peer / "changed.frame"
        d.publish(changed, raw)
        rejects("mutated", lambda:d.take(changed, "a"*64, 0, "actor", 2))
        rejects("size", lambda:d.publish(peer/"huge.frame", ["A"*65536]))
        binary = "codex_hepta_agentd-"+"0"*16
        for role in d.ROLES:
            command = d.service(ctrl, peer, "a"*64, "local", 0, role, binary)
            d.require(set(("CPUQuota=25%", "CPUQuotaPeriodSec=100ms", "MemoryMax=2G",
                           "MemorySwapMax=0", "TasksMax=256", "/usr/bin/taskset")) <= set(command), "cap")
            if role == "scorer":
                d.require(not any(binary in token or "HEPTA_" in token for token in command), "scorer")
    return dict(transport_only=True, qualification=False, files=observed, rejected=negative,
                driver_sha256=d.digest(d.SELF.read_bytes()))


if __name__ == "__main__":
    print(json.dumps(trial(), indent=2, sort_keys=True))
