"""Exact recomputation over Q32 valuations of the sealed RGB float32 arrays."""
import hashlib
import io
import json
import math
import os
from pathlib import Path
import stat
import zipfile

import numpy as np

SEAL = "9212b9215ce65016365d8fdfc200411cd7f3639af1756bfb9369ba485efbb049"
RESULT = "9f7b01c9b49c88c59d7ff9727d4bfe750462eb2beecb41791b37ccbc2a3e83ec"
ARCHIVE = "411fb60aefa6047801adea783b5a24bdb56980abf57eb8b4e32898b04c2e1cdb"
SIZES = ("0.1B", "0.5B", "1B")
BASE = ("persist", "mean", "last", "smooth", "original")
TAGS = (*BASE, *SIZES, "zero", *(x+"_swap" for x in SIZES))
Q, C, N = 1 << 32, 32*32*3, 34
P = N*4*C


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path, cap):
    p = Path(path).absolute()
    fd = os.open(os.sep, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in p.parts[1:-1]:
            check(part not in ("", ".", ".."), "component")
            sub = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = sub
        h = os.open(p.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    finally:
        os.close(fd)
    with os.fdopen(h, "rb") as f:
        st = os.fstat(h)
        check(stat.S_ISREG(st.st_mode) and 0 < st.st_size <= cap, "file size")
        b = f.read(cap+1)
        check(len(b) == st.st_size, "file changed")
        return b


def arrays(folder):
    raw = read(folder/"ISSUED.json", 20000)
    check(sha(raw) == SEAL, "prediction commitment")
    seal = json.loads(raw)
    check(seal["archive"] == ARCHIVE and set(seal["catalog"]) == set(TAGS), "catalog")
    values = {}
    for name in TAGS:
        blob = read(folder/(name+".npy"), P*4+128)
        check(len(blob) == P*4+128 and sha(blob[128:]) == seal["catalog"][name], "payload")
        handle = io.BytesIO(blob)
        data = np.load(handle, allow_pickle=False)
        check(handle.tell() == len(blob) and data.dtype.str == "<f4"
              and data.shape == (34, 4, 32, 32, 3) and data.flags.c_contiguous
              and sha(data.tobytes()) == seal["catalog"][name], "array")
        check(np.isfinite(data).all() and 0 <= data.min() <= data.max() <= 1, "RGB range")
        values[name] = data
    check(len(set(seal["catalog"].values())) == 11 and
          seal["catalog"]["zero"] == seal["catalog"]["persist"], "identical controls")
    return seal, values


def frames(path):
    blob = read(path, 528164)
    check(sha(blob) == ARCHIVE, "archive")
    data = {}
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        check(len(z.namelist()) == 6 and z.testzip() is None, "members")
        m = json.loads(z.read("manifest.json"))
        for split in ("train", "test"):
            part = m["splits"][split]
            labels = part["captures"]
            name = split+".rgb8"
            rgb = z.read(name)
            check(sha(rgb) == part["files"][name]["sha256"] and
                  len(rgb) == len(labels)*24*C and len(part["records"]) == len(labels)*24,
                  "split payload")
            for i, info in enumerate(part["records"]):
                check(info["capture"] == labels[i//24] and info["frame_index"] == i%24 and
                      info["decoded_rgb8_sha256"] == sha(rgb[i*C:(i+1)*C]), "capture order")
            lut = (np.arange(256, dtype=np.float64)/255).astype("<f4")
            data[split] = lut[np.frombuffer(rgb, "u1")].reshape(len(labels), 24, 32, 32, 3)
        check(m["splits"]["test"]["captures"] == ["camel", "goat"] and
              not set(m["splits"]["test"]["captures"]) & set(m["splits"]["train"]["captures"]),
              "disjoint split")
    return data


def lift(a):
    b = a.astype(np.float64)*Q
    int64 = b.astype(np.int64)
    check(np.array_equal(b, int64), "not exactly representable in Q32")
    return int64.reshape(N, 4, C)


def measure(predicted, truth):
    # Convert each channel to a Python int before the first multiply or accumulation.
    pred = lift(predicted)
    err = pred-truth
    windows, horizons = [], [0]*4
    absolute = shared = delta = temporal = target_temporal = 0
    for e, x, t in zip(err, pred, truth, strict=True):
        sq = []
        for i, vec in enumerate(e.tolist()):
            s = sum(v*v for v in vec)
            sq.append(s)
            horizons[i] += s
            absolute += sum(map(abs, vec))
        windows.append(sum(sq))
        shared += sum(v*v for v in e.sum(axis=0).tolist())
        delta += sum(v*v for v in (e[1:]-e[:-1]).ravel().tolist())
        temporal += sum(map(abs, (x[1:]-x[:-1]).ravel().tolist()))
        target_temporal += sum(map(abs, (t[1:]-t[:-1]).ravel().tolist()))
    caps = [sum(windows[:17]), sum(windows[17:])]
    total = sum(caps)
    check(sum(horizons) == total and 0 <= shared <= 4*total, "orthogonality")
    n2 = P*Q**2
    mse = total/n2
    a, b = sorted(windows)[29:31]   # linear quantile at rank 29.7
    scores = dict(mse=mse, mae=absolute/(P*Q), psnr=-10*math.log10(max(mse, 1e-30)),
                  by_capture=[v*2/n2 for v in caps], by_horizon=[v*4/n2 for v in horizons],
                  windows=[v*N/n2 for v in windows], p90=(3*a+7*b)*N/(10*n2),
                  shared_bias=shared/(4*n2), difference_mse=delta/(3*N*C*Q**2),
                  predicted_delta=temporal/(3*N*C*Q), true_delta=target_temporal/(3*N*C*Q))
    exact = dict(total=total, windows=windows, caps=caps, horizons=horizons, shared=shared)
    return scores, exact


def pair(x, y):
    n, d = x["total"], y["total"]
    count = lambda key: sum(u < v for u, v in zip(x[key], y[key], strict=True))
    cc = sum(u <= v for u, v in zip(x["caps"], y["caps"], strict=True))
    h, w = count("horizons"), count("windows")
    return dict(relative_gain=(d-n)/d, horizons=h, wins=w, nonworse_captures=cc,
                passed=(100*n <= 99*d and cc == 2 and h >= 3 and w >= 18))


def decisions(values):
    out = {}
    for i, name in enumerate(SIZES):
        compare = {k: pair(values[name], values[k]) for k in BASE+SIZES[:i]}
        sensitive = all(values[name]["total"] < values[k]["total"] for k in ("zero", name+"_swap"))
        scale = all(compare[k]["passed"] for k in SIZES[:i]) if i else None
        out[name] = dict(compares=compare, placement=sensitive,
                         passed=sensitive and all(compare[k]["passed"] for k in BASE), scaling=scale)
    return out


def compare(x, y, gaps, key=""):
    if isinstance(x, dict):
        check(set(x) == set(y), "fields")
        for k, v in x.items():
            compare(v, y[k], gaps, k)
    elif isinstance(x, list):
        for a, b in zip(x, y, strict=True):
            compare(a, b, gaps, key)
    elif isinstance(x, float):
        check(type(y) in (float, int) and math.isfinite(y), "nonfinite scalar")
        diff = abs(x-y)
        tol = 1e-12 if key == "psnr" else 1e-14
        check(diff <= tol, "score mismatch")
        gaps.setdefault(key, []).append(diff)
    else:
        check(type(y) == type(x) and x == y, "identity, count or gate mismatch")
        gaps.setdefault("exact", []).append(0)


def diagnostics(rows):
    out = {}
    for i, tag in enumerate(SIZES):
        x = rows[tag]
        out[tag] = {}
        for alt in BASE + SIZES[:i] + (tag+"_swap",):
            y = rows[alt]
            wins = [u < v for u, v in zip(x["windows"], y["windows"], strict=True)]
            n, d = x["total"], y["total"]
            level = (x["shared"]-y["shared"])/(4*P*Q**2)
            out[tag][alt] = dict(
                gain_per_capture=[(t-r)/t for r, t in zip(x["caps"], y["caps"], strict=True)],
                gain_per_horizon=[(t-r)/t for r, t in zip(x["horizons"], y["horizons"], strict=True)],
                wins_per_capture=[sum(wins[:17]), sum(wins[17:])],
                shared_bias_difference=level, centered_mse_difference=(n-d)/(P*Q**2)-level,
                remaining_mse_to_one_percent=(100*n-99*d)/(100*P*Q**2))
            if alt == tag+"_swap":
                donor = {}
                for key, ix in (("same_capture", [j for j in range(34) if j%17]),
                                ("cross_capture", [0, 17])):
                    raw = sum(x["windows"][j] for j in ix)
                    baseline = sum(y["windows"][j] for j in ix)
                    donor[key] = dict(count=len(ix), wins=sum(wins[j] for j in ix),
                                      relative_gain=(baseline-raw)/baseline)
                out[tag][alt]["donor_groups"] = donor
    return out


def verify(folder, data, predictions):
    future = np.stack([clip[i:i+4] for clip in data["test"] for i in range(4, 21)])
    truth = lift(future)
    scores, exact = {}, {}
    for tag, prediction in predictions.items():
        scores[tag], exact[tag] = measure(prediction, truth)
    gates = decisions(exact)
    obj = dict(channels=P, windows=N, seal=SEAL, scores=scores, decisions=gates)
    ref = read(folder/"RESULT.json", 30000)
    check(sha(ref) == RESULT, "original report")
    gaps = {}
    compare(obj, json.loads(ref), gaps)
    audit_gap = {k: dict(n=len(g), max_abs=max(g)) for k, g in gaps.items()}
    for tag in TAGS:
        scores[tag].pop("windows")
        scores[tag]["q32_sse"] = str(exact[tag]["total"])
        scores[tag]["windows_sha256"] = sha(json.dumps(exact[tag]["windows"],
                                                       separators=(",", ":")).encode("ascii"))
    return dict(prediction_seal=SEAL, source_result=RESULT, scores=scores, gates=gates,
                arithmetic_gap=audit_gap, contrasts=diagnostics(exact))
