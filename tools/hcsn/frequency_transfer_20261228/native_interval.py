"""Two-event HIA gate. Issue and outcome delivery are separate calls."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path

import numpy as np

from tools.hcsn.online_cell_20261228.audit_online import ensure
from tools.hcsn.online_cell_20261228.native_switch import U


class IntervalCore:
    def __init__(self, directory):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        source = Path(__file__).with_name("q30_interval.hepta").read_bytes()
        path = Path(directory) / "q30_interval.so"
        exports = (("q30_issue", 80), ("q30_feedback", 80))
        meta = build_core(assemble_program(source), path, backend="native", kind="shared",
                          foreign_buffer_exports=exports)
        ensure(meta["ok"] and sha256(path.read_bytes()).hexdigest() == meta["artifact_sha256"],
               "interval build")
        self.report = {k: meta[k] for k in ("profile", "target", "core_sha256",
                       "artifact_sha256", "artifact_bytes", "machine_text_bytes",
                       "object_sha256", "implementation_sha256", "exports")}
        self.report["source_sha256"] = sha256(source).hexdigest()
        self.lib = ct.CDLL(str(path.resolve()))
        buf = (ct.c_void_p, ct.c_uint64)
        self.lib.q30_issue.argtypes = buf*2
        self.lib.q30_feedback.argtypes = buf+(ct.c_uint64,)
        for name, _ in exports:
            getattr(self.lib, name).restype = ct.c_uint64


class Interval:
    """One workflow, one pending prediction at most. Start with the shadow rule."""
    def __init__(self, core):
        self.lib = core.lib
        self._state = np.zeros(10, dtype="<i8")
        self._state[0] = 1
        self.pending = False
        self.events = 0

    def issue(self, row, pair, parent):
        ensure(not self.pending and self.events < 120 and row.shape == (3,)
               and row.dtype.kind == "i" and row.min() >= 0 and row.max() <= U+8
               and int(row[0])+int(row[1]) <= U+9 and pair.shape == (2,)
               and pair.dtype.kind == "f" and np.max(abs(pair)) <= 4
               and 0 <= parent <= 1, "invalid issue")
        data = np.empty(6, dtype="<i8")
        data[:3] = row
        data[3:5] = np.rint(pair.astype(float)*U)
        data[5] = round(float(parent)*U)
        s = self._state
        before = s.tolist()
        status = self.lib.q30_issue(s.ctypes.data, s.nbytes, data.ctypes.data, data.nbytes)
        a, b, c = data[:3].tolist() if not before[1] else before[4:7]
        m, l, base = data[3:].tolist()
        shadow = min(U, max(0, (a*m+b*l+c*U+U//2)//U))
        result = shadow if before[0] else base
        expected = before[:4]+[a, b, c, shadow, base, result]
        ensure(not status and s.tolist() == expected, "HIA projection or action mismatch")
        self.pending = True
        return bool(s[0]), int(s[7]), int(s[9])

    def feedback(self, outcome):
        ensure(self.pending and type(outcome) is int and outcome in (0, 1), "invalid feedback")
        s = self._state
        active, phase, x, y, *tail = s.tolist()
        x += (tail[3]-outcome*U)**2
        y += (tail[4]-outcome*U)**2
        prefix = [int(x < y), 0, 0, 0] if phase else [active, 1, x, y]
        status = self.lib.q30_feedback(s.ctypes.data, s.nbytes, outcome)
        ensure(not status and s.tolist() == prefix+tail, "HIA loss or next-branch mismatch")
        self.pending = False
        self.events += 1
