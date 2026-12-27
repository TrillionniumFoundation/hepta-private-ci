"""Run two fixed-width profiles with the same approvals and accounting as the compact reference."""
import asyncio
from contextlib import contextmanager
from importlib.metadata import version
import json
import subprocess
import sys
from tempfile import gettempdir
from time import perf_counter_ns as now, process_time_ns as cpu
from unittest.mock import patch

from host.native_cell.exercise import offline
from prefix import DOMAINS
from stream_owner import require
from ..capacity import run as host
from ..capacity.policy import ARMS
from ..inventory.run import child_cpu
from ..inventory.service import panel
from .rank import receipt, verify


@contextmanager
def client(role):
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+".endpoint", role],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        try:
            yield child
        finally:
            if child.poll() is None:
                child.stdin.close()
                child.wait(timeout=30)


def trial(domain, worker, data, mode):
    def session():
        return asyncio.run(host.experiment(domain, worker, data, (mode, 16384, False)))

    with offline():
        if mode == "C":
            return session()
        # In this interpreter the only replacements are report logic and its subprocess entry point.
        with patch.object(host, "client", client), patch.object(host, "receipt", receipt), \
                patch.object(host, "verify", verify):
            return session()


def run(worker, archive):
    require(version("openai-agents") == "0.28.0", "SDK")
    tick, before = now(), cpu()
    result = {}
    for d, domain in enumerate(DOMAINS):
        data, screen = panel(archive, domain)
        runs, fees, pairs = {}, {}, {}
        for mode in ("UJC", "CJU")[d]:
            runs[mode], fees[mode] = trial(domain, worker, data, mode)
        for arm in ARMS:
            n = min(len(fees[k][arm]) for k in fees)
            pairs[arm] = dict(n=n, charged={k: sum(fees[k][arm][:n])+runs[k]["routes"][arm]["fixed"]
                                          for k in fees})
        result[domain] = dict(cases=runs, paired=pairs, screen=screen)
    return dict(runs=result, total_ns=now()-tick, host_ns=cpu()-before, children_ns=child_cpu())


if __name__ == "__main__":
    gettempdir()
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":")))
