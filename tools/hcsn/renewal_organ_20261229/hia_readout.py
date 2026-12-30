"""Verify a native HIA v9 perception head on a frozen PERC child.

Requires the pinned public Hepta checkout on PYTHONPATH, GNU ld, Linux x86-64
and a single CPU BLAS thread. Host computes latent and edge inputs only.
No fit, downloaded ELF, precomputed logits, or behavior fallback.
"""
import argparse
import ctypes as ct
import json
import platform
import tempfile
from pathlib import Path

import numpy as np
from sklearn.datasets import load_digits
from hepta import hia_agent_assembly as assembly
from hepta import hia_binary64_gemm as gemm
from hepta import hia_program_native as native

import batched
import field_edit as fe
import forge
import ink
import ink_alt
import perception

HEPTA = "632c7a928a762b2de842fed56f4d658ad07ff675"
SOURCE = Path(__file__).with_name("hia_readout.hepta")
Q = 1 << 24
Q_SOURCE = "719e413f5dbba5290ad4083946250c1eadab9c1bc6f2e4ba478fe74f366b3f07"
OBJ = {
    "q24": "32cb4a828084dc2850de0952625da5a371d2326d6be2e09de0e323fcb2024072",
    "r50": "efc8fad1d4792d192be03ac95748c7f41da1a83e8eddc37b6139b9f5ab118cc4",
}
G_SOURCE = "71f82df339460e081d661d4cd6486bff3de66fce1c528f45adc3e54b3fb164e6"


def check(ok, note):
    if not ok:
        raise ValueError(note)


def build(directory, name):
    if name == "q24":
        check(forge.sha(SOURCE) == Q_SOURCE, "unexpected Q24 source")
        p = assembly.assemble_program(SOURCE.read_text("ascii"))
        exports = (("path_peak_q24", 1 << 20), ("digit_q48", 1 << 20))
        opts = {}
        source = Q_SOURCE
    else:
        check(name == "r50" and gemm.REFERENCE_SHA256 == G_SOURCE, "unexpected R50 source")
        p = gemm.reference_program()
        exports = gemm.BUFFER_EXPORTS
        opts = dict(binary64_sse2=gemm.SELECTION)
        source = G_SOURCE
    image = native.emit_program_machine(p, foreign_buffer_exports=exports, **opts)
    check(image.sha256 == OBJ[name], "unexpected compiler output")
    path = directory / (name + ".so")
    receipt = native.compile_program_machine(image, program=p, output=path, linker="ld", **opts)
    if name == "r50":
        gemm.verify_gemm_library(p, library=path, receipt=receipt, **opts)
    else:
        duplicate = directory / "rebuild.so"
        native.compile_program_machine(image, program=p, output=duplicate, linker="ld", **opts)
        check(path.read_bytes() == duplicate.read_bytes(), "nonidentical Q24 rebuild")
    result = dict(source_sha256=source, core_sha256=p.sha256, object_sha256=image.sha256,
                  compiler_sha256=image.implementation_sha256, shared_sha256=forge.sha(path),
                  elf_rebuild_equal=True, target=image.target, profile=image.profile)
    lib = ct.CDLL(str(path))
    for sym, _ in exports:
        func = getattr(lib, sym)
        func.argtypes = [ct.c_void_p, ct.c_size_t] * (2 if sym == "digit_q48" else 3)
        if name == "r50":
            func.argtypes += [ct.c_size_t]
        func.restype = ct.c_uint64
    return lib, result


def invoke(func, *buffers, n=None, expect=0):
    args = []
    for i, buf in enumerate(buffers):
        check(buf.flags.c_contiguous and buf.flags.aligned and 0 < buf.nbytes <= (1 << 20),
              "bad foreign buffer")
        check(buf.dtype == ("<f8" if n is not None else "<i8"), "ABI dtype")
        if i == len(buffers)-1:
            check(buf.flags.writeable and not any(np.shares_memory(buf, b) for b in buffers[:-1]),
                  "invalid output")
        args.extend((buf.ctypes.data, buf.nbytes))
    if n is not None:
        args.append(n)
    before = buffers[-1].tobytes() if expect else None
    check(func(*args) == expect, "unexpected native return code")
    if expect:
        check(before == buffers[-1].tobytes(), "rejected input wrote output")


def test_controls(q, r):
    x = np.full(320, Q, dtype="<i8")
    w = np.full((108, 320), -Q, dtype="<i8")
    peak = np.zeros(1, dtype="<i8")
    invoke(q.path_peak_q24, x, w, peak)
    check(peak[0] == -320*Q*Q, "all-negative peak")
    w[-1] *= -1
    invoke(q.path_peak_q24, x, w, peak)
    check(peak[0] == 320*Q*Q, "last row positive boundary")
    invoke(q.path_peak_q24, x[:-1], w, peak, expect=1)
    p = np.full(80, -320*Q*Q, dtype="<i8")
    y = np.zeros(11, dtype="<i8")
    invoke(q.digit_q48, p, y)
    check((y[:10] == -1600*Q*Q).all() and y[-1] == 0, "negative ties")
    p[8:10] = 320*Q*Q
    p[78:] = p[8:10]
    invoke(q.digit_q48, p, y)
    check(y[1] == y[9] == 1600*Q*Q and y[-1] == 1, "top-2 ties")
    invoke(q.digit_q48, p, y[:-1], expect=1)
    h = np.ones((2, 128), dtype="<f8")
    a = np.ones((1, 128), dtype="<f8")
    b = np.full((2, 1), 123.0, dtype="<f8")
    invoke(r.r17_gemm2x128, h, a, b, n=0, expect=1)
    invoke(r.r17_gemm2x128, h, a, b, n=513, expect=1)
    invoke(r.r17_gemm2x128, h, a, b[:1], n=1, expect=1)
    h[1, -1] = 0.1  # not a binary32 lift
    invoke(r.r17_gemm2x128, h, a, b, n=1, expect=2)
    h[1, -1] = 1.0
    a[0, -1] = np.inf
    invoke(r.r17_gemm2x128, h, a, b, n=1, expect=2)
    a[0, -1] = -1.
    invoke(r.r17_gemm2x128, h, a, b, n=1)
    check((b == 126.).all(), "R50 signed check")
    return dict(boundary_and_tie_cases=5, rejected_without_write=7)


def feature_rows(root, size, child, images):
    folder = root / size
    manifest = folder / "manifest.json"
    m = json.loads(manifest.read_text())
    check(m["source"] == forge.pin() and m["preset"] == size, "wrong parent")
    read = set()

    def load(n):
        p = folder / (n + ".npy")
        check(forge.sha(p) == m["tensors"][n]["sha256"], "parent tensor mismatch")
        read.add(n)
        return np.load(p, allow_pickle=False)

    cfg = forge.program.config_for(size)
    proj = load("input_projection.weight")
    with np.load(child, allow_pickle=False) as z:
        check(z["generation"].item() == 1 and z["parent"].item() == forge.sha(manifest),
              "wrong child")
        bank, decoder = z["field"], z["decoder"]
    check(bank.shape == (8640, 320) and bank.dtype == "<f4" and fe.sha(bank) == perception.EXPECTED,
          "bad field")
    check(decoder.dtype == "<f4" and np.array_equal(decoder, 64./cfg.width*proj.T),
          "bad decoder")
    x = batched.linear(ink.features(images), proj, load("input_projection.bias"))
    for i in range(cfg.layers):
        weights = {s+"."+t: load(f"blocks.{i}.{s}.{t}") for s in ("drive", "time", "gate", "out")
                   for t in ("weight", "bias")}
        for j in range(0, len(x), 256):
            x[j:j+256] = batched.layer(x[j:j+256], weights, cfg)
    check(read == set(m["tensors"]) - {"ink.weight"}, "incomplete parent body")
    frames = (x.reshape(-1, cfg.width) @ decoder.T).reshape(-1, 64)
    edges = ink_alt.features(images)[:, 64:]
    v = np.concatenate((np.float32(np.sqrt(.60))*frames, edges), axis=1)
    check(v.dtype == "<f4" and v.shape == (len(images), 320), "bad observations")
    for a in (v, bank):
        check(np.isfinite(a).all() and np.max(np.abs(a)) <= 1., "outside Q24 admissible domain")
    identity = dict(preset=size, layers=cfg.layers, tensors_read=len(read), skipped=["ink.weight"],
                    parent_sha256=forge.sha(manifest), field_sha256=fe.sha(bank),
                    decoder_sha256=fe.sha(decoder), inputs_sha256=fe.sha(v),
                    negative_inputs=int((v < 0).sum()), negative_weights=int((bank < 0).sum()))
    return v, bank, identity


def q24_head(q, v, bank):
    iq = np.rint(v.astype("<f8") * Q).astype("<i8")
    bw = np.rint(bank.astype("<f8") * Q).astype("<i8")
    table = bw.reshape(80, 108, 320)
    p = np.empty((len(v), 80), dtype="<i8")
    y = np.empty((len(v), 11), dtype="<i8")
    for i, x in enumerate(iq):
        for j, rows in enumerate(table):
            invoke(q.path_peak_q24, x, rows, p[i, j:j+1])
        invoke(q.digit_q48, p[i], y[i])
    # Independent NumPy integer GEMM, pooling, and winner check.
    for i in range(0, len(v), 64):
        raw = iq[i:i+64] @ bw.T
        peaks = raw.reshape(-1, 10, 8, 108).max(axis=-1)
        check(np.array_equal(p[i:i+64], peaks.reshape(-1, 80)), "peak mismatch")
        ordered = np.sort(peaks, axis=-1)
        ref = 4*ordered[:, :, -1] + ordered[:, :, -2]
        check(np.array_equal(y[i:i+64, :10], ref), "weighted score mismatch")
        check(np.array_equal(y[i:i+64, 10], ref.argmax(axis=1)), "winner mismatch")
    # Upper bound derived in integer units. Each rounded value differs by <= half an ulp.
    # |x*w - xq*wq| <= (|xq|+|wq|)/(2Q)+1/(4Q^2) per coordinate.
    bound4 = 2*(np.abs(iq).sum(axis=1)+np.abs(bw).sum(axis=1).max()) + 320
    ordered = np.sort(y[:, :10], axis=1)
    gap = ordered[:, -1] - ordered[:, -2]
    # gap/(5Q^2)>2*bound4/(4Q^2) iff gap*2>5*bound4. All arithmetic here fits i64.
    certified = (gap*2 > 5*bound4)
    summary = dict(images=len(v), useful_signed_macs=int(len(v)*8640*320),
                   path_calls=int(p.size), decision_calls=len(v), exact_path_peaks=int(p.size),
                   exact_weighted_scores=len(v)*10, exact_decisions=len(v), q24_bank_sha256=fe.sha(bw),
                   q48_output_sha256=fe.sha(y), certified_vs_real_input_field=int(certified.sum()),
                   bound_max=float(bound4.max()/(4*Q*Q)), gap_min=float(gap.min()/(5*Q*Q)))
    return y[:, :10].astype("<f8") / (5*Q*Q), y[:, 10], summary


def r50_head(r, v, bank):
    # Upstream Core fixes K=128, two rows, 1..512 columns. The host zero-pads
    # the final 64 columns and a missing second sample, then adds block totals.
    pad = len(v) % 2
    x = np.pad(v.astype("<f8"), ((0, pad), (0, 64)))
    w = np.pad(bank.astype("<f8"), ((0, 0), (0, 64)))
    accum = np.zeros((len(x), 8640), dtype="<f8")
    calls = words = 0
    for i in range(0, len(x), 2):
        for j in range(0, len(w), 512):
            for k in range(0, 384, 128):
                h = np.ascontiguousarray(x[i:i+2, k:k+128])
                a = np.ascontiguousarray(w[j:j+512, k:k+128])
                y = np.empty((2, len(a)), dtype="<f8")
                invoke(r.r17_gemm2x128, h, a, y, n=len(a))
                ref = np.zeros_like(y)
                for t in range(128):
                    ref += h[:, t, None] * a[None, :, t]
                check(y.tobytes() == ref.tobytes(), "R50 bitwise mismatch")
                calls += 1
                words += y.size
                accum[i:i+2, j:j+len(a)] += y
    best = np.sort(accum[:len(v)].reshape(-1, 10, 8, 108).max(axis=3), axis=-1)
    scores = .8*best[:, :, -1] + .2*best[:, :, -2]
    return scores, dict(images=len(v), calls=calls, exact_binary64_partials=words,
                        useful_signed_macs=len(v)*8640*320, padded_macs=words*128,
                        pooled_sha256=fe.sha(scores))


def run(args):
    ds = load_digits()
    check(1 <= args.r50_samples <= args.samples <= len(ds.images), "invalid sample count")
    images = ds.images[:args.samples]/16.
    with tempfile.TemporaryDirectory(prefix="hia-readout-") as temp:
        q, qb = build(Path(temp), "q24")
        r, rb = build(Path(temp), "r50")
        controls = test_controls(q, r)
        print("Native rebuild and controls passed", flush=True)
        v, bank, identity = feature_rows(args.root, args.size, args.field, images)
        f32 = fe.pool(v, bank)
        f64 = fe.pool(v.astype("<f8"), bank.astype("<f8"))
        print("Host body complete", flush=True)
        qr, pred, qs = q24_head(q, v, bank)
        print("Q24 head verified", len(v), flush=True)
        n = args.r50_samples
        gr, gs = r50_head(r, v[:n], bank)
    for scores, winner, info in ((qr, pred, qs), (gr, gr.argmax(1), gs)):
        for mode, ref in (("f32", f32), ("f64", f64)):
            target = ref[:len(winner)]
            info["max_abs_vs_"+mode] = float(np.max(np.abs(scores-target)))
            info["changed_vs_"+mode] = int((winner != target.argmax(axis=1)).sum())
        info["correct"] = int((winner == ds.target[:len(winner)]).sum())
        info["first_ten"] = winner[:10].tolist()
    return dict(task="PERC child head only, sklearn digits in original order",
                source="TrillionniumFoundation/Hepta@"+HEPTA,
                runtime=dict(machine=platform.machine(), python=platform.python_version(),
                             numpy=np.__version__, runner_sha256=forge.sha(Path(__file__))),
                builds=dict(q24=qb, r50=rb), controls=controls, identity=identity,
                q24_native=qs, r50_host_pool=gs,
                host_f32_correct=int((f32.argmax(1) == ds.target[:len(v)]).sum()),
                reference_label_sha256=fe.sha(ds.target[:len(v)].astype("<i8")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--size", default="0.1B")
    parser.add_argument("--field", type=Path, required=True)
    parser.add_argument("--samples", type=int, default=10)
    parser.add_argument("--r50-samples", type=int, default=10)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    check(not args.out.exists(), "output path already exists")
    report = run(args)
    with args.out.open("x") as out:
        json.dump(report, out, indent=2, allow_nan=False)
        out.write("\n")
    print(report["q24_native"], report["r50_host_pool"], flush=True)
