"""A grant across three successive streams is explicit. Learned evidence never crosses the reset."""
from contextlib import closing
import json
import sys

from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.protocol import (
    DENY, OK, get, put)
from prefix import encoded
from stream_owner import require
from ..frames.codec import take
from ..ordered.codec import CASES
from ..ranking.policy import ARMS as ALL
from ..ranking.reader import Consumer as Remote
from ..solo.codec import CONTROL, FAIL, STEP
from ..solo.reader import EXTRA
from .codec import begin, grant_fields, last, open_route, policy


class Consumer(Remote):
    def control(self, message):
        code = message[:1]
        if code == b"I":
            domain, case, arm, scope, full = open_route(message[1])
            require(not full and case == self.contract and json.loads(message[2:])["domain"] == domain, "route")
            result = super().control(b"I"+bytes([ALL.index(arm)])+message[2:])
            self.arm, self.scope, self.lane = arm, scope, begin(scope)
            self.choice = policy(case, arm)
            return result
        if code == b"G":
            require(self.learning is None and not self.choice.retired, "fresh permission required")
            scope = self.scope if self.arm == "R" else self.lane
            grant = grant_fields(message[1:], scope)
            return super().control(b"G"+encoded([EXTRA, True, grant]))
        if code == b"Y":
            require(self.lane < last(self.scope) and message == bytes([89, self.lane+1, self.choice.n]), "boundary")
            require(not self.prefix and self.pending is None and self.choice.n, "unfinished")
            require(self.arm != "X" or (self.learning is None and self.choice.retired), "expired grant")
            self.valid()
            self.choice = policy(self.contract, self.arm)
            self.lane += 1
            self.last = self.mask = None
            return OK
        if code == b"Z":
            require(self.lane == last(self.scope), "early close")
        return super().control(message)


def run(case):
    require(case in CASES, "case")
    inp, out = sys.stdin.buffer, sys.stdout.buffer
    with closing(Consumer(case)) as reader:
        while True:
            tag = take(inp, 1)
            if tag == CONTROL:
                message = get(inp)
                try:
                    answer = reader.control(message)
                except (PermissionError, ValueError, KeyError):
                    answer = DENY
                put(out, answer)
                if message == b"Z":
                    return
            else:
                try:
                    if STEP <= tag[0] < STEP+10:
                        answer = reader.prepare(tag[0])
                    else:
                        answer = reader.receive(inp, tag)
                except (PermissionError, ValueError, KeyError):
                    answer = FAIL
                out.write(answer)
                out.flush()


if __name__ == "__main__":
    run(sys.argv[1])
