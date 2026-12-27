"""Same pipe and costs as resident.Session, with one isolated alternate server entry."""
from collections import Counter
import os
from pathlib import Path
import subprocess
import sys
from threading import Lock
from time import perf_counter_ns as now

from stream_owner import require
from ..resident.link import Session as Original
from ..clockwork.bridge import reaped
from ..clockwork.pipe import Stream


class Session(Original):
    def __init__(self, folder, n, batch, kind, approved):
        self.meter, self.writer, self.reader = Counter(), Lock(), Lock()
        self.folder, self.seq = Path(folder), 0
        self.set_scope("open")
        self.trials = 0
        root = Path(__file__).resolve().parents[3]
        code = (f"import sys;sys.path.insert(0,{str(root)!r});"
                "from host.stream30.headroom.worker import listen;"
                "listen(int(sys.argv[1]), int(sys.argv[2]))")
        self.cpu_before = reaped()
        phase = now()
        r1, w1 = os.pipe()
        r2, w2 = os.pipe()
        try:
            self.proc = subprocess.Popen([sys.executable, "-IB", "-c", code, str(r1), str(w2)],
                                         pass_fds=(r1, w2), stdin=subprocess.DEVNULL,
                                         stdout=subprocess.DEVNULL)
        except BaseException:
            os.close(r2)
            os.close(w1)
            raise
        finally:
            os.close(r1)
            os.close(w2)
        self.io = Stream(r2, w1)
        try:
            require(self.io.get() == (["online"], b""), "startup")
            self.meter["launch"] = now()-phase
            self.call("open", [n, batch, kind, str(folder), approved])
        except BaseException:
            self.stop()
            raise
