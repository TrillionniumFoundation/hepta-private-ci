"""Exact price thresholds, a finite-rate channel, and a held-out speech experiment."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import sys
import zipfile
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.optimize import brentq
from scipy.special import expit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "hcsn_stopped_voltage_20261201" / "deep-native-direct"))
from native_contract import Parameters, RolloverCell

RANGE = 0.65
ARCHIVE_HASH = "e5e4490ac4f18f12bff838ac9272367d192744c549dc0b69a55b6d5c640ab25f"
CELL = RolloverCell()
ARMS = ("margin", "wall", "equity", "credit", "split", "shared")


def price(name, x):
    if name == "equity":
        return CELL.equity(x)
    if name == "credit":
        return CELL.amortized + CELL.terminal - CELL.bond(x)
    if name == "wall":
        return CELL.boundary * math.exp(-x)
    raise ValueError(name)


@lru_cache(maxsize=None)
def cuts(name, bits):
    """Quantize continuous values in 2**bits uniform cells; invert exact thresholds."""
    n = 2**bits
    if name == "shared" or name == "margin":
        return np.linspace(0, RANGE, n+1)
    if name == "split":
        assert bits % 2 == 0
        return np.unique(np.r_[cuts("equity", bits//2), cuts("credit", bits//2)])
    if name not in ("equity", "credit", "wall"):
        raise ValueError(name)
    p0, p1 = price(name, 0), price(name, RANGE)
    levels = np.linspace(p0, p1, n+1)[1:-1]
    roots = [brentq(lambda x: price(name, x)-v, 0, RANGE, xtol=1e-13) for v in levels]
    return np.r_[0, roots, RANGE]


@lru_cache(maxsize=None)
def price_codebook(bits):
    a = cuts("margin", bits)
    mids = (a[:-1] + a[1:]) / 2
    return np.array([[price("equity", x), price("credit", x)] for x in mids])


def receive(x, name, bits):
    if np.any((x < 0) | (x > RANGE)):
        raise ValueError("outside calibrated domain")
    edges = cuts(name, bits)
    idx = np.searchsorted(edges[1:-1], x, side="right")
    if name == "shared":
        # Receiver reconstructs the two native prices from the transmitted integer.
        # Decode their margin for the common downstream timing and recognition tests.
        book = price_codebook(bits)
        pairs = book[idx]
        recovered = np.searchsorted(book[:, 0], pairs[..., 0])
        if not np.array_equal(book[recovered, 1], pairs[..., 1]):
            raise ValueError("Pair does not belong to the native codebook")
        idx = recovered
    return (edges[idx]+edges[idx+1])/2


def parse(archive, split):
    blocks = archive.read("ae."+split).decode().strip().splitlines()
    chunks, current = [], []
    for line in blocks + [""]:
        if line.strip():
            current.append(line)
        elif current:
            chunks.append(np.loadtxt(io.StringIO("\n".join(current)), ndmin=2))
            current = []
    counts = np.loadtxt(io.BytesIO(archive.read("size_ae."+split)), dtype=int)
    return chunks, np.repeat(np.arange(len(counts)), counts)


def read_data(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != ARCHIVE_HASH:
        raise ValueError("Archive SHA-256 mismatch")
    with zipfile.ZipFile(path) as f:
        train, labels = parse(f, "train")
        test, targets = parse(f, "test")
    assert (len(train), len(test)) == (len(labels), len(targets)) == (270, 370)
    assert all(x.shape[1] == 12 for x in train + test)
    v = np.concatenate(train)
    mean, scale = v.mean(0), v.std(0)
    return ([RANGE*expit((a-mean)/scale) for a in train], labels,
            [RANGE*expit((a-mean)/scale) for a in test], targets)


def features(seq):
    return np.stack([np.concatenate([block.mean(0) for block in np.array_split(x, 3)]
                                    + [x.std(0)]) for x in seq])


def classifier(train, labels):
    h = features(train)
    mean, scale = h.mean(0), h.std(0)
    x = (h-mean)/scale
    y = np.eye(9)[labels]
    weights = np.linalg.solve(x.T @ x + np.eye(x.shape[1]), x.T @ (y-y.mean(0)))
    return lambda seq: (((features(seq)-mean)/scale) @ weights+y.mean(0)).argmax(axis=1)


def events(wave):
    """Exact first and repeated events under piecewise-constant drive, threshold 0.5."""
    counts = np.zeros(wave.shape[1], dtype=int)
    first = np.full(wave.shape[1], np.inf)
    voltage = np.zeros(wave.shape[1])
    for frame, x in enumerate(wave):
        drive = 1-x/RANGE
        hit_time = np.full_like(drive, np.inf)
        above = drive > 0.5
        hit_time[above] = np.log((drive[above]-voltage[above])/(drive[above]-0.5))
        hit = hit_time <= 1
        period = np.full_like(drive, np.inf)
        period[hit] = np.log(drive[hit]/(drive[hit]-0.5))
        periods = np.zeros_like(counts)
        periods[hit] = np.floor((1-hit_time[hit])/period[hit]).astype(int)
        counts[hit] += 1 + periods[hit]
        first[hit] = np.minimum(first[hit], frame+hit_time[hit])
        voltage = drive+(voltage-drive)*np.exp(-1.)
        residual = 1-hit_time[hit]-periods[hit]*period[hit]
        voltage[hit] = -drive[hit]*np.expm1(-residual)
    return counts, first


def all_events(seq):
    pairs = [events(x) for x in seq]
    return tuple(np.stack(v) for v in zip(*pairs))


def event_summary(ref, measured):
    truth, t = ref
    counts, t2 = measured
    both = np.isfinite(t) & np.isfinite(t2)
    errors = np.abs(t[both]-t2[both])
    absent = np.isinf(t) & np.isinf(t2)
    return {
        "channels": t.size, "reference_events": int(truth.sum()), "events": int(counts.sum()),
        "both_absent": int(absent.sum()), "both_present": int(both.sum()),
        "one_absent": int((~(absent | both)).sum()), "both_present_within_0.1": int((errors <= .1).sum()),
        "event_first_within_0.1_given_either": float((errors<=.1).sum() / (~absent).sum()),
        "count_mae_per_channel": float(np.mean(np.abs(counts-truth))),
    }


def partition_summary():
    out = {}
    for bits in (2,4,6,8,10,12):
        out[bits] = {}
        for name in ARMS:
            d = np.diff(cuts(name, bits))
            assert np.all(d > 0)
            out[bits][name] = {"levels": len(d), "first_width": d[0], "max_radius": d.max()/2}
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    train, labels, test, target = read_data(args.archive)
    p = CELL.params
    scale_check = []
    for x in np.linspace(0, RANGE, 9):
        k = math.exp(-x)
        scaled = RolloverCell(Parameters(**(vars(p) | {"annual_coupon": k*p.annual_coupon,
                                                       "aggregate_face": k*p.aggregate_face})))
        scale_check.append(abs(scaled.boundary-price("wall", x)))
    assert max(scale_check) < 1e-10
    grid = np.linspace(0, RANGE, 2001)
    for name, sign in (("equity",1),("credit",-1),("wall",-1)):
        assert np.min(sign*np.diff([price(name,x) for x in grid])) > 0
    predict = classifier(train, labels)
    pred_ref = predict(test)
    reference = all_events(test)
    flat = np.concatenate(test)
    bottom = flat < np.quantile(np.concatenate(train), .1)
    result = dict(archive=ARCHIVE_HASH, boundary=CELL.boundary, scale_check=max(scale_check),
                  partition=partition_summary(), test_utterances=len(target), test_frames=len(flat),
                  reference_correct=int((pred_ref==target).sum()), reference_events=event_summary(reference,reference),
                  truth=target.tolist(), full_predictions=pred_ref.tolist(), application={})
    for bits in (2,4,8):
        result["application"][bits] = {}
        for name in ARMS:
            observed = [receive(x,name,bits) for x in test]
            pred = predict(observed)
            errors = np.abs(np.concatenate(observed)-flat)
            result["application"][bits][name] = {
                "correct": int((pred==target).sum()), "predictions": pred.tolist(),
                "agreement": float(np.mean(pred==pred_ref)), "margin_mae": float(errors.mean()),
                "bottom_decile_mae": float(errors[bottom].mean()),
                "spikes": event_summary(reference,all_events(observed))}
    args.result.write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
