"""Actual receiver and reviewer. The inherited protocol still checks revocation and progress."""
import sys

from stream_owner import require
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.protocol import (
    current)
from ..inventory.codec import HEAD, SERIAL
from ..inventory.endpoint import OK, Receiver
from .policy import policy
from .proof import receipt, verify


class Client(Receiver):
    def attach(self, info):
        require(info["mode"] in ("C", "F") and type(info["retry"]) is int and info["retry"] in (0, 1), "contract")
        state = policy(info["domain"], info["arm"])
        status = super().attach(dict(info, arm=state.arm))
        self.state = state
        self.mode, self.retry = info["mode"], bool(info["retry"])
        return status

    def message(self, data):
        op, body = data[:1], data[1:]
        if op not in (b"D", b"V"):
            return super().message(data)
        require(self.owner, "not registered")
        s = self.state
        with self.owner.host._transaction():
            current(self.owner, self.shadow)
            self.check()
            if self.role == "receiver":
                require(op == b"D", "wrong route")
                again = self.pending is not None
                if again:
                    require(self.pending[0] == body, "different request")
                else:
                    xs, nxt = s.read(body)
                    self.pending = (body, xs, nxt)
                return receipt(self.mode, self.pending[1], s.m, s.n+1, again)
            require(op == b"V" and len(body) >= HEAD.size, "invalid evidence")
            end = HEAD.size+HEAD.unpack_from(body)[2]
            xs, nxt = s.read(body[:end])
            verify(self.mode, body[end:], xs, s.m, s.n+1, self.retry or s.n == 0)
            s.commit(nxt)
            return OK+SERIAL.pack(s.updates)


if __name__ == "__main__":
    Client(sys.argv[1]).run()
