"""Check installed first-drive query responses on independent single-event addresses."""
import argparse
import ctypes as ct
from hashlib import sha256
import json
import math
from pathlib import Path
import tempfile
from time import perf_counter

import numpy as np

from tools.hcsn.internal_edit_20261228 import infer, local
from tools.hcsn.renewal_evidence_20261228.native_dense import NativeAffine
from tools.hcsn.renewal_evidence_20261228.native_fields import Fields, F
from tools.hcsn.renewal_evidence_20261228.native_renewal import NativeRenewal, EXTENT
from tools.hcsn.renewal_evidence_20261228.qualify_hia import Q, require


def digest(a):
    return sha256(np.asarray(a, dtype="<f4").tobytes(order="C")).hexdigest()


def peak(a, b):
    require(a.shape == b.shape, "shape mismatch")
    value = float(np.abs(a.astype(np.float64)-b).max())
    require(math.isfinite(value), "non-finite comparison")
    return value


class Nearest:
    def __init__(self, directory):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        source = Path(__file__).with_name("q29_nearest.hepta").read_bytes()
        path = Path(directory) / "q29_nearest.so"
        build = build_core(assemble_program(source), path, backend="native", kind="shared",
                           foreign_buffer_exports=(("q29_nearest", EXTENT),))
        require(build["ok"] and sha256(path.read_bytes()).hexdigest() == build["artifact_sha256"],
                "HIA decoder ELF")
        self.report = {k: build[k] for k in ("profile", "target", "core_sha256",
                       "artifact_sha256", "artifact_bytes", "machine_text_bytes",
                       "object_sha256", "implementation_sha256", "exports")}
        self.report["source_sha256"] = sha256(source).hexdigest()
        self.lib = ct.CDLL(str(path.resolve()))
        self.fn = self.lib.q29_nearest
        self.fn.argtypes = (ct.c_void_p, ct.c_uint64)*3
        self.fn.restype = ct.c_uint64

    def decode(self, scores, levels):
        require(scores.ndim == 2 and scores.shape[1] == 4 and 0 < scores.size <= EXTENT//8
                and levels.shape == (7,) and np.max(abs(scores)) <= 2
                and np.max(abs(levels)) <= 2, "score or level domain")
        x = np.rint(scores.astype(np.float64)*F).astype("<i8", order="C")
        v = np.rint(levels.astype(np.float64)*F).astype("<i8")
        require(np.all(np.diff(v) > 0), "non-increasing level")
        table = np.column_stack((v, (2*infer.ALPHABET).astype("<i8")))
        out = np.full(x.shape, 999, dtype="<i8")
        status = self.fn(x.ctypes.data, x.nbytes, table.ctypes.data, table.nbytes,
                         out.ctypes.data, out.nbytes)
        expected = infer.ALPHABET[np.argmin(abs(x[..., None] - v), axis=-1)]
        result = out.astype("<f4")/np.float32(2)
        require(not status and np.array_equal(result, expected), "integer nearest mismatch")
        return result


def impulse(controls, states, drive, clock):
    """Independent addresses. Initialize both states for each row, no temporal carry."""
    require(drive.ndim == 2 and drive.shape == clock.shape, "drive and time")
    width = drive.shape[-1]
    ones = np.full(width, F, dtype="<i8")
    zero = np.zeros(width, np.float32)
    words = np.full((width, 7), Q//2, dtype="<u8")
    response = np.empty_like(drive, dtype=np.float64)
    for i, (d, t) in enumerate(zip(drive, clock)):
        words[:, 2:] = controls.channels(d, t, zero)[:, :5]
        b = states.step(words)[:, 0]
        response[i] = controls.mix(b, ones)
    return response


def levels_hia(core, states, affine):
    # Synthesize seven physical reference levels with both clock durations.
    x = infer.DRIVE.astype(np.float64)
    signs = np.column_stack((x, -x, x, -x))
    dt = np.array([infer.FAST, infer.FAST, infer.SLOW, infer.SLOW])
    clocks = np.tile(np.log((dt-.05)/(1-dt)), (7, 1))
    b = impulse(core, states, signs, clocks)
    w = np.array([[.9, -.9, .1, -.1]])/(2*infer.CONTRAST)
    return affine.linear(b[:, None], w, np.zeros(1))[:, 0, 0]


def test_decoder(decoder):
    levels = np.arange(-3, 4, dtype=np.float64)/4
    ties = (levels[1:] + levels[:-1])/2
    data = np.r_[ties, ties-1/F, ties+1/F, -2, 2].reshape(-1, 4)
    choices = decoder.decode(data, levels)
    require(np.array_equal(choices.ravel()[:6], infer.ALPHABET[:-1]), "lower index tie break")
    for x, values in ((data[:0], levels), (data+np.nan, levels), (data*2, levels),
                      (data, levels[::-1]), (data, np.zeros(7)), (data, levels[:-1])):
        try:
            decoder.decode(x, values)
        except ValueError:
            continue
        raise AssertionError("invalid decoder input")


def run(size, models, installed, pins, saved, core, states, affine, decoder, levels,
        parent_control=False):
    affine.reset()
    before = states.steps, states.lanes
    t0 = perf_counter()
    pin = pins[size]
    with local.Local(models/size, installed/size, pin) as model:
        require(model.cfg.rms_eps == 1.e-6 and model.cfg.initial_boundary == .5 and
                model.cfg.initial_ready == .5 and model.cfg.dt_min == .05 and
                model.cfg.dt_max == 1. and model.size == size, "unsupported parent")
        n = len(model.m["vocabulary"])
        rows, d = n+32, model.cfg.width
        require(n == 733 and rows+40 <= d, "address capacity")
        model.enabled = not parent_control
        names = ("input_projection", "blocks.0.drive", "blocks.0.time")
        wi, wd, wt = [model.pair(name) for name in names]
        require(model.modified == (set() if parent_control else {"blocks.0.drive.weight"}) and
                model.used == {name+suffix for name in names for suffix in (".weight", ".bias")},
                "local tensor coverage")
        loaded = perf_counter()
        # All 765 inputs share the same four constant presence channels.
        u = np.zeros((1, 1, 32), np.float32)
        u[:, :, 4:8] = 1
        shared = affine.linear(u, *wi)[0, 0]
        offsets = (math.sqrt(12*d)/8 * infer.dct_basis(d)[:, 40:40+rows].T).astype("<f4")
        h = np.asarray([core.residual(shared, v, 1.) for v in offsets])
        z = np.asarray([core.rms(row) for row in h])[:, None]
        normalized = perf_counter()
        drive = affine.linear(z, *wd)
        clock = affine.linear(z, *wt)
        projected = perf_counter()
        boundary = impulse(core, states, drive[:, 0], clock[:, 0])
        channels = perf_counter()
        idx = np.arange(d)
        branch = (idx//2) % 4
        duration = np.where(idx % 16 < 8, .9, .1)
        w = (np.eye(4)[:, branch]*(1-2*(idx % 2))*duration/(2*infer.CONTRAST*(d//16))).astype("<f4")
        scores = affine.linear(boundary[:, None], w, np.zeros(4))[:, 0]
        decoded = decoder.decode(scores, levels)
        done = perf_counter()
        # Only after native inference, evaluate the independent F32 path.
        baseline, reference, weight = model.probe(np.arange(rows))
        require(np.array_equal(w, weight), "readout mismatch")
        cache_error = None
        if saved is not None:
            with np.load(saved/(size+".npz"), allow_pickle=False) as cache:
                cache_error = peak(cache["scores"], scores)
                require(np.array_equal(cache["weight"], w) and
                        np.array_equal(reference, cache["decoded"]) and cache_error < 1.e-4,
                        "saved first-layer replay mismatch")
        ref_h = infer.linear(np.repeat(u, rows, axis=0), *wi)[:, 0] + offsets
        ref_z = (ref_h/np.sqrt((ref_h*ref_h).mean(axis=1, keepdims=True)+model.cfg.rms_eps))[:, None]
        ref_d = infer.linear(ref_z, *wd)
        ref_t = infer.linear(ref_z, *wt)
        ref_b = infer.scan(ref_d, ref_t)[0][:, 0]
        errors = dict(input_and_address=peak(h, ref_h), rms=peak(z, ref_z),
                      drive=peak(drive, ref_d), time=peak(clock, ref_t),
                      boundary=peak(boundary, ref_b), scores=peak(scores, baseline))
        require(max(errors.values()) < 1.e-4, "numeric tolerance")
        require(affine.rows == d + rows*(2*d+4) and affine.macs == d*32 + rows*(2*d*d+4*d)
                and affine.once == 33*d + (2*d+4)*(d+1)
                and states.steps-before[0] == rows and states.lanes-before[1] == rows*d,
                "partial first-layer coverage")
        require(np.array_equal(decoded, reference) and not decoded[n:].any(),
                "decoded address mismatch")
        exact = digest(decoded[:n]) == model.m["lexicon_sha256"]
        if parent_control:
            require(not exact and not decoded.any(), "unexpected response from unedited parent")
        else:
            require(exact, "lexicon digest mismatch")
        margins = np.sort(np.abs(scores[:, :, None].astype(float)-levels.astype(float)), axis=2)
        edit = model.m["edited"][0]
        require(digest(wd[0]) == edit["pre" if parent_control else "post"], "drive provenance")
        if parent_control:
            return dict(size=size, width=d, parent=model.identity, body=pin,
                        unedited_drive=digest(wd[0]), readout=digest(w),
                        parent_tensors=len(model.used), addresses=n, blank_addresses=32,
                        equal_decoded_cells=decoded.size, nonzero=int(np.count_nonzero(decoded)),
                        native_weight_products=affine.macs, exact_q48_rows=affine.rows,
                        exact_q24_state_pairs=rows*d, max_abs_error=errors,
                        max_absolute_score=float(abs(scores).max()), lexicon_hash_match=exact,
                        seconds=dict(verified_load=loaded-t0, native_with_checks=done-loaded,
                                     float_validation=perf_counter()-done))
        return dict(size=size, width=d, parent=model.identity, body=pin,
                    drive_before=edit["pre"], drive_after=edit["post"],
                    changed=edit["changed"], readout=digest(w), parent_tensors=len(model.used),
                    addresses=n, exact_nonblank_address_rows=n, exact_blank_address_rows=32,
                    equal_decoded_cells=decoded.size, blank_nonzero=0,
                    decoded_sha256=digest(decoded[:n]), lexicon_hash_match=True,
                    affine_packed_scalars=affine.once, gemv_calls=affine.calls,
                    native_weight_products=affine.macs, exact_q48_rows=affine.rows,
                    largest_q48_bound=affine.largest_bound, exact_q24_state_pairs=rows*d,
                    max_abs_error=errors, saved_scores_max_error=cache_error,
                    peak_level_error=float(margins[:, :, 0].max()),
                    min_decision_margin=float(np.min(margins[:, :, 1]-margins[:, :, 0]))/2,
                    seconds=dict(verified_load=loaded-t0, address_rms=normalized-loaded,
                                 drive_time=projected-normalized, hcsn=channels-projected,
                                 read_decode=done-channels, native_with_checks=done-loaded,
                                 float_validation=perf_counter()-done))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("models", "installed", "pins"):
        p.add_argument(name, type=Path)
    p.add_argument("sizes", choices=infer.SIZES, nargs="+")
    p.add_argument("--saved", type=Path, help="also compare existing Local.probe NPZs")
    p.add_argument("--parent-control", action="store_true", help="disable the installed drive")
    a = p.parse_args()
    if a.parent_control and a.saved:
        p.error("the saved edited reference does not apply to the unedited parent")
    pins = {r["size"]: r["manifest"] for r in map(json.loads, a.pins.read_text().splitlines())}
    with tempfile.TemporaryDirectory(prefix="hia-local-") as tmp:
        fields, states, affine, decoder = Fields(tmp), NativeRenewal(tmp), NativeAffine(tmp), Nearest(tmp)
        test_decoder(decoder)
        levels = levels_hia(fields, states, affine)
        error = peak(levels, infer.levels())
        require(error < 1.e-6, "level synthesis error")
        builds = dict(**fields.reports, q24_gemv=affine.report,
                      q24_renewal=states.report, q29_nearest=decoder.report)
        scope = ("Unedited parent control. Independent one-step addresses." if a.parent_control
                 else "First installed drive only. Independent one-step addresses.")
        print(json.dumps(dict(scope=scope,
                              builds=builds, level_max_abs=error, level_pairs=states.lanes,
                              decoder_boundaries=20, rejected=6, tolerance=1.e-4,
                              numpy=np.__version__), allow_nan=False), flush=True)
        for size in a.sizes:
            result = run(size, a.models, a.installed, pins, a.saved,
                         fields, states, affine, decoder, levels, a.parent_control)
            print(json.dumps(result, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
