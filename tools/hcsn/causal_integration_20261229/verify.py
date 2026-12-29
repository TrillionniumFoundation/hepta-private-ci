"""Rebuild 16 signed-Q24 Cell test records from frozen CPU/HIA packets. Standard library only."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess

HERE = Path(__file__).resolve().parent
HOST = HERE.with_name("causal_host_20261229")
PIN = "522a5b3b308943894ccf5112e01e1f3364959dc61dbfe31f36b250f6b0472847"
Q = 1 << 24
SIZES = ("compact", "0.1B", "0.5B", "1B")


def check(value, message):
    if not value:
        raise ValueError(message)


def h(data):
    return hashlib.sha256(data).digest()


def u(n):
    return struct.pack(">Q", n)


def ident(s):
    b = s.encode("ascii")
    return struct.pack(">I", len(b)) + b


def vec(v):
    return u(len(v)) + struct.pack(f">{len(v)}q", *v)


def outputs(manifest, weights, encoder, head, drive, prediction):
    # Fixed host test-support identities and synthetic costs. Two *distinct*
    # domains used before and after InferenceControlModelPort::execute.
    model = ident("hcsn:projection")
    tok, pre, quant, runtime, device = (h(t) for t in
        (b"tokenizer", b"preprocessor", b"quantization", b"runtime", b"device"))
    common = model + manifest + weights + tok + pre
    ffi_runtime = h(b"hepta.inference.neuron-runtime-tuple.v1" +
                    common + quant + runtime + device)
    channels = vec(drive) + vec(prediction)
    feature = h(b"hepta.inference.neuron-feature-output.v1" + ffi_runtime +
                encoder + head + channels + u(4096) + u(4096) + u(3) + u(20) + b"\0")
    host_runtime = h(b"hepta.neuron.local-model-runtime-receipt.v1" + common +
                     ident("quantization:" + quant.hex()) + quant +
                     ident("runtime:" + runtime.hex()) + runtime + device + u(20) + u(4096))
    model_out = h(b"hepta.neuron.model-output.q24.v1" + host_runtime + channels)
    return feature.hex(), model_out.hex()


def project(raw, ref, release):
    check(len(raw) == ref["bytes"] and h(raw).hex() == ref["sha256"], "unregistered packet")
    width = ref["width"]
    check(raw[:16] == b"HCSNCH01" + u(width) and raw[16:48] == release, "header")
    encoder = h(raw[:80])
    check(encoder.hex() == ref["encoder"], "encoder")
    weights = [raw[48:80], raw[80:112]]
    at = 112 + 224 * (width + 1)
    prior = [0] * 8
    frames = []
    for t in range(4):
        start = at + 4 * (width + 32)
        scores = list(struct.unpack_from(">28q", raw, start))
        check(scores[8:12] == ref["predictions"][t]["logits"], "PRED channel")
        check(all(-8*Q <= w <= 8*Q for w in scores + prior), "Q24 bound")
        # Bind the projection to all seven per-generation head identities in
        # physical order. Skip the action digest after each 32-byte head.
        pos = start + 224 + 64
        heads = b"".join(raw[pos+64*j:pos+64*j+32] for j in range(7))
        head = h(b"hcsn.physical-to-cell.v1" + heads)
        if t % 2:
            check(head.hex() == frames[-1]["head"], "generation head")
        feature, model = outputs(release, weights[t//2], encoder, head, scores[:8], prior)
        frames.append(dict(scores=scores, head=head.hex(), feature=feature, model=model))
        prior = [2*x-Q for x in scores[8:12]] + scores[4:8]
        at = pos + 7 * 64
    check(at == len(raw) and frames[1]["head"] != frames[2]["head"], "framing")
    return dict(pin=ref["sha256"], manifest=release.hex(), encoder=encoder.hex(),
                weights=[w.hex() for w in weights], frames=frames)


def check_host(root, pins):
    checked = 0
    for group in ("source", "boundary", "review"):
        for path, expected in pins[group].items():
            data = (root / path).read_bytes()
            digest = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
            check(digest == expected, f"host mismatch {path}")
            checked += 1
    # Test registration only. No host checkout file is changed and no build runs.
    subprocess.run(["git", "apply", "--check", str(HERE/"register.patch")],
                   cwd=root, check=True, timeout=15)
    return checked


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("packets", type=Path)
    ap.add_argument("--host", type=Path, help="Optional pristine source checkout")
    ap.add_argument("--report", type=Path, help="Optional fresh output of causal_host/prepare.py")
    ap.add_argument("--emit", type=Path, help="Write a new independent fixture file")
    args = ap.parse_args()
    frozen = (HOST / "RESULT.json").read_bytes()
    check(h(frozen).hex() == PIN, "host reference")
    known = json.loads(frozen)
    for name, digest in known["files"].items():
        check(h((HOST / name).read_bytes()).hex() == digest, name)
    if args.report:
        fresh = json.loads(args.report.read_bytes())
        for key in ("release", "authority", "host_actions", "calls", "steps",
                    "program_sha256", "files", "packet_checks"):
            check(fresh[key] == known[key], f"fresh mismatch {key}")
    source = (HERE / "SOURCE.json").read_bytes()
    check(h(source).hex() == "a4a38d83aafc0e64ba5a00a0305366ac23c6a41939e3d5d3b15e35905c02e041",
          "source identity")
    pins = json.loads(source)
    n = check_host(args.host, pins) if args.host else 0
    registered = []
    release = bytes.fromhex(known["release"])
    for size in SIZES:
        data = (args.packets / f"{size}.hch").read_bytes()
        ref = known["packet_checks"][size]
        registered.append(project(data, ref, release))
        for bad in (data[:-1], data + b"!", data[:-1] + bytes([data[-1] ^ 1])):
            try:
                project(bad, ref, release)
            except ValueError:
                continue
            raise AssertionError("accepted changed packet")
    raw = (json.dumps(registered, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")
    if args.emit:
        with args.emit.open("xb") as out:
            out.write(raw)
    else:
        check(raw == (HERE / "readouts.json").read_bytes(), "test fixture")
        check(h(raw).hex() in (HERE / "causal_registered.rs").read_text(encoding="utf8"),
              "embedded Rust pin")
    print(json.dumps(dict(
        host_reference_sha256=PIN, fixture_sha256=h(raw).hex(), fixture_bytes=len(raw),
        source_sha256=h((HERE / "SOURCE.json").read_bytes()).hex(),
        packages={sz:r["pin"] for sz,r in zip(SIZES,registered)}, physical_scores=16*28,
        frames=16, projected_width=8, expected_feature_output_digests=16,
        expected_model_output_digests=16, rejected_unregistered_packages=12,
        upstream_rerun_matched=bool(args.report), checkout_files_reverified=n,
        registration_patch_dry_run=bool(args.host),
        files_sha256={name: h((HERE / name).read_bytes()).hex() for name in
                      ("verify.py", "register.patch", "causal_registered.rs")},
        rust_compiled=False, rust_test_run=False, actual_rust_receipts=0,
        provider_invocations=0, authority="DENY_ALL"), indent=2))


if __name__ == "__main__":
    main()
