"""Local spherical assignments, conditional aggregates, and the earlier projection/BP shard."""
import socket
import sys

import numpy as np

from ..hidden_federated import wire as w, worker
from ..hidden_fit import projection as p
from . import protocol as a


class Owner(worker.Shard):
    def begin(self, seed, body):
        if self.x is None or len(body) != 1 or body[0] >= len(a.METHODS):
            raise ValueError("bad run")
        # Keep only the local installation, discard caches and optimizer from earlier fits.
        self.__dict__ = {k: getattr(self, k) for k in ("x", "y", "classes")}
        self.seed = seed
        self.method = a.METHODS[body[0]]
        self.rule = a.rule(self.method)
        self.total, self.key = None, None
        response = a.U.pack(len(self.x))
        if self.rule not in a.BP:
            self.group = [np.flatnonzero(self.classes == j) for j in range(a.K)]
            self.unit = p.unit(self.x[:, :-1])
            self.member = np.full(len(self.x), 255, np.uint8)
            if self.rule == "exact":
                self.picked = [[] for _ in self.group]
                response += a.i4(list(map(len, self.group)))
        return response

    def choose(self, body):
        if self.rule != "exact" or len(body) != a.K*4:
            raise ValueError("row selection disabled")
        rows = []
        for domain, index in enumerate(np.frombuffer(body, a.I4)):
            if index == -1:
                continue
            if not 0 <= index < len(self.group[domain]) or index in self.picked[domain]:
                raise ValueError("invalid rank")
            self.picked[domain].append(index)
            rows.append(self.unit[self.group[domain][index]])
        return w.binary(rows)

    def farthest(self, body):
        if self.rule != "exact" or len(body) not in (a.K*a.V*8, a.K*a.V*16):
            raise ValueError("row scoring disabled")
        centers = np.frombuffer(body, w.F8).reshape(a.K, -1, a.V)
        score = np.full(a.K, np.inf)
        rank = np.full(a.K, -1, int)
        for d, ids in enumerate(self.group):
            if len(ids) <= len(self.picked[d]):
                continue
            nearest = np.max(self.unit[ids] @ centers[d].T, axis=1)
            nearest[self.picked[d]] = np.inf
            rank[d] = int(np.argmin(nearest))
            score[d] = nearest[rank[d]]
        return w.binary(score)+a.i4(rank)

    def update(self, body, last):
        raw = self.rule == "exact"
        if self.rule in a.BP or (self.rule == "static" and (not last or body)):
            raise ValueError("invalid centroid command")
        if last and raw:
            if body or (self.member >= a.M).any():
                raise ValueError("unfinished assignment")
            return a.commitment(self.member)
        active = np.ones(a.K, bool)
        if raw:
            active = np.frombuffer(body, np.uint8, count=a.K).astype(bool)
            body = body[a.K:]
        if not body and not raw:
            centers = a.dirs(self.seed)
        else:
            centers = np.frombuffer(body, w.F8).reshape(a.K, a.M, a.V)
        if not np.isfinite(centers).all():
            raise ValueError("invalid centers")
        counts = np.zeros((a.K, a.M), int)
        totals = np.zeros((a.K, a.M, a.V))
        changed = np.zeros(a.K, np.uint8)
        for j, ids in enumerate(self.group):
            if not active[j]:
                continue
            members = (self.unit[ids] @ centers[j].T).argmax(axis=1)
            if raw:
                changed[j] = int(np.any(self.member[ids] != members))
            self.member[ids] = members
            if last:
                continue
            for idx in range(a.M):
                rows = ids[members == idx]
                if len(rows) >= (1 if raw else a.THRESHOLD):
                    counts[j, idx] = len(rows)
                    totals[j, idx] = self.unit[rows].sum(axis=0)
        if last:
            return a.commitment(self.member)
        return (changed.tobytes() if raw else b"")+a.i4(counts)+w.binary(totals)

    def process(self, mode, step, seed, data):
        if mode == w.INSTALL or (mode == w.HELLO and step == 0):
            return super().process(mode, step, seed, data)
        if mode == w.HELLO and step == a.START:
            return self.begin(seed, data)
        if seed != getattr(self, "seed", None):
            raise ValueError("missing owner setup")
        if mode == w.HELLO and step == a.SET_TOTAL:
            self.total = a.U.unpack(data)[0]
            if self.total < len(self.x):
                raise ValueError("invalid population")
            return b""
        if self.total is None:
            raise ValueError("missing total")
        if mode == w.HELLO:
            if step == a.SELECT:
                return self.choose(data)
            if step == a.RANK:
                return self.farthest(data)
            if step in (a.LLOYD, a.FINAL):
                return self.update(data, step == a.FINAL)
            raise ValueError("unsupported command")
        if mode in (w.FULL, w.SHORT, w.SPARSE):
            if self.rule in a.BP or (self.member >= a.M).any() or len(data) != 80:
                raise ValueError("unfinished local codes")
            data += self.member.tobytes()
        return super().process(mode, step, seed, data)


def main(fd):
    with socket.socket(fileno=fd) as sock:
        shard = Owner()
        while True:
            try:
                mode, step, seed, body = w.receive(sock, 0)
            except EOFError:
                return
            result = shard.process(mode, step, seed, body)
            w.send(sock, mode, 1, step, seed, result)


if __name__ == "__main__":
    main(int(sys.argv[1]))
