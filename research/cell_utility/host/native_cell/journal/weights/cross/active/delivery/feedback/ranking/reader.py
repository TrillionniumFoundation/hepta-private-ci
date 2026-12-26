"""Only the ranking index is dynamic. Actual preparation was preset to P."""
from contextlib import closing
import sys

from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.protocol import (
    DENY, get, put)
from stream_owner import require
from ..barrier.codec import ARMS as WIRE
from ..frames.codec import take
from ..ordered.codec import CASES
from ..ordered.reader import Consumer as Remote
from ..solo.codec import CONTROL, FAIL, STEP
from .policy import ARMS, Policy, alias


class Consumer(Remote):
    def control(self, message):
        if message[:1] != b"I":
            return super().control(message)
        arm = ARMS[message[1]]
        result = super().control(b"I"+bytes([WIRE.index(alias(arm))])+message[2:])
        self.choice = Policy(self.contract, arm)
        return result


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
