"""Offline preflight of both registered models, compact expansion and HCSN state transport."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
STEM = HERE.with_name("causal_stem_20261229")
PARENT = HERE.with_name("causal_execute_20261229")
Q = 1 << 24


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path, identity):
    data = path.read_bytes()
    require(sha(data) == identity, path.name)
    return data


def expansion(model):
    # Use independent indexing equivalent to the Rust fixture, without np.roll.
    d = model.d
    raw = bytes.fromhex((HERE/"compact.hex").read_text())
    require(raw == model.book.tobytes()+model.head.tobytes(), "registered F32 book + head")
    require(sha(raw) == "e59b2a8753c90408796dc9a08478500a1e951cba02b7658236b9cef86931992d", "payload")
    phase = lambda i: np.where((i*73+i*i*17)%199 < 99, 1, -1).astype("<f4")
    basis = lambda i,j: model.book[np.where(j==0, 4*d, ((2*i+1)*j)%(4*d))]
    rows, cols = np.arange(d)[:, None], np.arange(d)[None, :]
    matrix = basis(rows,cols[:,:32])*phase(rows)*np.float32(np.sqrt(d)/4)
    parts = [matrix.tobytes()]
    for block in range(4*model.layers):
        s, site = block+1, block%4
        a, k = (rows-17*s-1)%d, (cols-31*s-3)%d
        v = basis(k,a) if site==3 else basis(a,k)
        w = v*phase((rows-13*s)%d)*phase((cols+7*s)%d)*np.float32([.25,.125,.25,1][site])
        t = (((rows+37*(block//4))%d)+.5)/d
        b = np.zeros_like(t)
        if site==1:
            b = -2.5+4*t
        if site==2:
            b = .25-.5*t
        parts.extend([w.tobytes(), b.astype("<f4").tobytes()])
    parts.append(model.head.tobytes())
    full = b"".join(parts)
    require(sha(full) == "4a9cde1eebc4a166e6800dd743807de22476a3dfcb20fe49be3af20523d9dd1d",
            "compact expansion")
    modified = bytearray(full)
    modified[3] ^= 128
    wrong = sha(modified)
    require(wrong == "499bb5f5fcaa7b86f4ff009dd48c546958674a17f0f421e20ad2fb69c24918fe",
            "different body with same readout")
    return {"compact_body_negative_control": wrong, "compact_context_bytes": len(raw)}


def payload(state, scores):
    # Rust Q24 channels use nearest integer, ties away from zero.
    q = scores.astype(np.float64)*Q
    q = (np.sign(q)*np.floor(np.abs(q)+.5)).astype(np.int64)
    prev = np.r_[2*q[8:12]-Q, q[4:8]]
    require(state.min() >= 0 and state.max() <= Q and abs(prev).max() <= 8*Q, "state domain")
    raw = state.transpose(0,2,3,1).astype(">u4").tobytes()+prev.astype(">i4").tobytes()
    back = np.frombuffer(raw[:-32], dtype=">u4").reshape(
        state.shape[0],1,state.shape[3],2).transpose(0,3,1,2)
    require(np.array_equal(state, back), "roundtrip")
    require(np.array_equal(prev, np.frombuffer(raw[-32:], dtype=">i4")), "forecast")
    return raw, back.astype(np.int64)


def test(stem, size, events, files):
    path = STEM/"results"/size
    for f in ("weights.npz", "ci_prior.npz", "manifest.json"):
        read(path/f, files[f"results/{size}/{f}"][1])
    parent, child = (stem.Stem.load(path/name) for name in ("weights.npz","ci_prior.npz"))
    manifest = json.loads((path/"manifest.json").read_bytes())
    require(parent.materialize() == manifest, "expanded base file")
    expected = parent.head.copy()
    expected[8] *= np.float32(.75)
    expected[8,-1] += np.float32(.225)
    require(expected.tobytes() == child.head.tobytes() and
            parent.book.tobytes() == child.book.tobytes() and child.gain == parent.gain,
            "registered head edit")
    h, state = parent.run(events[:,:2])
    raw, back = payload(state, parent.predict(h)[0,-1].ravel())
    ha, sa = parent.run(events[:,2:], state)
    hb, sb = child.run(events[:,2:], back)
    hc, sc = child.run(events[:,2:])
    a, b, c = (model.predict(keys).reshape(2,28) for model, keys in
               ((parent,ha),(child,hb),(child,hc)))
    require(sa.tobytes() == sb.tobytes() and sb.tobytes() != sc.tobytes(), "keep vs reset")
    require(np.flatnonzero(np.any(a.view("u4") != b.view("u4"), axis=0)).tolist() == [8],
            "prediction isolation")
    require(abs(b[0]-c[0]).max()>1e-5, "lost temporal sensitivity")
    return {"expanded_sha256":manifest["sha256"], "f32_count":manifest["weights"],
            "pairs":state.size//2,"payload_bytes":len(raw),"header_bytes":329,
            "keep_bytes":329+len(raw),"reset_bytes":329,
            "python_state_payload_sha256":sha(raw),
            "python_first_post_boundary_pred":[float(y[0,8]) for y in (a,b,c)],
            "python_max_keep_reset_output_delta":float(abs(b[0]-c[0]).max()),
            **(expansion(parent) if size == "compact" else {})}


def patch():
    original = read(PARENT/"causal_execute.rs",
        "211739d9f5d40c63ce6aac4761f69c32c19982fc8d6f1abf9b3d63c4b4e60c80")
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        src = Path(tmp)/"codex-rs/hepta-neuron/src/causal_execute.rs"
        src.parent.mkdir(parents=True)
        src.write_bytes(original)
        env = {**os.environ, "GIT_CEILING_DIRECTORIES":str(HERE)}
        for extra in (["--check"], []):
            subprocess.run(["git","apply",*extra,str(HERE/"attach.patch")],
                           cwd=tmp, env=env, check=True, timeout=15)
        require(src.read_bytes() == original+b'\n#[path = "causal_handoff.rs"]\nmod handoff;\n',
                "unexpected patch")
        return sha(src.read_bytes())


def main():
    files = json.loads(read(STEM/"RELEASE.json",
        "29a266de424cbe9aee465b47fb329a4e65d176c6bacbdad5d783f313c6fc26d2"))["files"]
    read(STEM/"stem.py",files["stem.py"][1])
    spec = importlib.util.spec_from_file_location("frozen_stem",STEM/"stem.py")
    stem = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(stem)
    cases = json.loads(read(PARENT/"vectors.json",
        "9c67618506b9b3df65045571e8fb88343c91d0bcaee37852d11f17cb8c2e96fc"))
    events = np.asarray(cases["models"][0]["events"],np.float32)[None]/np.float32(Q)
    require(events.shape == (1,4,32) and abs(events).max() <= 1, "event ABI")
    out = {size:test(stem,size,events,files) for size in ("compact", "0.1B")}
    print(json.dumps(dict(scope="independent Python CPU and temporary test registration",
                          results=out, patched_parent_sha256=patch(), rust_executed_by_this_verifier=False,
                          files={f:sha((HERE/f).read_bytes()) for f in
                                 ("verify.py","compact.hex","causal_handoff.rs","attach.patch")},
                          authority="DENY_ALL", adopted_models=0), indent=2))


if __name__ == "__main__":
    main()
