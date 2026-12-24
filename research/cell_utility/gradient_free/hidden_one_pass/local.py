"""Private rows stay at each owner. One-round, two-round and BP arms use identical masks."""
from hashlib import sha256
import socket
import sys

import numpy as np

import hybrid as h
from ..hidden_batch import owner as exclusion
from ..hidden_clustering import protocol as a
from ..hidden_federated import wire as w, worker
from ..hidden_fit import projection as p
from ..hidden_two_pass.local import INIT, HEAD, pair, initial
from . import hermite as e


class Client:
    def __init__(self, idx):
        self.index = idx
        self.source = worker.Shard()
        self.key = None

    def begin(self, stage, seed, msg):
        if len(msg) != 1 or msg[0] not in range(len(e.ARMS)):
            raise ValueError("arm")
        arm = e.ARMS[msg[0]]
        if stage and self.key != (arm, seed, stage-1):
            raise PermissionError("out-of-order state")
        self.key = arm, seed, stage
        x, y, classes = self.source.x, self.source.y, self.source.classes
        if stage == 4 and self.index == 0:
            ids, code = np.empty(0, int), np.empty(0, np.uint8)
        elif stage and self.index > 0:
            ids, code = self.ids, self.code
        else:
            ids, code = exclusion.choice(x, classes, seed, stage, self.index == 0)
        if stage:
            keep = np.isin(self.ids, ids)
            if not np.array_equal(self.ids[keep], ids) or not np.array_equal(self.code[keep], code):
                raise PermissionError("code drift")
            removed, previous = self.ids[~keep], self.code[~keep]
        self.ids, self.code = ids, code
        receipt = a.U.pack(len(ids))+sha256(w.binary(x)+classes.tobytes()).digest()
        self.readout = arm == "normal_delta" and len(ids) > 0
        if arm in e.BP:
            self.shard = worker.Shard()
            self.shard.x, self.shard.y, self.shard.classes = x[ids], y[ids], classes[ids]
            return receipt
        if stage and arm.endswith("_delta"):
            ids, code = removed, previous
        if not len(ids):
            return receipt
        method = "linear" if arm == "linear_delta" else "normal"
        return receipt+w.binary(initial(x[ids], y[ids], code, method, seed))

    def process(self, tag, step, seed, msg):
        if tag == w.INSTALL or (tag == w.HELLO and step == 0):
            return self.source.process(tag, step, seed, msg)
        if tag == w.HELLO and INIT <= step <= INIT+4:
            return self.begin(step-INIT, seed, msg)
        if self.key is None or seed != self.key[1] or not len(self.ids):
            raise PermissionError("stale query")
        if tag in (w.LOCAL, w.SYNC):
            if self.key[0] != ("local_bp" if tag == w.LOCAL else "sync_bp"):
                raise PermissionError("unexpected optimizer")
            if step == 0:
                self.shard.total = a.U.unpack_from(msg)[0]
                msg = msg[4:]
            return self.shard.process(tag, step, seed, msg)
        if tag != w.HELLO or step != HEAD+self.key[2] or not self.readout:
            raise PermissionError("extra pass")
        self.readout = False
        b = np.frombuffer(msg, w.F8).reshape(4, w.D, w.H)
        x, y = self.source.x[self.ids], self.source.y[self.ids]
        return b"".join(w.binary(pair(h.hidden(x, v*scale), y)) for v in b for scale in p.SCALES)


def main(fd, index):
    handler = Client(index)
    with socket.socket(fileno=fd) as sock:
        while True:
            try:
                tag, step, seed, data = w.receive(sock, 0)
            except EOFError:
                return
            w.send(sock, tag, 1, step, seed, handler.process(tag, step, seed, data))


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]))
