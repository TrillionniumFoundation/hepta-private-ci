"""Independent receivers in two fresh interpreters, with the same local consent database."""
import json
import sys

from host import Controller, LEARN
from host.adapter.receiver import Endpoint
from stream_owner import require
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.protocol import (
    DENY, OK, Metered, current, get, put)
from .codec import HEAD, PURPOSE, SERIAL, State, catalog, check_report, report


class Receiver:
    def __init__(self, role):
        require(role in ("receiver", "review"), "role")
        self.role = role
        self.owner = self.pending = self.learning = None

    def attach(self, info):
        require(self.owner is None and info["purpose"] == PURPOSE and info["approve"] is True, "consent")
        state = State(info["domain"], info["arm"])
        host = Controller(info["path"], info["domain"])
        try:
            owner = Metered(Endpoint(host, catalog(info["domain"])), info["worker"])
            with host._transaction():
                current(owner, info["shadow"])
        except BaseException:
            host.close()
            raise
        self.owner, self.state, self.shadow = owner, state, info["shadow"]
        return OK

    def clear(self):
        require(self.pending is None and self.learning is not None, "cannot retire")
        try:
            self.owner._authorize(self.learning, LEARN)
        except PermissionError:
            self.state.retire()
            self.learning = None
            return OK
        raise ValueError("still active")

    def check(self):
        if self.state.arm in "SHX" and not self.state.retired:
            require(self.learning is not None, "learning not authorized")
            self.owner._authorize(self.learning, LEARN)

    def message(self, data):
        op, body = data[:1], data[1:]
        if op == b"I":
            return self.attach(json.loads(body))
        require(self.owner is not None, "no consent")
        s = self.state
        with self.owner.host._transaction():
            if data == b"Z":
                require(self.pending is self.learning is None and not self.owner.work, "unfinished")
                try:
                    current(self.owner, self.shadow)
                except PermissionError:
                    return OK
                raise ValueError("still operating")
            current(self.owner, self.shadow)
            if op == b"G":
                require(self.learning is None and s.arm in "SHX" and not s.retired and not s.n,
                        "wrong route")
                require(len(body) == 97 and body[0] == 1, "feedback not authorized")
                grant = [body[i:i+32].hex() for i in (1, 33, 65)]
                self.owner._authorize(grant, LEARN)
                self.learning = grant
                return OK
            if data == b"W":
                return self.clear()
            self.check()
            if data == b"T":
                return OK
            if op == b"B":
                require(self.pending is None and body == bytes([s.phase])+SERIAL.pack(s.n), "boundary")
                s.advance()
                return OK
            if op == b"V" and self.role == "review":
                require(len(body) >= HEAD.size, "short")
                size = HEAD.size + HEAD.unpack_from(body)[2]
                xs, next_table = s.read(body[:size])
                check_report(body[size:], xs, s.m, s.n+1, s.n == 0)
                s.commit(next_table)
                return OK+SERIAL.pack(s.updates)
            require(self.role == "receiver", "role")
            if op == b"D":
                if self.pending is None:
                    xs, next_table = s.read(body)
                    self.pending = (body, xs, next_table)
                    return report(xs, s.m, s.n+1, False)
                require(self.pending[0] == body, "changed outstanding request")
                return report(self.pending[1], s.m, s.n+1, True)
            require(op == b"C" and self.pending and body == SERIAL.pack(s.n+1), "confirmation")
            s.commit(self.pending[2])
            self.pending = None
            return OK+SERIAL.pack(s.updates)

    def run(self):
        try:
            while True:
                packet = get(sys.stdin.buffer)
                try:
                    answer = self.message(packet)
                except (ValueError, PermissionError, KeyError):
                    answer = DENY
                put(sys.stdout.buffer, answer)
                if packet == b"Z" and answer == OK:
                    return
                del packet, answer
        finally:
            if self.owner:
                self.owner.host.close()


if __name__ == "__main__":
    Receiver(sys.argv[1]).run()
