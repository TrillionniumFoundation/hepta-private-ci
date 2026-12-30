"""Compile the pinned repository classifier unchanged and check its eight fixtures."""
import hashlib
from pathlib import Path
import struct
import subprocess

import numpy as np


HERE = Path(__file__).resolve().parent
PIN = "fad954b410ee4e7e320c9e6880d1243e584e5a3a"
SOURCE = "hepta-neuron/src/hcsn_pen_phase.rs"
DIGEST = "hepta-types/src/digest.rs"
MODEL = "hepta-neuron/fixtures/hcsn-pen-phase-v1.bin"
FIXTURE = "hepta-neuron/fixtures/hcsn-pen-phase-v1-rows.bin"
FILES = {
    SOURCE: "3cefcb09577644c478134de35900db6a9030b2da1b0513a17fa40a4674d14c69",
    DIGEST: "76de22474c4c4c9838bd185c23bad28e7889fa25f918deee6468e946a883abc1",
    MODEL: "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74",
    FIXTURE: "284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class Reader:
    def __init__(self, root, work):
        folder = root.resolve() / "codex-rs"
        files = {key: (folder / key).read_bytes() for key in FILES}
        if {key: sha(data) for key, data in files.items()} != FILES:
            raise ValueError("pinned source or weights differ")
        work = work.resolve()
        src = work / "src"
        src.mkdir(parents=True)
        (src / "hcsn_pen_phase.rs").write_bytes(files[SOURCE])
        (src / "digest.rs").write_bytes(files[DIGEST])
        (src / "main.rs").write_bytes((HERE / "pen_readout.rs").read_bytes())
        lock = (HERE / "native_cell_bundle.lock").read_bytes()
        (work / "Cargo.lock").write_bytes(lock.replace(b"hia-cell-bundle-probe", b"hcsn-pen-motion"))
        (work / "Cargo.toml").write_text(
            '[package]\nname="hcsn-pen-motion"\nversion="0.1.0"\nedition="2024"\n'
            '[dependencies]\nsha2="=0.10.9"\n')
        subprocess.run(["cargo", "build", "--locked", "--release"], cwd=work, check=True)
        self.binary = work / "target/release/hcsn-pen-motion"
        self.model = folder / MODEL
        raw = files[FIXTURE]
        if struct.unpack_from("<8sI", raw) != (b"HCPRAW01", 8):
            raise ValueError("fixture identity")
        cases = list(struct.iter_unpack("<H16sBH10f", raw[12:]))
        predictions = self.read([row[1] for row in cases])
        max_error = 0
        wins = 0
        for row, pred in zip(cases, predictions, strict=True):
            expected = np.asarray(row[4:])
            max_error = max(max_error, float(abs(expected - pred[2:]).max()))
            if pred[1] != row[3] or expected[pred[0]] != expected.max():
                raise ArithmeticError("fixture event count or class")
            wins += int(pred[0] == row[2])
        if max_error > 0.003:
            raise ArithmeticError("fixture logits")
        self.proof = dict(commit=PIN, pins=FILES, n=len(cases), exact_class=wins,
                          allowed_winner_count=len(cases), max_abs_logit_error=max_error,
                          exact_spike_counts=len(cases),
                          rustc=subprocess.check_output(["rustc", "--version"], text=True).strip(),
                          cargo_lock_sha256=sha((work / "Cargo.lock").read_bytes()),
                          reader_rs_sha256=sha((src / "main.rs").read_bytes()))

    def read(self, rows):
        if any(len(r) != 16 or max(r) > 100 for r in rows):
            raise ValueError("coordinates")
        out = subprocess.check_output([self.binary, self.model], input=b"".join(rows))
        if len(out) != 43 * len(rows):
            raise ValueError("prediction packet")
        return list(struct.iter_unpack("<BH10f", out))


def normalize(xy):
    w = np.ptp(xy, axis=0)
    if np.any(w == 0) or not np.isfinite(xy).all():
        raise ValueError("invalid eight-point extent")
    return np.rint(100 * (xy - xy.min(axis=0)) / w).astype(np.uint8).tobytes()
