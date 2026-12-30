"""HIA Q38 split/restore study using ten actual first-layer channels per stem.

The frozen trajectory is a stream of 128 consecutive image-half events. It
intentionally retains state between images. It is not a classification trial.
The CPU supplies drive, time, and frozen renewal coefficients. HIA executes the
state/carry transition. No model or label is fitted. No owner is activated.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

if __package__:
    from . import hia_q38 as h
else:
    import hia_q38 as h

Q, S = h.Q, h.S
PAIRS = [list(range(i, 20, 2))[::-1] for i in (0, 1)]  # b[i] and ready[i] differ by 10
CROSS = [list(range(10)), list(range(10, 20))]


def raw(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(x):
    return sha256(raw(x)).hexdigest()


def coefficient_stream(root, size):
    import numpy as np
    from sklearn.datasets import load_digits
    from tools.hcsn.renewal_organ_20261229 import forge, forward, ink
    folder = root / size
    manifest = json.loads((folder / "manifest.json").read_text())
    if manifest["preset"] != size or manifest["source"] != forge.pin():
        raise ValueError("model source mismatch")

    def tensor(name):
        path = folder / (name + ".npy")
        meta = manifest["tensors"][name]
        if forge.sha(path) != meta["sha256"]:
            raise ValueError("weight identity mismatch")
        a = np.load(path, mmap_mode="r", allow_pickle=False)
        if a.dtype != "<f4" or list(a.shape) != meta["shape"]:
            raise ValueError("weight layout mismatch")
        return a

    # FP32 stored weights, FP64 preactivations. No labels used for this test.
    images = load_digits().images[:64]
    events = ink.features(images).reshape(-1, 32).astype(np.float64)
    cfg = forge.program.config_for(size)
    ids = np.linspace(0, cfg.width-1, 10, dtype=int)
    latent = events @ tensor("input_projection.weight").T + tensor("input_projection.bias")
    x = latent / np.sqrt((latent**2).mean(axis=1, keepdims=True) + cfg.rms_eps)

    def projection(layer):
        return x @ tensor(layer+".weight")[ids].T + tensor(layer+".bias")[ids]

    db, g, rb, da, ra = forward.coefficients(projection("blocks.0.drive"),
                                            projection("blocks.0.time"), cfg)
    exact, rows = [], []
    for t in range(len(events)):
        frame = [(i, i+10, db[t, i], g[t, i], rb[t, i]) for i in range(10)]
        frame += [(i+10, i+10, da[t, i], 0., ra[t, i]) for i in range(10)]
        exact.append(frame)
        rows.append([[i, j, round(S*a), round(S*b), round(S*c)] for i,j,a,b,c in frame])
    binding = {"preset": size, "first_block_channel_indices": ids.tolist(),
               "manifest_sha256": forge.sha(folder / "manifest.json"),
               "coefficient_generator_sha256": forge.sha(Path(forward.__file__)),
               "source_images_u8_sha256": sha256(images.astype("u1").tobytes()).hexdigest(),
               "q38_rows_sha256": digest(rows)}
    return exact, rows, binding


def encode_words(words):
    """Fixed-length mixed-radix message. External schema fixes count and order."""
    if len(words) > 12:
        raise ValueError("message exceeds foreign input port")
    number = 0
    for v in words:
        if type(v) is not int or not 0 <= v <= Q:
            raise ValueError("Q24 domain")
        number = number * (Q+1) + v
    bits = ((Q+1)**len(words) - 1).bit_length()
    return number.to_bytes((bits+7)//8, "big")


def decode_words(packet, count):
    if type(count) is not int or not 0 <= count <= 12 or type(packet) is not bytes:
        raise ValueError("word count")
    bits = ((Q+1)**count - 1).bit_length()
    if len(packet) != (bits+7)//8:
        raise ValueError("message width")
    value = int.from_bytes(packet, "big")
    output = []
    for _ in range(count):
        value, word = divmod(value, Q+1)
        output.append(word)
    if value:
        raise ValueError("noncanonical code")
    return output[::-1]


def check_transport():
    cases = 0
    for count in range(13):
        for row in ([0]*count, [Q]*count, list(range(count)), [Q-i for i in range(count)]):
            if decode_words(encode_words(row), count) != row:
                raise AssertionError("transport round trip")
            cases += 1
    for bad in (b"", bytes(30), bytes(32), bytes([255])*31):
        try:
            decode_words(bad, 10)
        except ValueError:
            continue
        raise AssertionError("invalid message")
    return {"round_trip_cases": cases, "invalid_packets_rejected": 4,
            "ten_independent_words_minimum_fixed_bits": ((Q+1)**10-1).bit_length()}


def split_step(engine, old, residual, rows, parts, share=True):
    if sorted(i for part in parts for i in part) != list(range(20)):
        raise ValueError("partition is not an exact cover")
    state, carry, words, sent = [None]*20, [None]*20, 0, 0
    for part in parts:
        local = {global_id: n for n, global_id in enumerate(part)}
        remote = sorted({j for k in part for j in rows[k][:2]} - local.keys())
        if not part or len(remote) > 12:
            raise ValueError("partition capacity exceeded")
        # Explicit old-snapshot port. Read the parent only at the split instant
        # or via child coordinates reconstructed at the previous synchronous tick.
        indices = dict(local)
        indices.update({k: 20+i for i, k in enumerate(remote)})
        x = [old[k] for k in part] + [0]*(20-len(part))
        packet = encode_words([old[k] for k in remote]) if share else b""
        foreign = decode_words(packet, len(remote)) if share else [0]*len(remote)
        x.extend(foreign + [0]*(12-len(remote)))
        sent += len(packet)
        words += len(remote) if share else 0
        r = [residual[k] for k in part] + [0]*(20-len(part))
        coeff = [[indices[rows[k][0]], indices[rows[k][1]], *rows[k][2:]] for k in part]
        coeff.extend([[0]*5]*(20-len(part)))
        y, cr = engine.step(x, coeff, r)
        for n, k in enumerate(part):
            state[k], carry[k] = y[n], cr[n]
    return state, carry, words, sent


def replay(engine, snapshot, parts, *, share=True, retain=True):
    old, r = snapshot["state"], snapshot["carry"] if retain else [0]*20
    stream, exchanged, sent = [], 0, 0
    for rows in snapshot["tail"]:
        old, r, words, size = split_step(engine, old, r, rows, parts, share=share)
        stream.append([old, r])
        exchanged += words
        sent += size
    return stream, exchanged, sent


def cold(path, identity, native):
    data = path.read_bytes()
    if sha256(data).hexdigest() != identity:
        raise ValueError("checkpoint identity mismatch")
    snapshot = json.loads(data)
    engine = h.CarryNative() if native else h.CarryAssembly()
    stream, exchanged, sent = replay(engine, snapshot, PAIRS)
    return {"restored_trace_sha256": digest(stream), "calls": engine.calls,
            "backend": engine.backend, "foreign_words": exchanged, "payload_bytes": sent}


def run(root, size, native):
    exact, rows, binding = coefficient_stream(root, size)
    engine = h.CarryNative() if native else h.CarryAssembly()
    x, r = [Q//2]*20, [0]*20
    fp = [0.5]*20
    max_deviation = 0.0
    target = []
    for t, coeff in enumerate(rows):
        if t == 64:
            snapshot = {"binding": binding, "previous_events": t, "state": x, "carry": r,
                        "tail": rows[t:], "profile": "test-q38-20-v1"}
        ref = [divmod(a*x[i]+b*x[j]+c*Q+r[k], S) for k, (i,j,a,b,c) in enumerate(coeff)]
        x1, r1 = engine.step(list(x)+[0]*12, coeff, r)
        if list(zip(x1, r1)) != ref:
            raise AssertionError("HIA disagreement")
        fp = [a*fp[i]+b*fp[j]+c for i,j,a,b,c in exact[t]]
        x, r = list(x1), list(r1)
        max_deviation = max(max_deviation, max(abs(y/Q-f) for y,f in zip(x, fp)))
        if t >= 64:
            target.append([x, r])
    comparisons = {}
    for label, parts, share, retain in (
            ("keep_pairs", PAIRS, True, True), ("remote_ready", CROSS, True, True),
            ("drop_remote_ready", CROSS, False, True), ("reset_carry", PAIRS, True, False)):
        trace, words, sent = replay(engine, snapshot, parts, share=share, retain=retain)
        bad = [t+65 for t,(a,b) in enumerate(zip(target,trace,strict=True)) if a != b]
        errors = [[abs(a-b) for x1,x2 in zip(target,trace)
                   for a,b in zip(x1[k], x2[k])] for k in (0,1)]
        comparisons[label] = {"different_steps": len(bad),
            "first_difference_event_1based": bad[0] if bad else None,
            "different_q24_states": sum(e != 0 for e in errors[0]),
            "different_q38_carries": sum(e != 0 for e in errors[1]),
            "maximum_abs_q24_word_error": max(errors[0]), "remote_i64_words": words,
            "transport_payload_bytes": sent, "i64_payload_bytes": words*8,
            "trace_sha256": digest(trace)}
        if bool(bad) == (share and retain):
            raise AssertionError(f"unexpected split result: {label}")
    with TemporaryDirectory() as d:
        path = Path(d) / "split.json"
        path.write_bytes(raw(snapshot))
        cmd = [sys.executable, "-B", str(Path(__file__).resolve()), "--cold",
               str(path), digest(snapshot)]
        if native:
            cmd.append("--native")
        result = subprocess.run(cmd, check=True, text=True, capture_output=True)
        restored = json.loads(result.stdout)
    if restored["restored_trace_sha256"] != digest(target) or restored["backend"] != engine.backend:
        raise AssertionError("cold recovery mismatch")
    return {"source": binding, "backend": engine.backend, "calls": engine.calls,
            "events": len(rows), "split_after": 64,
            "minimum_foreign_coefficient_q38": min(row[3] for frame in rows[64:]
                                                    for row in frame[:10]), "tail_digest": digest(target),
            "max_abs_state_error_vs_fp64": max_deviation,
            "checkpoint_with_tail_sha256": digest(snapshot), "comparisons": comparisons,
            "cold_subprocess": restored}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--cold", nargs=2)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--sizes", nargs="+", default=["0.1B", "0.5B", "1B"],
                        choices=["0.1B", "0.5B", "1B"])
    args = parser.parse_args()
    if args.cold:
        print(json.dumps(cold(Path(args.cold[0]), args.cold[1], args.native)))
    else:
        if args.root is None:
            parser.error("--root required")
        out = {"schema": "hepta-research-hia-typed-shadow-probe.v1",
               "description": "10 selected channel pairs, first layer only, no classification",
               "transport_checks": check_transport(),
               "elf_sha256": h.ELF if args.native else None, "assembly_sha256": h.ASSEMBLY,
               "results": [run(args.root, name, args.native) for name in args.sizes]}
        print(json.dumps(out, indent=2))
