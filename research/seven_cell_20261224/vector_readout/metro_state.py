"""Metro R3 canonicalization and causal state; no network or model execution."""

import csv
import gzip
import hashlib
import io
import itertools
import operator
import struct
import zipfile
from collections import deque
from datetime import datetime
from pathlib import Path

import numpy as np

COLUMNS = ("temp", "rain_1h", "snow_1h", "clouds_all", "traffic_volume")
ALPHA = 1.0 - 2.0 ** (-1.0 / 24.0)
EPOCH = datetime(1970, 1, 1)
SCHEMA = "hepta.metro.feature-stream.v1"


def load_archive(path):
    """Read exactly one CSV/CSV.gz in a ZIP; encode naive CST, without DST conversion.

    Duplicate means use valid rows in original CSV order. Target equality is
    exact parsed float64 equality. Numeric overflow aborts instead of dropping
    an otherwise finite weather group. No files are extracted to disk.
    """
    archive_bytes = Path(path).read_bytes()
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        names = [x.filename for x in archive.infolist() if not x.is_dir()
                 and x.filename.lower().endswith((".csv", ".csv.gz"))]
        if len(names) != 1:
            raise ValueError("archive must contain exactly one CSV or CSV.gz")
        packed = archive.read(names[0])
    raw = gzip.decompress(packed) if names[0].lower().endswith(".gz") else packed
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    header = reader.fieldnames or []
    if len(header) != len(set(header)) or not set((*COLUMNS, "date_time")) <= set(header):
        raise ValueError("missing or duplicated required CSV columns")
    invalid = dict(malformed=0, datetime=0, numeric=0, nonfinite=0)
    source_rows, records = 0, []
    for record in reader:
        source_rows += 1
        if None in record or any(record.get(k) is None for k in (*COLUMNS, "date_time")):
            invalid["malformed"] += 1
            continue
        try:
            stamp = datetime.strptime(record["date_time"].strip(), "%Y-%m-%d %H:%M:%S")
            delta = stamp - EPOCH
            tick = delta.days * 86400 + delta.seconds
        except ValueError:
            invalid["datetime"] += 1
            continue
        try:
            values = np.array([float(record[k]) for k in COLUMNS], dtype=np.float64)
        except ValueError:
            invalid["numeric"] += 1
            continue
        if not np.isfinite(values).all():
            invalid["nonfinite"] += 1
            continue
        records.append((tick, values))
    records.sort(key=lambda item: item[0])  # stable: duplicate summation order is fixed
    clocks, values = [], []
    duplicate_groups = duplicate_rows_merged = conflict_groups = conflict_rows = 0
    for tick, group in itertools.groupby(records, key=lambda item: item[0]):
        block = np.stack([item[1] for item in group])
        duplicate_groups += int(len(block) > 1)
        if not np.all(block[:, 4] == block[0, 4]):
            conflict_groups += 1
            conflict_rows += len(block)
            continue
        with np.errstate(over="raise", invalid="raise"):
            weather = np.mean(block[:, :4], axis=0, dtype=np.float64)
        clocks.append(tick)
        values.append(np.r_[weather, block[0, 4]])
        duplicate_rows_merged += len(block) - 1
    rows = np.asarray(values, dtype=np.float64).reshape(-1, 5)
    clock = np.asarray(clocks, dtype=np.int64)
    row_bytes = rows.astype("<f8", copy=False).tobytes(order="C")
    clock_bytes = clock.astype("<i8", copy=False).tobytes(order="C")
    canonical = b"hepta.metro.canonical.v1\0" + struct.pack("<Q", len(rows)) + clock_bytes + row_bytes
    metadata = dict(
        schema="hepta.metro.canonical.v1", columns=list(COLUMNS),
        time_basis="naive source local CST; seconds since naive 1970-01-01; no DST conversion",
        archive_sha256=hashlib.sha256(archive_bytes).hexdigest(),
        csv_name=names[0], member_sha256=hashlib.sha256(packed).hexdigest(),
        csv_sha256=hashlib.sha256(raw).hexdigest(), csv_bytes=len(raw),
        canonical_sha256=hashlib.sha256(canonical).hexdigest(),
        rows_sha256=hashlib.sha256(row_bytes).hexdigest(),
        clock_sha256=hashlib.sha256(clock_bytes).hexdigest(),
        source_rows=source_rows, valid_input_rows=len(records), invalid_rows=sum(invalid.values()),
        invalid_counts=invalid, duplicate_groups=duplicate_groups,
        duplicate_rows_merged=duplicate_rows_merged, conflict_groups=conflict_groups,
        conflict_rows=conflict_rows, canonical_rows=len(rows),
        gaps=int(np.count_nonzero(np.diff(clock) != 3600)),
    )
    if source_rows != sum(invalid.values()) + conflict_rows + duplicate_rows_merged + len(rows):
        raise RuntimeError("canonicalization row accounting")
    return rows, clock, metadata


def windows(clock, lo, hi):
    """Global endpoints 167+6k whose complete 174-row span is hourly and in [lo,hi)."""
    clock = np.asarray(clock)
    lo, hi = operator.index(lo), operator.index(hi)
    if clock.ndim != 1 or clock.dtype.kind != "i" or not 0 <= lo <= hi <= len(clock):
        raise ValueError("invalid clock or segment")
    endpoints = np.arange(167, len(clock) - 6, 6, dtype=np.int64)
    endpoints = endpoints[(endpoints - 167 >= lo) & (endpoints + 6 < hi)]
    bad = np.r_[0, np.cumsum(np.diff(clock) != 3600, dtype=np.int64)]
    return endpoints[bad[endpoints + 6] == bad[endpoints - 167]]


def fit_statistics(fit_rows):
    """Freeze column selection using fit rows only; delete exactly constant weather."""
    rows = np.asarray(fit_rows, dtype=np.float64)
    if rows.ndim != 2 or rows.shape[1] != 5 or len(rows) == 0 or not np.isfinite(rows).all():
        raise ValueError("fit must be a nonempty finite N by 5 matrix")
    constant = np.all(rows == rows[0], axis=0)
    if constant[4]:
        raise ValueError("constant fit traffic")
    keep = np.flatnonzero(~constant).tolist()
    selected = rows[:, keep]
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        m0 = np.mean(selected, axis=0, dtype=np.float64)
        s0 = np.std(selected, axis=0, ddof=0, dtype=np.float64)
    if not np.isfinite(m0).all() or not np.isfinite(s0).all() or np.any(s0 <= 0):
        raise ValueError("invalid fit moments")
    return dict(keep=keep, m0=m0.tolist(), s0=s0.tolist(),
                removed=np.flatnonzero(constant).tolist(), traffic_pos=keep.index(4),
                columns=[COLUMNS[j] for j in keep], fit_rows=len(rows))


class FeatureStream:
    """One segment, one (S,N), with raw history and pre-update normalization.

    on_emit(result) runs before EMA commit, only for emitted features; its return
    is result['prediction']. A failed callback/step poisons this instance; there
    is no transaction rollback. Snapshot only after a completed step. Clip counts
    refer to actually normalized historical occurrences, including repeated reads.
    """

    def __init__(self, S, N, keep, m0, s0):
        if S not in (0, 1) or N not in (0, 1):
            raise ValueError("S and N must be 0 or 1")
        self.S, self.N = int(S), int(N)
        self.keep = np.array([operator.index(x) for x in keep], dtype=np.int64)
        self.m0 = np.array(m0, dtype=np.float64, copy=True)
        self.s0 = np.array(s0, dtype=np.float64, copy=True)
        if (self.keep.tolist() != sorted(set(self.keep.tolist())) or
                4 not in self.keep or np.any((self.keep < 0) | (self.keep > 4)) or
                self.m0.shape != self.keep.shape or self.s0.shape != self.keep.shape or
                not np.isfinite(self.m0).all() or not np.isfinite(self.s0).all() or
                np.any(self.s0 <= 0) or np.any(0.1 * self.s0 <= 0)):
            raise ValueError("invalid frozen feature configuration")
        with np.errstate(over="raise", invalid="raise"):
            self.v0 = self.s0 ** 2
        if np.any(self.v0 <= 0):
            raise ValueError("unrepresentable initial variance")
        self.traffic_pos = int(np.flatnonzero(self.keep == 4)[0])
        self.capacity = 16 if self.S == 0 else 168
        self.gap_count, self._busy = 0, False
        self._restart()

    def _restart(self):
        self.m, self.v = self.m0.copy(), self.v0.copy()
        self.history = deque(maxlen=self.capacity)
        self.last_clock, self.count = None, 0

    def reset(self):
        """Explicit new-segment reset; a failed in-progress step cannot be reused."""
        if self._busy:
            raise RuntimeError("incomplete step; discard this instance")
        self._restart()
        self.gap_count = 0

    def step(self, row, tick, emit=True, on_emit=None):
        if self._busy:
            raise RuntimeError("incomplete step; discard this instance")
        row, tick = np.asarray(row, dtype=np.float64), operator.index(tick)
        if row.shape != (5,) or not np.isfinite(row).all():
            raise ValueError("step requires five finite raw channels")
        if self.last_clock is not None and tick <= self.last_clock:
            raise ValueError("stream time must increase")
        if self.last_clock is not None and tick - self.last_clock != 3600:
            self._restart()
            self.gap_count += 1
        self._busy = True
        current = row[self.keep].copy()
        scale = np.maximum(np.sqrt(self.v), 0.1 * self.s0)
        result = dict(features=None, anchor=float(self.m[self.traffic_pos]),
                      scale=float(scale[self.traffic_pos]), raw_y=float(row[4]),
                      clip_low=None, clip_high=None, current_clip_low=None,
                      current_clip_high=None, normalized_rows=0, prediction=None)
        self.history.append(current)
        self.last_clock, self.count = tick, self.count + 1
        if emit and self.count >= 168:
            with np.errstate(over="raise", invalid="raise", divide="raise"):
                raw_z = (np.asarray(self.history) - self.m) / (4.0 * scale)
            z = np.clip(raw_z, -1.0, 1.0)
            blocks = [z[-1], np.mean(z[-16:], axis=0), (z[-1] - z[-16]) / 2.0]
            if self.S == 0:
                blocks += [np.mean(z[-4:], axis=0), np.mean(z[-8:], axis=0),
                           (z[-1] - z[-5]) / 2.0]
            else:
                blocks += [np.mean(z[-24:], axis=0), np.mean(z[-168:], axis=0),
                           (z[-1] - z[-25]) / 2.0]
            result.update(features=np.concatenate(blocks), normalized_rows=len(z),
                          clip_low=np.sum(raw_z < -1.0, axis=0, dtype=np.int64),
                          clip_high=np.sum(raw_z > 1.0, axis=0, dtype=np.int64),
                          current_clip_low=raw_z[-1] < -1.0,
                          current_clip_high=raw_z[-1] > 1.0)
            if on_emit is not None:
                result["prediction"] = on_emit(result)
        if self.N == 1:
            with np.errstate(over="raise", invalid="raise"):
                delta = current - self.m
                new_m = self.m + ALPHA * delta
                new_v = (1.0 - ALPHA) * (self.v + ALPHA * delta ** 2)
            if not np.isfinite(new_m).all() or not np.isfinite(new_v).all():
                raise ValueError("nonfinite EMA state")
            self.m, self.v = new_m, new_v
        self._busy = False
        return result

    def snapshot(self):
        if self._busy:
            raise RuntimeError("snapshot requires a completed step")
        return dict(schema=SCHEMA, S=self.S, N=self.N, keep=self.keep.tolist(),
                    m0=self.m0.tolist(), s0=self.s0.tolist(), m=self.m.tolist(),
                    v=self.v.tolist(), history=[x.tolist() for x in self.history],
                    last_clock=self.last_clock, count=self.count, gap_count=self.gap_count)

    @classmethod
    def restore(cls, snapshot):
        if snapshot.get("schema") != SCHEMA:
            raise ValueError("unknown state schema")
        out = cls(snapshot["S"], snapshot["N"], snapshot["keep"], snapshot["m0"], snapshot["s0"])
        count, gaps = operator.index(snapshot["count"]), operator.index(snapshot["gap_count"])
        history = np.asarray(snapshot["history"], dtype=np.float64)
        if len(history) == 0:
            history = np.empty((0, len(out.keep)), dtype=np.float64)
        m, v = np.array(snapshot["m"], dtype=np.float64), np.array(snapshot["v"], dtype=np.float64)
        if (count < 0 or gaps < 0 or history.shape != (min(count, out.capacity), len(out.keep)) or
                m.shape != out.m0.shape or v.shape != out.v0.shape or
                not all(np.isfinite(x).all() for x in (history, m, v)) or np.any(v < 0) or
                (count == 0) != (snapshot["last_clock"] is None)):
            raise ValueError("invalid state payload")
        if out.N == 0 and (not np.array_equal(m, out.m0) or not np.array_equal(v, out.v0)):
            raise ValueError("frozen normalization state was changed")
        out.m, out.v = m, v
        out.history.extend(row.copy() for row in history)
        out.count, out.gap_count = count, gaps
        out.last_clock = None if count == 0 else operator.index(snapshot["last_clock"])
        return out
