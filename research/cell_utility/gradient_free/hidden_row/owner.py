"""Trusted owner-local projections. The server sees only each current share packet."""
from dataclasses import dataclass
from struct import Struct
from time import perf_counter_ns

import numpy as np

import hybrid as h
from ..hidden_kernel import calibrate as cal
from ..hidden_packed import codec as q
from ..hidden_reference import ledger, basis
from ..hidden_shares import shares as s

MODES = (64, 8, 12, 16)
INDEX = Struct("!BBH")
WIDTH = 96


def row_bytes(bits):
    if bits not in MODES:
        raise ValueError("unsupported precision")
    return WIDTH*bits//8+(4 if bits != 64 else 0)


def encode(x, bits):
    size = row_bytes(bits)
    if x.ndim != 2 or x.shape[1] != WIDTH+1 or not np.isfinite(x).all() or (x[:, -1] != 1.).any():
        raise ValueError("invalid design")
    if bits == 64:
        return [row[:-1].astype("<f8").tobytes() for row in x]
    maximum = np.max(np.abs(x[:, :-1]), axis=1).astype("<f4")
    if not np.isfinite(maximum).all():
        raise ValueError("nonfinite row scale")
    norm = x[:, :-1]/np.where(maximum > 0, maximum.astype(float), 1.)[:, None]
    top = 2**(bits-1)-1
    codes = (np.rint(np.clip(norm, -1, 1)*top)+top).astype(np.uint16)
    output = [maximum[i:i+1].tobytes()+q.pack(row, bits) for i, row in enumerate(codes)]
    if any(len(packet) != size for packet in output):
        raise ArithmeticError("bad row packing")
    return output


def decode(records, bits):
    size = row_bytes(bits)
    if not records or any(len(row) != size for row in records):
        raise ValueError("wrong row size")
    if bits == 64:
        x = np.frombuffer(b"".join(records), "<f8").reshape(len(records), WIDTH)
    else:
        scales = np.array([np.frombuffer(r, "<f4", count=1)[0] for r in records], float)
        if (scales < 0).any():
            raise ValueError("negative scale")
        top = 2**(bits-1)-1
        signed = q.unpack(b"".join(r[4:] for r in records), len(records)*WIDTH, bits)-top
        x = (signed.reshape(len(records), WIDTH)/top)*scales[:, None]
    if not np.isfinite(x).all():
        raise ValueError("invalid projection")
    return h.augment(x)


def packet(geo, x, domain):
    if len(x) < 8:
        raise ValueError("too few surviving rows")
    z = geo.mapping.transform(x)
    cfg = geo.mapping.cfg
    return s.compact(q.encode(z, domain, cfg), cfg, len(x))


@dataclass(frozen=True)
class Request:
    version: int
    basis_id: str
    bits: int
    key: tuple
    row: int


class Session:
    """Actor identity is supplied by a trusted caller, not authenticated by this simulation."""
    def __init__(self, geo, bits, domains, discard_group=False):
        row_bytes(bits)
        self.geo, self.bits = geo, bits
        self.domains = domains
        self.discard_group = discard_group
        self.stores = {i: {} for i in range(4)}
        self.state = ledger.Ledger(geo, True)
        self.version, self.active = 0, False

    def bootstrap(self, manifest, projected):
        if self.version:
            raise PermissionError("replayed startup")
        start = perf_counter_ns()
        coding_ms = 0.
        wire = 0
        for key, ids in manifest.items():
            task, actor = key
            x = projected[task][list(ids)]
            if actor != basis.PUBLIC:
                mark = perf_counter_ns()
                rows = encode(x, self.bits)
                self.stores[actor][task] = dict(zip(ids, rows, strict=True))
                x = decode(rows, self.bits)
                coding_ms += cal.duration(mark)
            body = packet(self.geo, x, self.domains[task])
            self.state.apply(key, 1, body, len(ids))
            wire += s.PART.size+len(body)
        self.version, self.active = 1, True
        if self.discard_group:
            self.stores = {}
        return self.snapshot(start, wire, 0, 0, coding_ms)

    def snapshot(self, start, wire, touched, extra, coding):
        if not self.active:
            raise PermissionError("publication blocked")
        b = self.state.solve()
        elapsed = cal.duration(start)
        count = sum(len(rows) for owner in self.stores.values() for rows in owner.values())
        stats = dict(ms=elapsed, codec_ms=coding, wire=wire, touched=touched, extra=extra,
                     projection_bytes=count*row_bytes(self.bits), indices=count*INDEX.size,
                     cache=sum(s.PART.size+len(v) for v, _ in self.state.packets.values()),
                     sums=self.state.upper.nbytes+self.state.right.nbytes+
                        sum(g.nbytes+s.PART.size for g, n, domain in self.state.unweighted.values()))
        return b, self.state.checksum(), stats

    def remove(self, actor, event):
        start = perf_counter_ns()
        if (not self.active or self.version != event.version or event.basis_id != self.geo.identity
                or event.bits != self.bits or actor not in range(4) or event.key[1] != actor
                or event.key not in self.state.packets):
            raise PermissionError("stale or unauthorized removal")
        task, _ = event.key
        old, n = self.state.packets[event.key]
        if self.discard_group:
            # Explicitly invalid policy control, never the single-row serving path.
            self.state.apply(event.key, -1, old, n)
            self.version += 1
            return self.snapshot(start, 0, 0, n-1, 0.)
        records = self.stores[actor].get(task)
        if records is None or len(records) != n:
            self.active = False
            raise PermissionError("missing rows, withdraw publication")
        if event.row not in records:
            raise PermissionError("unknown or already withdrawn row")
        self.active = False
        self.version += 1
        del records[event.row]
        mark = perf_counter_ns()
        x = decode(list(records.values()), self.bits)
        coding_ms = cal.duration(mark)
        body = packet(self.geo, x, self.domains[task])
        self.state.apply(event.key, -1, old, n)
        self.state.apply(event.key, 1, body, n-1)
        self.active = True
        return self.snapshot(start, len(body)+s.PART.size, len(x), 0, coding_ms)


def events(sizes, initial):
    targets = [min(group, key=lambda t: (-sizes[t], t)) for group in (range(10), range(10, 27))]
    for participant in range(4):
        for task in targets:
            key = task, participant
            yield key, initial[key][0]
