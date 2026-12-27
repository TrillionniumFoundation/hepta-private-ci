"""Only approved aggregated blocks and snapshot receipts leave this process."""
from hashlib import sha256
import socket
import sys

import numpy as np

import hybrid as h
from ..hidden_batch import owner as exclusion
from ..hidden_clustering import protocol as a
from ..hidden_federated import wire as w, worker
from ..hidden_two_pass.local import INIT, HEAD, initial
from . import codec


class Client:
    def __init__(self, idx):
        self.index = idx
        self.source = worker.Shard()
        self.key = None

    def begin(self, stage, seed, msg):
        if len(msg) != 1 or msg[0] not in range(len(codec.ARMS)):
            raise ValueError("arm")
        arm = codec.ARMS[msg[0]]
        if stage and self.key != (arm, seed, stage-1, False):
            raise PermissionError("incorrect order")
        x, y, labels = self.source.x, self.source.y, self.source.classes
        if stage == 4 and self.index == 0:
            ids, code = np.empty(0, int), np.empty(0, np.uint8)
        elif stage and self.index > 0:
            ids, code = self.ids, self.code
        else:
            ids, code = exclusion.choice(x, labels, seed, stage, self.index == 0)
        if stage:
            keep = np.isin(self.ids, ids)
            if not np.array_equal(self.ids[keep], ids) or not np.array_equal(self.code[keep], code):
                raise PermissionError("code drift")
            removed, old_code = self.ids[~keep], self.code[~keep]
        self.ids, self.code = ids, code
        method, _, fmt = codec.route(arm)
        self.key = arm, seed, stage, bool(method != "linear" and len(ids))
        receipt = a.U.pack(len(ids))+sha256(w.binary(x)+labels.tobytes()).digest()
        if stage:
            ids, code = removed, old_code
        if not len(ids):
            return receipt
        if method == "linear":
            return receipt+codec.pack_pair(x[ids], y[ids], fmt)
        return receipt+w.binary(initial(x[ids], y[ids], code, "normal", seed))

    def process(self, tag, step, seed, body):
        if tag == w.INSTALL or (tag == w.HELLO and step == 0):
            return self.source.process(tag, step, seed, body)
        if tag != w.HELLO:
            raise PermissionError("unknown arm")
        if INIT <= step <= INIT+4:
            return self.begin(step-INIT, seed, body)
        if self.key is None or self.key[1:] != (seed, step-HEAD, True):
            raise PermissionError("unexpected readout")
        arm = self.key[0]
        self.key = arm, seed, step-HEAD, False
        _, btype, fmt = codec.route(arm)
        direction, _ = codec.decode(body, btype, (w.D, w.H))
        z = h.hidden(self.source.x[self.ids], direction)
        return codec.pack_pair(z, self.source.y[self.ids], fmt)


def main(fd, index):
    client = Client(index)
    with socket.socket(fileno=fd) as sock:
        while True:
            try:
                tag, step, seed, body = w.receive(sock, 0)
            except EOFError:
                return
            w.send(sock, tag, 1, step, seed, client.process(tag, step, seed, body))


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]))
