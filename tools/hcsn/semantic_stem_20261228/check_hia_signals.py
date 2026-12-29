"""Evaluate all request-prefix numerical encodings without reading task labels."""
import argparse
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import tempfile

import numpy as np

from tools.hcsn.semantic_stem_20261228 import fields
from tools.hcsn.renewal_evidence_20261228.qualify_hia import Q, require


class Signals:
    # One 4 by 4 trace expands to 128 signed 64-bit words.
    block = 1024

    def __init__(self, directory):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        source = Path(__file__).with_name("q24_signals.hepta").read_bytes()
        core = assemble_program(source)
        path = Path(directory) / "q24_signals.so"
        report = build_core(core, path, backend="native", kind="shared",
                            foreign_buffer_exports=(("q24_signals", 1 << 20),))
        require(report["ok"] and sha256(path.read_bytes()).hexdigest() == report["artifact_sha256"],
                "semantic encoder ELF")
        self.report = {k: report[k] for k in ("profile", "target", "core_sha256",
                       "artifact_sha256", "artifact_bytes", "machine_text_bytes",
                       "object_sha256", "implementation_sha256", "exports")}
        self.report["source_sha256"] = sha256(source).hexdigest()
        self.lib = ct.CDLL(str(path))
        self.fn = self.lib.q24_signals
        self.fn.argtypes = (ct.c_void_p, ct.c_uint64)*2
        self.fn.restype = ct.c_uint64

    def encode(self, raw):
        require(raw.ndim == 3 and raw.shape[1:] == (4,4) and 0 < len(raw) <= self.block
                and raw.dtype == np.float32 and np.max(abs(raw)) <= 2**20, "trace domain")
        half_units = raw*2
        require(np.array_equal(half_units, np.rint(half_units)), "non-half-unit input")
        data = half_units.astype("<i8", order="C")
        result = np.empty((*raw.shape,8), dtype="<i8")
        status = self.fn(data.ctypes.data, data.nbytes, result.ctypes.data, result.nbytes)
        require(status == 0, "HIA semantic encoding status")
        lanes = result.transpose(0,1,3,2).reshape(len(raw),4,32)
        return lanes.astype(np.float32) / np.float32(Q)


def check(requests):
    texts = json.loads(requests.read_bytes())
    require(isinstance(texts, list) and texts and all(type(t) is str for t in texts),
            "request-only list expected")
    vocab, changes = fields.compile_field()
    traces = fields.traces(texts, vocab, changes).reshape(-1,4,4)
    with tempfile.TemporaryDirectory(prefix="hia-signals-") as tmp:
        core = Signals(tmp)
        probe = np.arange(-8, 8, dtype=np.float32).reshape(1,4,4)/2
        require(core.encode(probe).tobytes() == fields.signals(probe).tobytes(), "boundary trace")
        for bad in (probe[:0], probe+.25, probe+np.nan, probe+2**21, np.tile(probe,(1025,1,1))):
            try:
                core.encode(bad)
            except ValueError:
                continue
            raise ValueError("invalid trace accepted")
        batches = 0
        for start in range(0,len(traces),core.block):
            raw = traces[start:start+core.block]
            candidate = core.encode(raw)
            require(candidate.tobytes() == fields.signals(raw).tobytes(), "different input features")
            batches += 1
        return dict(scope="Numerical encoding parity only. Host phrase matching and layout.",
                    checker_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                    reference_sha256=sha256(Path(fields.__file__).read_bytes()).hexdigest(),
                    build=core.report, requests=len(texts), prefixes=len(changes),
                    traces=len(traces), batches=batches, encoded_events=4*len(traces),
                    exact_f32_coordinates=128*len(traces), invalid_rejected=5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("requests", type=Path)
    print(json.dumps(check(parser.parse_args().requests), indent=2, allow_nan=False))
