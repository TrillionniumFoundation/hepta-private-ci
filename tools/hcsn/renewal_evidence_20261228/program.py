"""Analytic two-timescale weight program, CPU only. No examples or fitting."""
import argparse
from dataclasses import asdict, replace
from hashlib import sha256
import json
import math
from pathlib import Path
from time import perf_counter

import numpy as np

from ..direct_stem_20261227.program import DirectProgram, PRESETS
from ..foundation_20261227.artifacts import write_checkpoint

SCHEMA = "hepta.hcsn.evidence.renewal.v1"
FAST, SLOW = .91, .135
AMPLITUDE = .4
# Exact physical-boundary contrast for opposite drives, times the gate 1/2.
# 3 * (b_infinity(+0.4) - b_infinity(-0.4)) under the pinned channel law.
CONTRAST = .7285917876150405


def encode(outcome, observed, fee, eligible):
    """Each feature and its complementary amplitude have unit squared norm."""
    raw = [np.asarray(a, dtype=np.float32) for a in (outcome, observed, fee, eligible)]
    x, mask, cost, allow = raw
    if x.ndim != 3 or x.shape[-1] != 4 or any(a.shape != x.shape for a in raw):
        raise ValueError("expected four [batch,time,4] arrays")
    if not (np.isin(x, [-1, 0, 1]).all() and np.array_equal(abs(x), mask)
            and np.isin(allow, [0, 1]).all() and ((cost >= 0) & (cost <= 1)).all()):
        raise ValueError("invalid evidence, presence, fee or eligibility")
    z = np.concatenate(raw, axis=-1)
    return np.concatenate([z, np.sqrt(1 - z*z)], axis=-1)


def roles(c, name, fast=.5, fee=1.):
    """Coefficients for signed observations, costs, permissions and mapped traces."""
    if not 0 <= fast <= 1 or not 0 <= fee <= 2:
        raise ValueError("outside policy profile")
    s = math.sqrt(c.shape[0]) / 8
    obs, cost, ok, quick, long = (c[:, k:k+4].T / s for k in (0, 8, 12, 32, 36))
    forecast = .5 * (fast * quick + (1-fast) * long)
    value = forecast - fee * cost
    w, b = {
        "PERC": (obs, 0.), "MEM": (long, 0.),
        "PRED": (forecast, .5), "CTRL": (value, .5),
        "VERIFY": (ok, -.5), "ACT": (value + 4 * ok, -3.5),
        "LEARN": (quick-long, 0.)
    }[name]
    return w.astype("<f4"), np.full(4, b, dtype="<f4")


class EvidenceProgram(DirectProgram):
    def __init__(self, preset):
        super().__init__(preset)
        self.specs = [replace(t, assignment="evidence_renewal_v1") for t in self.specs]
        self.d = d = self.config.width
        self.scale = math.sqrt(d) / 8
        self.groups = np.arange(d) % 16
        self.sign = 1 - 2 * (self.groups % 2)
        self.band = self.groups // 2
        self.lane = self.band % 4
        dt = np.where(self.band < 4, FAST, SLOW)
        self.clock = np.log((dt - self.config.dt_min)/(self.config.dt_max-dt))

    def fill(self, spec, offset, count):
        if spec not in self.specs or min(offset, count) < 0 or offset + count > spec.numel:
            raise ValueError("bad slice")
        name = spec.name
        if name.startswith("input_projection."):
            return super().fill(spec, offset, count)
        if name.startswith("heads."):
            _, role, kind = name.split(".")
            return roles(self.basis, role)[int(kind == "bias")].ravel()[offset:offset+count]
        _, _, site, kind = name.split(".")
        d = self.d
        if kind == "bias":
            a = self.clock-4 if site == "time" else np.zeros(d)
            return a[offset:offset+count].astype("<f4")
        # Keep a full-rank context term. The analytic part alone is low rank.
        base = super().fill(spec, offset, count)
        ii = np.arange(offset, offset+count)
        row, col = ii // d, ii % d
        c = self.basis
        if site == "drive":
            value = .08 * base + (AMPLITUDE * self.sign[row] *
                                   c[col, self.lane[row]] * 4/math.sqrt(d))
        elif site == "time":
            value = .16 * base + 4 * c[col, 4+self.lane[row]] * 4/math.sqrt(d)
        elif site == "gate":
            value = .2 * base
        else:
            # Average the +/- populations and the layers, undoing residual scale.
            factor = self.scale / (math.sqrt(self.config.layers)*(d//16)*CONTRAST)
            value = base + factor * c[row, 32+self.band[col]] * self.sign[col]
        return value.astype("<f4")

    def metadata(self):
        return dict(schema=SCHEMA, preset=self.preset, config=asdict(self.config),
                    source_hashes={str(p.parent.name + "/" + p.name):sha256(p.read_bytes()).hexdigest()
                                   for p in (Path(__file__), Path(__file__).parents[1] /
                                             "direct_stem_20261227/program.py")},
                    times=[FAST, SLOW], amplitude=AMPLITUDE, contrast=CONTRAST,
                    construction="analytic F32; CPU; no labels, forward, fitting, RNG or GPU",
                    meaning="4 aligned binary event streams. Scores are advisory only.")


def build(preset, path):
    start = perf_counter()
    p = EvidenceProgram(preset)
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    m = write_checkpoint(path, p.specs, p.fill, metadata=p.metadata(), max_chunk_bytes=8<<20)
    return dict(preset=preset, counts=m["counts"], seconds=perf_counter()-start,
                manifest_sha256=sha256((path/"manifest.json").read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("sizes", choices=tuple(PRESETS), nargs="+")
    args = parser.parse_args()
    for size in args.sizes:
        print(json.dumps(build(size, args.root/size)), flush=True)
