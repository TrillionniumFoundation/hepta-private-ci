"""Independent integer checks for HIA panel experts and three-coefficient projection."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path

import numpy as np

from tools.hcsn.online_cell_20261228.audit_online import ensure
from tools.hcsn.online_cell_20261228.native_switch import U


V = 1 << 48
NP = np.dtype("<i8")


def basic_reference(previous, obs):
    """State consists of n, successes, last, four transition counts, EMA, beta, Markov, repeat."""
    n, yes, last, *rest = previous.tolist()
    cells, ema = rest[:4], rest[4]
    if n:
        cells[2*last+obs] += 1
    a, b = cells[2*obs:2*obs+2]
    return [n+1, yes+obs, obs, *cells, (4*ema+obs*V+2)//5,
            ((2*(yes+obs)+1)*V+n+2)//(2*(n+2)),
            ((2*b+1)*V+a+b+1)//(2*(a+b+1)), (V*(1+98*obs)+50)//100]


def hazard_reference(state, obs, period):
    """Exact Python integers, including the 96-bit normalization numerator."""
    pairs = state.tolist()
    joints = []
    for n, (weight, yes) in enumerate(pairs):
        match = yes if obs else n-yes
        joints.append((weight*(2*match+1)+n+1)//(2*(n+1)))
    norm = sum(joints)
    ensure(norm > 0, "zero hazard evidence")
    out = [(V//period, 0)]
    for (_, count), product in zip(pairs, joints, strict=True):
        ratio = (product*V+norm//2)//norm
        out.append(((ratio*(period-1)+period//2)//period, count+obs))
    prob = sum((weight*(2*yes+1)+n+1)//(2*(n+1))
               for n, (weight, yes) in enumerate(out))
    return [prob, *(item for pair in out for item in pair)]


def factors_reference(mass, experts, pair):
    a = mass.tolist()
    m, l = pair.tolist()
    base = [(v+2**17)//2**18 for v in experts.tolist()]
    alpha, beta = (a[6]+a[7]+1)//2, (a[6]+1)//2
    numerator = sum(x*y for x, y in zip(a, base+[U//2]*2, strict=True))
    bias = (numerator+U//2)//U
    forecast = (alpha*m+beta*l+bias*U+U//2)//U
    return [alpha, beta, bias, (m+l+U+1)//2, (m+U+1)//2, forecast, *base]


class ExpertCore:
    def __init__(self, directory):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        source = Path(__file__).with_name("q48_experts.hepta").read_bytes()
        path = Path(directory) / "q48_experts.so"
        exports = (("q48_basics", 4096), ("q48_hazard", 4096), ("q30_factors", 4096))
        meta = build_core(assemble_program(source), path, backend="native", kind="shared",
                          foreign_buffer_exports=exports)
        ensure(meta["ok"] and sha256(path.read_bytes()).hexdigest() == meta["artifact_sha256"],
               "HIA expert build")
        self.report = {k: meta[k] for k in ("profile", "target", "core_sha256",
                       "artifact_sha256", "artifact_bytes", "machine_text_bytes",
                       "object_sha256", "implementation_sha256", "exports")}
        self.report["source_sha256"] = sha256(source).hexdigest()
        self.lib = ct.CDLL(str(path.resolve()))
        buf = (ct.c_void_p, ct.c_uint64)
        self.lib.q48_basics.argtypes = buf+(ct.c_uint64,)
        self.lib.q48_hazard.argtypes = buf*2+(ct.c_uint64, ct.c_uint64)
        self.lib.q30_factors.argtypes = buf*2
        for name, _ in exports:
            getattr(self.lib, name).restype = ct.c_uint64
        self.reset()

    def reset(self):
        self.basic_count = self.hazard_count = self.factor_count = self.candidates = 0
        self.max_mass_error = 0

    @staticmethod
    def _event(obs):
        ensure(type(obs) is int and obs in (0, 1), "binary observation")

    def basics(self, memory, obs):
        self._event(obs)
        ensure(memory.shape == (11,) and memory.dtype == NP and memory.flags.c_contiguous
               and memory.flags.writeable and 0 <= memory[0] < 127
               and 0 <= memory[1] <= memory[0] and memory[2] in (0, 1)
               and memory[3:7].min() >= 0 and memory[3:7].max() <= 126
               and memory[3:7].sum() == max(0, int(memory[0])-1)
               and 0 <= memory[7] <= V, "basic memory")
        expected = basic_reference(memory, obs)
        status = self.lib.q48_basics(memory.ctypes.data, memory.nbytes, obs)
        ensure(not status and expected == memory.tolist(), "basic state mismatch")
        self.basic_count += 1

    def hazard(self, state, obs, period):
        self._event(obs)
        ensure(type(period) is int and period in (16, 128) and state.dtype == NP
               and state.ndim == 2 and state.flags.c_contiguous and 1 <= len(state) <= 127
               and state.shape == (len(state), 2) and state.min() >= 0
               and state[:, 0].max() <= V and abs(int(state[:, 0].sum())-V) <= len(state)
               and np.all(state[:, 1] <= np.arange(len(state))), "hazard memory")
        output = np.empty(1+2*(len(state)+1), dtype=NP)
        status = self.lib.q48_hazard(state.ctypes.data, state.nbytes, output.ctypes.data,
                                     output.nbytes, obs, period)
        ensure(not status and output.tolist() == hazard_reference(state, obs, period)
               and 0 <= output[0] <= V, "hazard state mismatch")
        next_state = output[1:].reshape(-1, 2)
        error = abs(int(next_state[:, 0].sum())-V)
        ensure(error <= len(next_state), "hazard mass drift")
        self.max_mass_error = max(self.max_mass_error, error)
        self.hazard_count += 1
        self.candidates += len(state)
        return next_state, int(output[0])

    def factors(self, mass, experts, features):
        ensure(mass.dtype == experts.dtype == NP and mass.shape == (8,) and experts.shape == (6,)
               and 0 < mass.min() and mass.max() <= U and abs(int(mass.sum())-U) <= 8
               and 0 <= experts.min() and experts.max() <= V
               and features.shape == (2,) and features.dtype.kind == "f"
               and np.max(abs(features)) <= 4, "factor domain")
        pair = np.rint(features.astype(float)*U).astype(NP)
        data = np.concatenate((mass, experts, pair))
        output = np.empty(12, dtype=NP)
        status = self.lib.q30_factors(data.ctypes.data, data.nbytes, output.ctypes.data, output.nbytes)
        ensure(not status and output.tolist() == factors_reference(mass, experts, pair),
               "coefficient arithmetic mismatch")
        self.factor_count += 1
        return output


class History:
    """A fresh history for one stream. State space is bounded to 127 observations."""
    def __init__(self, core):
        self.core = core
        self.memory = np.zeros(11, dtype=NP)
        self.memory[7] = V//2
        self.states = {p: np.array([[V, 0]], dtype=NP) for p in (128, 16)}

    def step(self, obs):
        self.core.basics(self.memory, obs)
        hazard = []
        for p in (128, 16):
            self.states[p], value = self.core.hazard(self.states[p], obs, p)
            hazard.append(value)
        return np.asarray([self.memory[8], self.memory[9], self.memory[7],
                           *hazard, self.memory[10]], dtype=NP)
