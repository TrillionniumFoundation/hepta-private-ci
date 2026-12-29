"""Checked host bridge for HIA physical channels, RMS, gating and residual addition."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path

import numpy as np

from tools.hcsn.renewal_evidence_20261228.qualify_hia import Q, require
from tools.hcsn.renewal_evidence_20261228.native_renewal import EXTENT


H, F = 1 << 27, 1 << 29


def _build(directory, stem, names):
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_core_api import build_core
    source = Path(__file__).with_name(stem+".hepta").read_bytes()
    core = assemble_program(source)
    path = Path(directory) / (stem+".so")
    report = build_core(core, path, backend="native", kind="shared",
                        foreign_buffer_exports=tuple((name, EXTENT) for name in names))
    require(report["ok"] and sha256(path.read_bytes()).hexdigest() == report["artifact_sha256"],
            "field ELF identity")
    details = {k: report[k] for k in ("profile", "target", "core_sha256", "artifact_sha256",
               "artifact_bytes", "machine_text_bytes", "object_sha256",
               "implementation_sha256", "exports")}
    details["source_sha256"] = sha256(source).hexdigest()
    lib = ct.CDLL(str(path))
    for name in names:
        fn = getattr(lib, name)
        extra = (ct.c_int64,) if name == "q27_residual" else ()
        fn.argtypes = (ct.c_void_p, ct.c_uint64)*2 + extra
        fn.restype = ct.c_uint64
    return lib, details


def _words(a, bound, scale):
    require(a.dtype in (np.float32, np.float64) and a.size > 0
            and np.max(np.abs(a)) <= bound, "floating domain")
    return np.rint(a.astype(np.float64) * scale).astype("<i8", order="C")


def _call(fn, data, shape, *args):
    require(data.dtype == np.dtype("<i8") and data.flags.c_contiguous
            and 0 < data.nbytes <= EXTENT, "HIA source extent")
    require(0 < np.prod(shape) * 8 <= EXTENT, "HIA destination extent")
    out = np.empty(shape, dtype="<i8")
    code = fn(data.ctypes.data, data.nbytes, out.ctypes.data, out.nbytes, *args)
    require(code == 0, "HIA buffer ABI status")
    return out


class Fields:
    """One nonempty sequence. The caller supplies all matrix-vector operations."""
    def __init__(self, directory):
        self.layers, layers = _build(directory, "q27_layers", ("q27_rms", "q29_mix", "q27_residual"))
        self.fields, fields = _build(directory, "q29_fields", ("q29_channels",))
        self.reports = dict(q27_layers=layers, q29_fields=fields)

    def rms(self, h):
        require(h.ndim == 1 and 0 < len(h) <= 4096, "RMS width")
        x = _words(h, 16, H)
        return _call(self.layers.q27_rms, x, h.shape).astype(np.float64) / H

    def channels(self, drive, clock, gate):
        require(drive.shape == clock.shape == gate.shape and drive.ndim == 1
                and 0 < drive.size <= EXTENT//96, "field shape")
        data = np.column_stack((_words(drive, 4, F), _words(clock, 16, F), _words(gate, 16, F)))
        output = _call(self.fields.q29_channels, data, (len(drive), 12))
        require(output.min() >= 0 and output[:, :5].max() <= Q and
                output[:, 5:11].max() <= F and output[:, 11].max() <= 2*F, "field range")
        return output

    def mix(self, b24, sigmoid29):
        require(b24.shape == sigmoid29.shape and b24.ndim == 1 and b24.size > 0
                and b24.dtype.kind in "iu" and sigmoid29.dtype.kind in "iu"
                and b24.min() >= 0 and b24.max() <= Q
                and sigmoid29.min() >= 0 and sigmoid29.max() <= F, "state or gate domain")
        data = np.column_stack((b24.astype("<i8"), sigmoid29.astype("<i8")))
        return _call(self.layers.q29_mix, data, b24.shape).astype(np.float64) / F

    def residual(self, h, delta, scale):
        require(h.shape == delta.shape and h.ndim == 1 and 0 < scale <= 1, "residual domain")
        data = np.column_stack((_words(h, 16, H), _words(delta, 16, H)))
        words = _call(self.layers.q27_residual, data, h.shape, round(scale*H))
        return words.astype(np.float64) / H

    def forward(self, model, x, affine, renewal):
        require(model.cfg.rms_eps == 1e-6 and model.cfg.initial_boundary == .5 and
                model.cfg.initial_ready == .5 and model.cfg.dt_min == .05 and
                model.cfg.dt_max == 1., "unsupported channel profile")
        require(x.ndim == 3 and x.shape[0] == 1 and x.shape[2] == 32 and x.shape[1] > 0
                and np.abs(x).max() <= 1, "event shape")
        scale = model.cfg.effective_residual_scale
        h = affine.linear(x, *model.pair("input_projection"))
        end = []
        extrema = np.zeros(3)
        for i in range(model.cfg.layers):
            prefix = f"blocks.{i}."
            z = np.asarray([[self.rms(row) for row in h[0]]])
            drive, clock, gate = [affine.linear(z, *model.pair(prefix+key))
                                  for key in ("drive", "time", "gate")]
            extrema = np.maximum(extrema, [np.max(abs(t)) for t in (drive, clock, gate)])
            state = np.full((model.cfg.width, 7), Q//2, dtype="<u8")
            mixed = []
            for d, c, g in zip(drive[0], clock[0], gate[0]):
                controls = self.channels(d, c, g)
                state[:, 2:] = controls[:, :5]
                state[:, :2] = renewal.step(state)
                mixed.append(self.mix(state[:, 0], controls[:, 5]))
            end.append(tuple(state[None, :, j].astype(np.float64)/Q for j in (0, 1)))
            out = affine.linear(np.asarray([mixed]), *model.pair(prefix+"out"))
            h = np.asarray([[self.residual(a, b, scale) for a,b in zip(h[0], out[0])]])
        heads = {name: affine.linear(h, *model.pair("heads."+name)) for name in model.cfg.heads}
        return h, heads, end, extrema
