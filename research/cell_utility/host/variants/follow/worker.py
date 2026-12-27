"""Policy interpreter. Each next frame requires a previous positive wait decision."""
import json
import sys

from stream_owner import require
from ..access import PRESENT
from ..consumer import Client
from .permission import Waiting
from .policy import Flow


class Later(Client):
    def __init__(self, path):
        self.gate = Waiting(path)
        self.model = self.pending = self.grants = None
        self.version = 0

    def rpc(self, msg):
        tag = msg[0]
        if tag in ("fit", "close"):
            return super().rpc(msg)
        require(self.model is not None and msg[1] == self.version, "version")
        self.gate.check_wait(self.grants, PRESENT)
        if tag == "open":
            require(self.pending is None, "overlap")
            self.pending = Flow(self.model, msg[2], msg[3])
            return self.pending.indexes
        require(tag == "tick" and self.pending is not None, "state")
        reply = self.pending.event(msg[2], msg[3])
        self.gate.check_wait(self.grants, PRESENT)
        if not self.pending.active:
            self.pending = None
        return reply


def main():
    actor = None
    try:
        for line in sys.stdin.buffer:
            message = json.loads(line)
            if actor is None:
                require(message[0] == "start", "start")
                actor, result = Later(message[1]), True
            else:
                try:
                    result = actor.rpc(message)
                except PermissionError:
                    actor.grants = actor.pending = actor.model = None
                    result = "denied"
            print(json.dumps(result, separators=(",", ":")), flush=True)
            if message[0] == "close":
                break
            del result, message, line
    finally:
        if actor:
            actor.gate.close()


if __name__ == "__main__":
    main()
