"""A host-owned decision point for the approved synthetic exercise."""
from contextlib import contextmanager
import json
from pathlib import Path
import select
import subprocess
import sys
from time import perf_counter_ns as clock

from stream_owner import require
from .peer import decide, valid


def reply(p):
    if not select.select([p.stdout], [], [], 10)[0]:
        raise TimeoutError("no decision")
    line = p.stdout.readline(32)
    require(line.endswith(b"\n"), "incomplete decision")
    return line


@contextmanager
def approvals(mode, stats, *, permit=False, denied=None, between=None):
    """Each permitted scope is a finite local script. No unsolicited messages."""
    require(permit is True and mode in ("prior", "direct", "peer"), "no local scope")
    require(mode != "prior" or (denied is None and between is None), "fixed approvals only")
    p = None
    live = True
    try:
        if mode == "peer":
            phase, n = denied or ("none", 0)
            t = clock()
            p = subprocess.Popen([sys.executable, "-I", "-B", str(Path(__file__).with_name("peer.py")),
                                  phase, str(n)], env={}, stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            message = reply(p)
            require(message == b"ready\n", "no local peer")
            stats.update(starts=1, start_ns=clock()-t, received=len(message))

        def request(stage, ordinal):
            require(live and valid(stage, ordinal), "no active approval")
            t = clock()
            if mode == "peer":
                frame = (json.dumps([stage, ordinal], separators=(",", ":"))+"\n").encode()
                p.stdin.write(frame)
                p.stdin.flush()
                if between is not None:
                    between(stage, ordinal)
                answer = reply(p)
                require(answer in (b"yes\n", b"no\n"), "incomplete approval")
                result = answer == b"yes\n"
                stats.update(sent=len(frame), received=len(answer))
            elif mode == "direct":
                result = decide(stage, ordinal, denied)
                if between is not None:
                    between(stage, ordinal)
            else:
                result = permit
            stats.update(questions=1, refused=int(not result), decision_ns=clock()-t)
            return result
        yield request
    finally:
        live = False
        if p is not None:
            t = clock()
            p.stdin.close()
            code = p.wait(timeout=10)
            p.stdout.close()
            require(code == 0, "local peer failed")
            stats.update(close_ns=clock()-t)
