"""Fixed cross-domain input conversion; evaluation driver must pin candidate weights first."""
import bz2
from fractions import Fraction
import hashlib
import os
from pathlib import Path
import stat
import numpy as np

ROWS, SIDE, MAX_PLAIN = 2007, 16, 32 * 1024 * 1024


def need(ok, label):
    if not ok:
        raise ValueError(label)


def load_inputs(path, expected_sha256):
    path = Path(path)
    need(path.is_absolute() and not path.is_symlink(), "raw_path")
    before = path.stat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and 0 < before.st_size <= 2 * 1024 * 1024, "raw_regular_size")
    raw = path.read_bytes()
    after = path.stat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(all(getattr(before, k) == getattr(after, k) for k in fields)
         and hashlib.sha256(raw).hexdigest() == expected_sha256, "raw_fixed_identity")
    decoder = bz2.BZ2Decompressor()
    plain = decoder.decompress(raw, max_length=MAX_PLAIN + 1)
    need(len(plain) <= MAX_PLAIN and decoder.eof and decoder.unused_data == b"",
         "one_complete_bounded_bzip_stream")
    lines = plain.decode("ascii", errors="strict").splitlines()
    need(len(lines) == ROWS, "all_official_test_rows")
    target = np.empty((ROWS, 64), dtype=np.float64)
    labels = np.empty(ROWS, dtype=np.int64)
    for i, line in enumerate(lines):
        fields = line.split()
        need(len(fields) == 257 and fields[0] in {str(k) for k in range(1, 11)},
             "row_label_and_width")
        labels[i] = int(fields[0]) - 1
        pixels = []
        for j, entry in enumerate(fields[1:], start=1):
            pair = entry.split(":")
            need(len(pair) == 2 and pair[0] == str(j), "ordered_complete_pixel_indices")
            value = Fraction(pair[1])
            need(-1 <= value <= 1, "official_pixel_range")
            pixels.append(value)
        for r in range(8):
            for c in range(8):
                total = sum((pixels[(2*r+dr)*SIDE+2*c+dc]
                             for dr in (0, 1) for dc in (0, 1)), Fraction(0))
                target[i, 8*r+c] = float((total + 4) / 8)
    mask = np.asarray([(r+c) % 2 == 0 for r in range(8) for c in range(8)],
                      dtype=np.float64)
    x = np.concatenate((target * mask, np.broadcast_to(mask, (ROWS, 64))), axis=1)
    ids = np.arange(3000000, 3000000 + ROWS, dtype=np.int64)
    need(x.shape == (ROWS, 128) and np.isfinite(x).all()
         and ((target >= 0) & (target <= 1)).all() and int(mask.sum()) == 32,
         "fixed_public_input_contract")
    return dict(x=x, target=target, labels=labels, ids=ids), dict(
        schema="hepta.usps.fixed-conversion.v1", raw_sha256=expected_sha256,
        rows=ROWS, id_base=3000000, label_rule="source_label_minus_one",
        pixel_rule="exact decimal 2x2 mean and [-1,1] to [0,1], then one binary64 rounding",
        mask_rule="row_plus_column_even; exactly 32 observed pixels",
        source_example_order_preserved=True, training_calls=0,
        candidate_fit_or_selection_on_this_data=False)
