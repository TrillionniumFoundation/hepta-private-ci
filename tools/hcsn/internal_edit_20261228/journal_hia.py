"""Replay the signed drive rows in HIA and check every F32 prefix fingerprint."""
import argparse
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from time import perf_counter

import numpy as np

from tools.hcsn.internal_edit_20261228 import local
from tools.hcsn.renewal_evidence_20261228.native_renewal import EXTENT
from tools.hcsn.renewal_evidence_20261228.qualify_hia import require


def digest(a):
    return sha256(a.tobytes(order="C")).hexdigest()


def words(a):
    require(a.dtype == np.dtype("<f4") and 0 < a.size <= EXTENT//8, "binary32 buffer")
    bits = a.view("<u4")
    mag = bits & 0x7fffffff
    require(((mag == 0) | ((mag >= 24 << 23) & (mag < 254 << 23))).all(),
            "unsupported binary32 magnitude")
    return bits.astype("<u8", order="C")


class Editor:
    def __init__(self, directory):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        source = Path(__file__).with_name("binary32_edit.hepta").read_bytes()
        path = Path(directory) / "binary32_edit.so"
        build = build_core(assemble_program(source), path, backend="native", kind="shared",
                           foreign_buffer_exports=(("binary32_edit", EXTENT),))
        require(build["ok"] and sha256(path.read_bytes()).hexdigest() == build["artifact_sha256"],
                "HIA editor ELF")
        self.report = {k: build[k] for k in ("profile", "target", "core_sha256",
                       "artifact_sha256", "artifact_bytes", "machine_text_bytes",
                       "object_sha256", "implementation_sha256", "exports")}
        self.report["source_sha256"] = sha256(source).hexdigest()
        self.lib = ct.CDLL(str(path.resolve()))
        self.fn = self.lib.binary32_edit
        self.fn.argtypes = (ct.c_void_p, ct.c_uint64)*2 + (ct.c_uint64,)
        self.fn.restype = ct.c_uint64
        self.calls = self.sites = 0

    def apply(self, block, row, reverse=False):
        require(block.ndim == 2 and block.shape[0] % 2 == 0 and row.shape == block.shape[1:]
                and type(reverse) is bool, "signed row shape")
        a, b = words(block), words(row)
        status = self.fn(a.ctypes.data, a.nbytes, b.ctypes.data, b.nbytes, int(reverse) << 31)
        # The float oracle only checks. The returned matrix always comes from HIA.
        oracle = np.empty_like(block)
        oracle[0::2] = block[0::2] - row if reverse else block[0::2] + row
        oracle[1::2] = block[1::2] + row if reverse else block[1::2] - row
        require(not status and np.array_equal(a, oracle.view("<u4")), "binary32 bit mismatch")
        self.calls += 1
        self.sites += a.size
        return a.astype("<u4").view("<f4")

    def write(self, matrix, lane, delta, reverse=False):
        width = matrix.shape[0]
        require(matrix.shape == (width, width) and width % 8 == 0 and 0 <= lane < 4
                and delta.shape == (width,), "invalid lane or dimensions")
        # The selected row order is +, -, +, -; keep every native block pair-aligned.
        selected = np.flatnonzero((np.arange(width)//2) % 4 == lane)
        count = (EXTENT // (8*width)) & ~1
        require(count > 0, "oversized row pair")
        for start in range(0, len(selected), count):
            ix = selected[start:start+count]
            matrix[ix] = self.apply(matrix[ix], delta, reverse)


def test(core):
    # Halfway cases around +/-1, carry into the exponent, exact cancellation,
    # largest admitted magnitudes, minimum exponent gap and signed zero.
    nums = np.array([0, -0., 1., -1., 1.+2**-23, 2.-2**-23, 1., 1., 1., 1., 1.,
                     2.**-103, 2.**-103*(1.+2**-23), 2.**126, -2.**126], dtype="<f4")
    delta = np.array([-0., -0., 2**-24, -2**-24, 2**-24, 2**-24, -1., -2**-25,
                      -2**-25*(1.+2**-23), 2**-26, 2**-27,
                      -2.**-103, -2.**-103, 2.**126, -2.**126], dtype="<f4")
    for flag in (False, True):
        core.apply(np.stack((nums, -nums)), delta, flag)
    rng = np.random.default_rng(20261228)
    for trial in range(8):
        # Both wide exponent gaps and the closer exponents typical of these edits.
        lo, hi = (24, 254) if trial < 4 else (94, 121)
        def sample(shape):
            value = rng.integers(lo << 23, hi << 23, shape, dtype="<u4")
            value |= rng.integers(0, 2, shape, dtype="<u4") << 31
            return value.view("<f4")
        core.apply(sample((64, 2048)), sample(2048), bool(trial % 2))
    bad = [np.nan, np.inf, 2.**127, 2.**-104, 2.**-149]
    for x in bad:
        try:
            core.apply(np.zeros((2, 1), "<f4"), np.array([x], "<f4"))
        except ValueError:
            continue
        raise AssertionError("unsupported domain")
    return dict(boundary_and_random_bits=core.sites, invalid_rejected=len(bad))


def run(size, models, installed, journals, pin, expected, core):
    before_calls, before_sites = core.calls, core.sites
    t0 = perf_counter()
    with local.Local(models/size, installed/size, pin) as model:
        model.enabled = False
        parent = model.weight("blocks.0.drive.weight")
        require(not model.modified and model.identity == expected["parent"], "parent identity")
        model.enabled = True
        fused = model.weight("blocks.0.drive.weight")
        require(digest(fused) == expected["final_incremental_vs_fused"]["canonical_sha"]
                and digest(parent) == model.m["edited"][0]["pre"], "drive identity")
    d = parent.shape[0]
    with np.load(journals/(size+".npz"), allow_pickle=False) as a:
        # No stored decoded outputs or semantic coefficients are needed.
        lanes, deltas, fingerprints = a["lanes"], a["deltas"], a["fingerprints"]
    require(lanes.shape == (64,) and lanes.dtype.kind in "iu" and
            np.array_equal(lanes[:4], np.arange(4)) and (lanes < 4).all() and
            (lanes >= 0).all() and deltas.shape == (64, d) and
            deltas.dtype == np.dtype("<f4") and fingerprints.shape == (61,),
            "journal schema")
    require(expected["size"] == size and expected["epochs"] == len(fingerprints) and
            expected["journal_entries"] == len(lanes), "journal coverage")
    t1 = perf_counter()
    matrix = parent.copy()
    hashes = []

    def apply(i, reverse=False):
        core.write(matrix, int(lanes[i]), deltas[i], reverse)

    for i in range(len(lanes)):
        apply(i)
        if i >= 3:
            got = digest(matrix)
            require(got == fingerprints[i-3], "prefix matrix mismatch")
            hashes.append(got)
        if i == 3:
            seed = matrix.copy()
    t2 = perf_counter()
    require(hashes[0] == expected["seed_matrix"] and hashes[-1] == expected["full_matrix"],
            "journal terminal hashes")
    fused_diff = dict(nonidentical=int(np.count_nonzero(matrix != fused)),
                      max_abs=float(abs(matrix-fused).max()))
    for i in range(len(lanes)-1, 3, -1):
        apply(i, True)
    reverse_diff = dict(nonidentical=int(np.count_nonzero(matrix != seed)),
                        max_abs=float(abs(matrix-seed).max()))
    for key, actual in (("final_incremental_vs_fused", fused_diff),
                        ("reverse_subtracted", reverse_diff)):
        require(all(expected[key][k] == x for k, x in actual.items()), "rounding differences")
    t3 = perf_counter()
    matrix = parent.copy()
    for i in range(4):
        apply(i)
    require(digest(matrix) == hashes[0] and np.array_equal(matrix.view("<u4"), seed.view("<u4")),
            "exact replay failed")
    require(core.sites-before_sites == 128*(d*d//4), "missing native edits")
    return dict(size=size, width=d, parent=model.identity, body=pin,
                journal_lanes=digest(lanes), journal_deltas=digest(deltas),
                forward_entries=64, checked_prefixes=len(hashes), seed_sha256=hashes[0],
                final_sha256=hashes[-1], prefix_sha256=sha256("".join(hashes).encode("ascii")).hexdigest(),
                forward_bit_checks=64*(d*d//4), inverse_entries=60, replay_entries=4,
                native_calls=core.calls-before_calls, all_bit_checks=core.sites-before_sites,
                sequential_vs_fused=fused_diff, reverse_vs_seed=reverse_diff, exact_seed_replay=True,
                seconds=dict(load=t1-t0, forward_with_checks=t2-t1, reverse_with_checks=t3-t2,
                             seed_replay_with_checks=perf_counter()-t3))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("models", "installed", "journals", "receipts"):
        parser.add_argument(key, type=Path)
    parser.add_argument("sizes", choices=local.SIZES, nargs="+")
    args = parser.parse_args()
    def records(name):
        lines = (args.receipts/name).read_text().splitlines()
        return {r["size"]: r for r in map(json.loads, lines)}
    pins, expected = records("build.jsonl"), records("sequential.jsonl")
    with tempfile.TemporaryDirectory(prefix="hia-journal-") as tmp:
        editor = Editor(tmp)
        out = dict(build=editor.report, checks=test(editor), numpy=np.__version__,
                   scope="First-drive binary32 journal only. No inference or lexical labels.")
        print(json.dumps(out, allow_nan=False), flush=True)
        for size in args.sizes:
            result = run(size, args.models, args.installed, args.journals,
                         pins[size]["manifest"], expected[size], editor)
            print(json.dumps(result, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
