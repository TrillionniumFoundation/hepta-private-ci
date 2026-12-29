"""Q30 HIA probability mass update for the predeclared eight-expert panel."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path

import numpy as np

from tools.hcsn.online_cell_20261228.audit_online import ensure


U = 1 << 30
MIN_PROB = round(.001*U)


class Switch:
    def __init__(self, directory):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        source = Path(__file__).with_name("q30_switch.hepta").read_bytes()
        core = assemble_program(source)
        path = Path(directory) / "q30_switch.so"
        build = build_core(core, path, backend="native", kind="shared",
                           foreign_buffer_exports=(("q30_switch", 128),))
        ensure(build["ok"] and sha256(path.read_bytes()).hexdigest() == build["artifact_sha256"],
               "posterior ELF")
        self.report = {k: build[k] for k in ("profile", "target", "core_sha256",
                       "artifact_sha256", "artifact_bytes", "machine_text_bytes",
                       "object_sha256", "implementation_sha256", "exports")}
        self.report["source_sha256"] = sha256(source).hexdigest()
        self.lib = ct.CDLL(str(path.resolve()))
        self.fn = self.lib.q30_switch
        self.fn.argtypes = (ct.c_void_p, ct.c_uint64)*2 + (ct.c_uint64, ct.c_uint64)
        self.fn.restype = ct.c_uint64
        self.calls = 0

    def step(self, prior, probabilities, observation, t):
        ensure(type(t) is int and 1 <= t <= 126 and type(observation) is int
               and observation in (0, 1) and prior.shape == probabilities.shape == (8,)
               and prior.dtype == np.dtype("<i8") and prior.min() > 0 and prior.max() <= U
               and abs(int(prior.sum())-U) <= 8 and probabilities.dtype.kind == "f"
               and np.max(abs(probabilities)) <= 8, "posterior state domain")
        forecasts = np.rint(probabilities.astype(float)*U).astype("<i8")
        data = np.column_stack((prior, forecasts))
        out = np.empty(8, dtype="<i8")
        status = self.fn(data.ctypes.data, data.nbytes, out.ctypes.data, out.nbytes,
                         observation, t)
        self.calls += 1
        # Use unbounded integers for the independent division. HIA uses 30 binary digits.
        likelihood = np.clip(forecasts, MIN_PROB, U-MIN_PROB)
        if not observation:
            likelihood = U-likelihood
        evidence = (prior*likelihood).tolist()
        total = sum(evidence)
        div = t+8
        normalized = [(U*x+total//2)//total for x in evidence]
        reference = [((div-1)*p+U//8+div//2)//div for p in normalized]
        ensure(not status and out.tolist() == reference and out.min() > 0 and out.max() <= U
               and abs(int(out.sum())-U) <= 8, "HIA posterior probability mismatch")
        return out
