"""Generate one owner contribution. Direct modes exist for offline comparison only."""
from hashlib import sha256
import socket
import sys

import numpy as np

from ..hidden_clustering import owner, protocol as a
from ..hidden_federated import wire as w, worker
from ..hidden_fit import projection as p

METHODS = ("static", "local_bp", "unrestricted", "guarded", "short", "linear")
DIRECT = METHODS[:2]
START, LINEAR = 20, 21


def groups(x, labels, seed, guarded):
    mask = np.ones(len(x), bool)
    selected = np.empty(len(x), np.uint8)
    dirs = a.dirs(seed)
    for j in range(a.K):
        ids = np.flatnonzero(labels == j)
        if not len(ids):
            continue
        if guarded and len(ids) < a.THRESHOLD:
            mask[ids] = False
            continue
        member = (p.unit(x[ids, :-1]) @ dirs[j].T).argmax(axis=1)
        if guarded:
            size = np.bincount(member, minlength=a.M)
            member[size[member] < a.THRESHOLD] = int(size.argmax())
            after = np.bincount(member)
            if np.any((after > 0) & (after < a.THRESHOLD)):
                raise PermissionError("small cell")
        selected[ids] = member
    return mask, selected[mask]


class Local:
    def __init__(self):
        self.direct = owner.Owner()
        self.active = None

    def open(self, data, seed):
        if len(data) != 1 or not 2 <= data[0] < len(METHODS):
            raise ValueError("unsupported method")
        self.seed, self.mode = seed, METHODS[data[0]]
        src = self.direct
        mask, self.member = groups(src.x, src.classes, seed, self.mode != "unrestricted")
        if not mask.any():
            raise PermissionError("empty owner")
        shard = worker.Shard()
        shard.x, shard.y, shard.classes = src.x[mask], src.y[mask], src.classes[mask]
        self.active = shard
        receipt = sha256(w.binary(src.x)+src.classes.tobytes()).digest()
        return a.U.pack(len(shard.x))+receipt

    def process(self, mode, step, seed, data):
        if mode == w.HELLO and step == START:
            return self.open(data, seed)
        if mode in (w.INSTALL, w.LOCAL) or (mode == w.HELLO and step < START):
            self.active = None
        if self.active is None:
            return self.direct.process(mode, step, seed, data)
        if seed != self.seed:
            raise ValueError("wrong running seed")
        if mode == w.HELLO and step == LINEAR and self.mode == "linear" and not data:
            x, y = self.active.x, self.active.y
            return w.binary((x.T @ x)[np.triu_indices(w.D)])+w.binary(x.T @ y)
        if mode in (w.FULL, w.SHORT):
            if data != a.public_signs(seed).tobytes():
                raise ValueError("unapproved signs")
            data += self.member.tobytes()
        return self.active.process(mode, step, seed, data)


def main(fd):
    with socket.socket(fileno=fd) as sock:
        client = Local()
        while True:
            try:
                mode, step, seed, data = w.receive(sock, 0)
            except EOFError:
                return
            reply = client.process(mode, step, seed, data)
            w.send(sock, mode, 1, step, seed, reply)


if __name__ == "__main__":
    main(int(sys.argv[1]))
