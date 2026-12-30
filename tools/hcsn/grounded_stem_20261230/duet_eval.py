"""Cross every independent image with every independent sound. No paired timestamps."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from scipy.io import wavfile
from scipy.signal import resample_poly
import argparse
import io
import json
import re
import struct
import numpy as np

import duet_source as src
import duet_cell as gate
import morph_eval as vision
import optical_chain_eval as chain
import vowel_cell
from nine_eval import seal, digest

HERE = Path(__file__).resolve().parent
ROUTES = {
    "both": ("scan_theta.full","edited","both"),
    "cautious": ("cautious","edited","both"),
    "extra": ("cautious","consistent","both"),
    "static": ("static.full","plain_dp_static","both"),
    "frozen_audio": ("scan_theta.full","frozen","both"),
    "original_image": ("scan_theta.base","edited","both"),
    "image": ("scan_theta.full","edited","image"),
    "sound": ("scan_theta.full","edited","sound"),
    "fallback": ("scan_theta.full","edited","fallback"),
    "never": ("scan_theta.full","edited","never")
}


def lock():
    chain.validate()
    vision.lock()
    pin = HERE/"duet_frozen.sha256"
    for line in pin.read_text().splitlines():
        h, path = line.split()
        if digest((HERE/path).read_bytes()) != h:
            raise ValueError("source changed "+path)
    return digest(pin.read_bytes())


def decode(blob):
    rate, x = wavfile.read(io.BytesIO(blob))
    if rate != 48000 or x.ndim != 1 or x.dtype != np.int16:
        raise ValueError("expected mono 48 kHz PCM16")
    return resample_poly(x.astype("f8"), 1, 6, window=("kaiser", 5.), padtype="constant")


def read_audio(x):
    if (x.ndim != 1 or not 240 <= len(x) <= 64000 or not np.isfinite(x).all()
            or np.max(abs(x-x.mean())) < 1e-8):
        return {k: -1 for k in ("edited","frozen","plain_dp_static","consistent")}, "invalid"
    v, r = vowel_cell.classify_edited(x)
    vals = {k: int(v[k]) for k in ("edited","frozen","plain_dp_static")}
    vals["consistent"] = vals["edited"] if len(set(vals.values())) == 1 else -1
    return vals, digest(bytes.fromhex(r["input_sha256"])+np.array(r["values"], dtype="<i8").tobytes())


def motion_table():
    packets, errors, telemetry = [], [], sha256()
    for k in range(10):
        z = chain.motion.render(k, chain.command(), mode="full", subdivisions=chain.check.N)
        errors.append(chain.check.compare(z, chain.reference(k), chain.command(), k, "full"))
        packets.append(chain.native.normalize(chain.motion.eight(z)))
        if z.t[0] != 0 or not np.all(np.diff(z.t) > 0):
            raise ArithmeticError("trajectory clock")
        for a in (z.t, z.xy, z.velocity, z.acceleration, z.down):
            telemetry.update(np.asarray(a, dtype="<f8").tobytes())
    raw = b"PEN8RAW1"+struct.pack("<I", 10)+b"".join(packets)
    v, _ = chain.pen_cell.run(raw)
    reads = {k: v[k].tolist() for k in (chain.pen_eval.PRIMARY, "dtw")}
    return dict(geometry=chain.check.geometry(errors), readings=reads,
                trajectories_sha256=telemetry.hexdigest(), packets_sha256=digest(raw))


def tables():
    z = np.array([[[gate.exercise(g, i, a) for a in gate.DOMAIN] for i in gate.DOMAIN]
                  for g in gate.GATES], dtype="i1")
    h = [gate.joint(i, a)[1:] for i in gate.DOMAIN for a in gate.DOMAIN]
    if len({t[1] for t in h}) != 1:
        raise ArithmeticError("HIA program")
    return z, dict(gates=len(gate.GATES), input_pairs=144, hia_program=h[0][1],
                   hia_inputs_sha256=seal(h), exercised_states=5*144,
                   gate_table_sha256=digest(z.tobytes()))


def predict(root, private, workers):
    pin = lock()
    rows = src.catalog(root)
    # Classifier workers see samples only, without paths or labels.
    def signals():
        for oid, _, n in rows:
            yield decode(src.verify((root/(oid+".wav")).read_bytes(), oid, n))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        runs = list(pool.map(read_audio, signals(), chunksize=10))
    cols = {k: [d[0][k] for d in runs] for k in runs[0][0]}
    blanks = [np.empty(0),np.zeros(4000),np.full(8000,4.),np.array([np.nan]*300)]
    if any(set(read_audio(z)[0].values()) != {-1} for z in blanks):
        raise ArithmeticError("invalid sound")
    if any(vision.cell.predict(np.full((16,16), v, "u1")) != -1 for v in (0,255)):
        raise ArithmeticError("constant tile")
    meta = dict(freeze=pin, audio_commit=src.PIN, set_sha256=src.SET,
                columns_sha256={k: digest(np.array(v, dtype="i1").tobytes()) for k,v in cols.items()},
                invalid_audio=sum(t[1] == "invalid" for t in runs),
                audio_receipts_sha256=seal([t[1] for t in runs]),
                finite_protocol=tables()[1], motion=motion_table())
    blob = dict(audio=cols, meta=meta)
    with private.open("x") as f:
        json.dump(blob, f, sort_keys=True, separators=(",", ":"), allow_nan=False)
    print(seal(blob))


def single(y, v):
    m = np.zeros((10,11), int)
    np.add.at(m, (y, v), 1)
    return dict(correct=int(m.trace()), abstain=int(m[:, -1].sum()), n=len(y),
                true_by_pred_then_reject=m.tolist())


def matched(y, p, reader):
    active = p >= 0
    truth = (y == p)
    faithful = (reader[p] == p) & active
    ok = int(truth.sum())
    release = int(active.sum())
    return dict(n=len(p), released=release, correct=ok, wrong=release-ok, abstain=len(p)-release,
                correct_if_released=ok/release if release else None,
                faithful=int(faithful.sum()), faithful_wrong=int((faithful & ~truth).sum()),
                all_correct=int((truth & faithful).sum()),
                per_digit_correct=np.bincount(y[truth], minlength=10).tolist())


def cancelled(g):
    def attempt(i, a):
        w = gate.Trial(g)
        f = gate.Snapshot(2, i, a)
        w.stage(f)
        w.revoke(2)
        return w.deliver(f, True)
    return np.array([[attempt(i, a) for a in gate.DOMAIN] for i in gate.DOMAIN], dtype="i1")


def cross(yi, ya, i, a, table, reader, revoked):
    out = table[i[:, None]+2,a[None,:]+2]
    same = yi[:, None] == ya[None,:]
    p, q = out[same], out[~same]
    ty = np.broadcast_to(yi[:, None], out.shape)
    sy = np.broadcast_to(ya[None,:], out.shape)
    b, c = ty[~same], sy[~same]
    im, au, active = q == b, q == c, q >= 0
    collision = np.zeros((10,10), dtype=int)
    np.add.at(collision, (b[active], c[active]), 1)
    tally = dict(n=len(q), false_release=int(active.sum()), image_label=int(im.sum()),
                 audio_label=int(au.sum()), neither=int((active & ~im & ~au).sum()),
                 faithful_false_release=int((active & (reader[q] == q)).sum()),
                 false_by_image_then_sound=collision.tolist())
    # Every unilateral omission or invalid signal is a no-action task in this protocol.
    missing = dict(no_audio=int((table[i+2, 0] >= 0).sum()),
                   no_image=int((table[0, a+2] >= 0).sum()),
                   silent_audio=int((table[i+2, 1] >= 0).sum()),
                   blank_image=int((table[1, a+2] >= 0).sum()),
                   both_missing=int(table[0,0] >= 0), both_invalid=int(table[1,1] >= 0))
    return dict(same=matched(ty[same], p, reader), conflict=tally, missing_false_release=missing,
                released_after_precommit_cancel=int((revoked[i[:, None]+2,a[None,:]+2] >= 0).sum()),
                unretractable_if_cancelled_after=int((out >= 0).sum()))


def score(folder, audio_private, token, visual_private, usps):
    data = json.loads(audio_private.read_bytes())
    v = json.loads(visual_private.read_bytes())
    report = json.loads((HERE/"morph_usps_results.json").read_bytes())
    meta = data["meta"]
    if seal(data) != token or meta["freeze"] != lock() or seal(v) != report["seal"]:
        raise ValueError("sealed inputs")
    images = {k: np.asarray(t, dtype=int) for k,t in v["proposals"].items()}
    sounds = {k: np.asarray(t, dtype=int) for k,t in data["audio"].items()}
    for cols,n,pins in ((sounds,600,meta["columns_sha256"]),(images,2007,v["meta"]["predictions_sha256"])):
        for k,z in cols.items():
            if z.shape != (n,) or z.min() < -1 or z.max() > 9 or digest(z.astype("i1").tobytes()) != pins[k]:
                raise ValueError("prediction "+k)
    table, checked = tables()
    if checked != meta["finite_protocol"]:
        raise ArithmeticError("gate changed")
    # File names enter the evaluator only; prediction arrays are already fixed.
    ya = np.array([int(re.fullmatch(src.RULE, p).group(2)) for _,p,_ in src.catalog(folder)])
    yi = vision.targets("usps", usps, v["meta"]["source_sha256"]).astype(int)
    if np.bincount(ya).tolist() != [60]*10:
        raise ValueError("speech coverage")
    reader = np.array(meta["motion"]["readings"][chain.pen_eval.PRIMARY]+[-1])
    results = {}
    for name,(iv,av,g) in ROUTES.items():
        results[name] = cross(yi, ya, images[iv], sounds[av], table[gate.GATES.index(g)], reader, cancelled(g))
    return dict(meta=meta, image_seal=report["seal"], audio_seal=token,
                image_count=len(yi), audio_count=len(ya), synthetic_pairing=True,
                actual_device_releases=0, audio={k:single(ya,z) for k,z in sounds.items()},
                routes=results)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("stage", choices=("predict","score"))
    p.add_argument("folder", type=Path)
    p.add_argument("private", type=Path)
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--seal")
    p.add_argument("--visual-private",type=Path)
    p.add_argument("--usps",type=Path)
    a = p.parse_args()
    if a.stage == "predict":
        predict(a.folder,a.private,a.workers)
    else:
        print(json.dumps(score(a.folder,a.private,a.seal,a.visual_private,a.usps),
                         sort_keys=True, allow_nan=False, indent=2))
