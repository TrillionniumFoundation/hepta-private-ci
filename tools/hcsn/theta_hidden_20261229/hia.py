"""Only the two pinned HIA programs run natively. No training labels beyond the feed."""
import ctypes as ct
from fractions import Fraction
import json
import os
from pathlib import Path
import struct
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from issuer import N, Q, S, canonical, digest, dot, feature, geometry, need, prior_row, save, test_dates

WRITER = "tools/hcsn/analytic_q42_20261229/edit.hepta"
READER = "tools/hcsn/signed_q48_20261229/mix.hepta"
WRITER_SHA = "e814c3d5e288353ad0d92e8662b615b95643be33defc04fc2568274471d828bd"
READER_SHA = "6ce38bd45a1d72f76b5f9abc9dd2a52a9b6c8a66068c03afa3c921a6ddea3e74"
BIAS, OFFSET, BASE = 1 << 42, 1 << 64, 1 << 24


def pack(row):
    need(len(row) == N and all(type(v) is int and 0 < v <= Q for v in row)
         and sum(row) == Q, "mass")
    return struct.pack("<151Q", *row)


def steps(a, b):
    maximum = max(abs(y-x) for x, y in zip(a, b, strict=True))
    n = max(1, (maximum + BIAS - 3) // (BIAS - 2))
    for k in range(1, n+1):
        total, prev, row = 0, 0, []
        for x, y in zip(a, b):
            total += (n-k) * x + k * y
            now = round(Fraction(total, n))
            row.append(now-prev)
            prev = now
        yield row


class Kernel:
    def __init__(self, folder, source):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        self.summary = {}
        self.writes = self.reads = 0
        self.serial = []
        for key, path, expected, args in (
            ("writer", WRITER, WRITER_SHA, {}),
            ("reader", READER, READER_SHA, {"foreign_buffer_exports": (("signed_mix", 2416),)}),
        ):
            raw = (source / path).read_bytes()
            need(digest(raw) == expected, key + " source")
            dest = Path(folder) / (key + ".so")
            item = build_core(assemble_program(raw), dest, backend="native", kind="shared", **args)
            need(item["ok"] and digest(dest.read_bytes()) == item["artifact_sha256"], key + " bytes")
            self.summary[key] = {k: item[k] for k in ("artifact_sha256", "artifact_bytes",
                                "implementation_sha256", "machine_text_bytes", "core_sha256")}
            self.summary[key]["assembly_sha256"] = expected
            handle = ct.CDLL(str(dest.resolve()))
            self.serial.append(handle)
        self.write = self.serial[0].edit_mass
        self.write.argtypes = (ct.c_uint64, ct.c_uint64)
        self.write.restype = ct.c_uint64
        self.read = self.serial[1].signed_mix
        self.read.argtypes = (ct.c_void_p, ct.c_uint64) * 3
        self.read.restype = ct.c_uint64

    def transition(self, source, target):
        original = pack(source)
        pack(target)
        q = list(source)
        movements = []
        for destination in steps(source, target):
            pack(destination)
            d = [y-x for x, y in zip(q, destination)]
            m = max(map(abs, d))
            need(m <= BIAS, "bounded update")
            candidate = [self.write(x, BIAS + v) for x, v in zip(q, d)]
            need(pack(candidate) == pack(destination), "coefficient readback")
            movements.append(m)
            self.writes += N
            q = candidate
        need(pack(source) == original and q == target, "source retention")
        return q, movements

    def run(self, q, x):
        w = pack(q)
        need(len(x) == N and all(type(v) is int and -OFFSET <= v <= OFFSET for v in x),
             "feature range")
        h = b"".join((v + OFFSET).to_bytes(16, "little") for v in x)
        wbuf, xbuf = ct.create_string_buffer(w), ct.create_string_buffer(h)
        result = ct.create_string_buffer(48)
        rc = self.read(wbuf, len(w), xbuf, len(h), result, 48)
        need(rc == 0 and wbuf.raw == w + b"\0" and xbuf.raw == h + b"\0", "native result")
        a, b, c, d, e, f = struct.unpack("<6Q", result.raw)
        need(max(a, b, c, e) < BASE, "limbs")
        full = a + BASE * (b + BASE * (c + BASE * d)) - OFFSET * Q
        rounded = e + BASE * f - OFFSET
        numerator = sum(i*j for i, j in zip(q, x, strict=True))
        need(full == numerator and rounded == round(Fraction(numerator, Q)), "integer match")
        self.reads += 1
        return rounded


def sse(x, y):
    return sum((a-b)**2 for a, b in zip(x, y, strict=True))


def audit(g, feed, pred, kernel):
    need(pred["observation_sha256"] == digest(canonical(feed)), "prediction input")
    need(pred["dates"] == test_dates(feed["rows_sha256"])
         and len(pred["rows"]) == len(feed["responses"]) == 24, "shape")
    prior = prior_row(g)
    need(pred["prior"]["weights"] == prior, "prior")
    design = lambda dates: [feature(g["rates"], t) for t in dates]
    train, anchor, test = map(design, (g["train_dates"], g["retained_dates"], pred["dates"]))
    before, retained, initial = [[kernel.run(prior, x) for x in part] for part in (train, anchor, test)]
    need(initial == pred["prior"]["predictions"], "base predictions")
    output = []
    for row, labels in zip(pred["rows"], feed["responses"]):
        q, forward = kernel.transition(prior, row["positive"]["weights"])
        fits, keep, obs = [[kernel.run(q, x) for x in part] for part in (train, anchor, test)]
        need(obs == row["positive"]["predictions"], "committed readout")
        back, reverse = kernel.transition(q, prior)
        rollback = pack(back) == pack(prior)
        drift = max(abs(x-y) for x, y in zip(retained, keep))
        change = sse(q, prior)
        improvement = sse(fits, labels) < sse(before, labels)
        output.append(dict(row_sha256=digest(pack(q)), changes=sum(x != y for x, y in zip(prior, q)),
                     min_q48=min(q), mass=sum(q), update_squared_q96=change,
                     max_anchor_shift_q61=drift, prior_train_sse_q122=sse(before, labels),
                     train_sse_q122=sse(fits, labels), rollback=rollback,
                     forward_steps=forward, reverse_steps=reverse,
                     passed=(rollback and improvement and drift * 10**10 <= S and change <= 100*Q*Q)))
    return dict(native=kernel.summary, reads=kernel.reads, writes=kernel.writes,
                observation_sha256=pred["observation_sha256"], prediction_sha256=digest(canonical(pred)),
                all_passed=all(item["passed"] for item in output), rows=output)


def initialize(path):
    sys.path.append(str(Path(path).resolve()))
    os.environ["TMPDIR"] = tempfile.tempdir = str(Path.cwd())


if __name__ == "__main__":
    initialize(sys.argv[1])
    g = geometry(sys.argv[3])
    feed = json.loads(Path(sys.argv[4]).read_bytes())
    pred = json.loads(Path(sys.argv[5]).read_bytes())
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as folder:
        row = audit(g, feed, pred, Kernel(folder, Path(sys.argv[2])))
    save(sys.argv[6], canonical(row))
    print("audit SHA256", digest(canonical(row)), row["reads"], row["writes"], row["all_passed"])
