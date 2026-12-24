"""Reuse the fixed runtime worker without importing the scheduler or archive reader."""
from pathlib import Path
import sys
from threading import Event

if __package__:
    from ..runtime.worker import Client, HOST, N, PERIOD, check, floats, read, send, weights
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime"))
    from worker import Client, HOST, N, PERIOD, check, floats, read, send, weights


def subscribed(mode, phase, block, dst):
    if mode == "off" or (mode == "blackout" and block):
        return frozenset()
    if mode == "pair" and block:
        return frozenset((dst + 1 + (2 * (block - 1) + h + phase) % (N - 1)) % N
                         for h in (0, 1))
    return frozenset(range(N)) - {dst}


class Partial(Client):
    def __init__(self, index, length, run, mode, phase=0):
        super().__init__(index, length, run)
        check(mode in ("group", "edge", "pair", "blackout", "off") and 0 <= phase < 7, "mode")
        self.mode, self.phase = mode, phase
        self.kept = subscribed(mode, phase, 0, index)
        self.local_slots = frozenset()
        if self.mode == "off":
            self.roster = None

    def accept(self, op, run, src, dst, tick, body):
        if op == b"M" and tick == self.tick:
            check(src in subscribed(self.mode, self.phase, tick // PERIOD, self.index),
                  "unsubscribed sender")
        return super().accept(op, run, src, dst, tick, body)

    def predict(self, body):
        if self.tick and self.tick % PERIOD == 0:
            self.kept = frozenset(self.inbox)
            if self.mode == "group" and len(self.kept) != N - 1:
                self.kept = frozenset()
            if self.mode in ("edge", "pair", "blackout"):
                self.local_slots = frozenset(range(N)) - self.kept - {self.index}
                # Fill only the worker's private bank. No proxy packet goes on a pipe.
                own = floats(weights(self.local))
                self.inbox.update({i: own for i in self.local_slots})
        elif self.local_slots:
            # Peer weights are frozen. Substitutes follow the live local expert.
            self.roster[list(self.local_slots)] = weights(self.local)
        (op, tick, data), = super().predict(body)
        mask = sum(1 << i for i in self.kept)
        return [(op, tick, bytes([mask]) + data[1:])]

    def settle(self, body):
        result = super().settle(body)
        return [item for item in result if self.mode != "off" or item[0] != b"U"]


if __name__ == "__main__":
    index, length, key, mode, phase, stall = sys.argv[1:]
    client = Partial(int(index), int(length), bytes.fromhex(key), mode, int(phase))
    while client.tick < client.length:
        message = read(sys.stdin.buffer)
        if stall == "stall" and message[0] == b"X" and client.tick == 1:
            send(sys.stdout.buffer, b"H", client.run, client.index, HOST, client.tick, b"")
            Event().wait()
            raise RuntimeError("stall unexpectedly returned")
        for op, tick, payload in client.accept(*message):
            send(sys.stdout.buffer, op, client.run, client.index, HOST, tick, payload)
