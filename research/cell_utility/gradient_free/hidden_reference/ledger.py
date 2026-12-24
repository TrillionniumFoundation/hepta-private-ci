"""Session-local publication gate and membership-aware summaries. No persistent leases."""
from dataclasses import dataclass
from hashlib import sha256
from time import perf_counter_ns

import numpy as np

from .. import clinc as c
from ..hidden_kernel import calibrate as cal
from ..hidden_packed import codec as q
from ..hidden_shares import shares as s
from . import basis


@dataclass(frozen=True)
class Snapshot:
    version: int
    identity: str
    raw: bytes

    def model(self, geometry):
        if geometry.identity != self.identity:
            raise PermissionError("readout is not bound to this basis")
        return np.frombuffer(self.raw, "<f8").reshape(geometry.mapping.cfg.d, 10)


class Gate:
    """A trusted live process. Block immediately while a change is pending."""
    def __init__(self):
        self.current, self.version = None, 0

    def revoke(self):
        self.version += 1
        self.current = None
        return self.version

    def publish(self, version, geometry, snapshot):
        if self.current is not None or version != self.version or snapshot.version != version:
            raise PermissionError("outdated or duplicate publication")
        b = snapshot.model(geometry)
        if not np.isfinite(b).all():
            raise ArithmeticError("invalid readout")
        self.current = snapshot

    def require(self, snapshot, geometry):
        if self.current is None or snapshot != self.current:
            raise PermissionError("unknown or expired publication")
        return snapshot.model(geometry)


def issue(data, basis_state, task, ids):
    x = basis_state.project(data.texts(task, ids))
    cfg = basis_state.mapping.cfg
    z = basis_state.mapping.transform(x)
    full = q.encode(z, data.domains[task], cfg)
    return s.compact(full, cfg, len(ids))


class Ledger:
    """The server stores task counts and aggregate packets, not the fixture's ordinal manifest."""
    def __init__(self, geometry, public):
        self.geometry = geometry
        self.public = public
        self.packets = {}
        self.unweighted = {}
        self.d = geometry.mapping.cfg.d
        self.upper = np.zeros(geometry.mapping.cfg.n, np.int64)
        self.right = np.zeros((self.d, 10), np.int64)
        self.i, self.j = np.triu_indices(self.d)

    def apply(self, key, sign, body, n):
        t, user = key
        if key in self.packets and sign == 1 or key not in self.packets and sign == -1:
            raise PermissionError("membership replay")
        if sign == -1 and user == basis.PUBLIC:
            raise PermissionError("public reference change")
        g = s.contribution(body, self.geometry.mapping.cfg, n)
        old, before, domain = self.unweighted.get(t, (np.zeros_like(g), 0, body[0]))
        count = before+sign*n
        if body[0] != domain or not 0 <= count <= s.MAX_ROWS:
            raise ValueError("incompatible membership")
        current = old+sign*g
        delta = (s.weighted(current, count) if count else 0)-(s.weighted(old, before) if before else 0)
        if count:
            self.unweighted[t] = current, count, domain
        else:
            if current.any():
                raise ArithmeticError("integer residue")
            del self.unweighted[t]
        self.upper += delta
        self.right[:, domain] += delta[self.j == self.d-1]
        if sign > 0:
            self.packets[key] = body, n
        else:
            del self.packets[key]

    def checksum(self):
        check = sha256(self.upper.tobytes()+self.right.tobytes())
        for t, (g, n, label) in sorted(self.unweighted.items()):
            check.update(s.PART.pack(t, label, n))
            check.update(g.tobytes())
        return check.digest()

    def solve(self):
        gram = np.empty((self.d, self.d))
        gram[self.i, self.j] = gram[self.j, self.i] = self.upper.astype(float)/2**32
        return np.linalg.solve(gram+self.geometry.ridge*np.eye(self.d), self.right.astype(float)/2**32)

    def update(self, data, previous, target, version, *, diagnostic=False):
        # The fixture and its ownership relation are assumed trusted here.
        start = perf_counter_ns()
        valid = c.digest(c.canonical(basis.reference(target, self.public))) == self.geometry.manifest_key
        if not valid and not diagnostic:
            raise PermissionError("basis invalidated, rebuild from a surviving manifest")
        if self.packets.keys() != previous.keys():
            raise PermissionError("missing contribution record")
        if previous and any(k not in previous or not set(v).issubset(previous[k]) for k, v in target.items()):
            raise PermissionError("unexpected additions")
        inserted = {k: v for k, v in target.items() if previous.get(k) != v}
        removed = [k for k, v in previous.items() if target.get(k) != v]
        new = {}
        for key, ids in inserted.items():
            if len(ids) < 8:
                raise ValueError("insufficient support")
            new[key] = issue(data, self.geometry, key[0], ids), len(ids)
        for key in removed:
            self.apply(key, -1, *self.packets[key])
        for key, packet in new.items():
            self.apply(key, 1, *packet)
        if self.packets.keys() != target.keys():
            raise ArithmeticError("after-update assignment drift")
        head = self.solve()
        online_ms = cal.duration(start)
        if not np.isfinite(head).all():
            raise ArithmeticError("invalid weights")
        stats = dict(valid_basis=valid, read_rows=sum(map(len, inserted.values())),
                     live_rows=sum(map(len, target.values())),
                     packets_added=len(new), packets_removed=len(removed),
                     bytes=sum(len(packet)+s.PART.size for packet, _ in new.values()),
                     retained_packets=sum(len(packet)+s.PART.size for packet, _ in self.packets.values()),
                     retained_moments=self.upper.nbytes+self.right.nbytes+
                             sum(v.nbytes+s.PART.size for v, _, _ in self.unweighted.values()),
                     readout_ms=online_ms)
        return Snapshot(version, self.geometry.identity, head.astype("<f8").tobytes()), self.checksum(), stats
