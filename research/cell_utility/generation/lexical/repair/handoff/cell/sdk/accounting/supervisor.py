"""The host keeps at most one batch in RAM. Each request launches a fresh worker."""
from collections import Counter
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns as wall

HERE = Path(__file__).resolve().parent


class Supervisor:
    """One trusted parent. A retry has no path to the simulator or the SDK."""
    def __init__(self, path, key):
        self.path = path
        self.panel = b"L" if key == "large" else b"S"
        self.counts = Counter()
        self.ns = 0

    def command(self, command, index, reply, payload=b"", exitcode=0):
        request = command+self.panel+bytes([index])+payload
        start = wall()
        p = subprocess.run([sys.executable, "-I", "-B", str(HERE/"ledger.py"), str(self.path)],
                           input=request, stdout=subprocess.PIPE, timeout=30)
        self.ns += wall()-start
        if p.returncode != exitcode or (reply is not None and p.stdout != reply):
            raise ValueError("independent accounting worker")
        self.counts.update(processes=1, sent=len(request), received=len(p.stdout),
                           payload=len(payload), before_commit=int(exitcode == 31),
                           lost_reply=int(exitcode == 32), pending=int(reply == b"P"),
                           previous=int(reply == b"D"), admitted=int(reply == b"R"))
        return p.stdout

    def start(self, i):
        self.command(b"R", i, b"R")
        self.command(b"R", i, b"P")

    def finish(self, i, data):
        self.command(b"B", i, b"", data, 31)
        self.command(b"R", i, b"P")
        self.command(b"A", i, b"", data, 32)
        self.command(b"C", i, b"D", data)
        self.command(b"R", i, b"D")
