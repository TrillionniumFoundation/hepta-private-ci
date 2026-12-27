"""No message bodies, targets or archive paths here. Deferred reads require a prior decision."""
from stream_owner import require
import json
import sys

from ..whole.policy import pick
from ..whole.worker import Recipient


class Shift(Recipient):
    def transition(self, command, *data):
        if command == "screen":
            route, arm, cell = data
            require(route in ("L", "W", "A"), "route")
            action = super().transition("screen", arm, cell)
            self.early = route != "L" and action.endswith("1")
            if self.early:
                self.phase = "arrive"
            return [action, self.early]
        if self.early:
            if command == "skip":
                require(self.phase == "arrive", "decision closed")
                self.phase, self.action = "idle", None
                return []
            if command == "products":
                require(self.phase == "arrive", "wait not started")
                self.phase = "read"
                return super().transition(command, *data)
            require(command == "view" and self.phase == "decide", "no second wait")
            rows, options = data[0]
            require([i for i, _ in options] == self.roster
                    and [p for p, _ in rows] == [p for p, _ in self.rows], "scope")
            result = pick(self.action[0], rows, options)
            self.phase, self.action = "idle", None
            self.rows = self.roster = None
            return result
        return super().transition(command, *data)


if __name__ == "__main__":
    child = None
    try:
        for line in sys.stdin.buffer:
            msg = json.loads(line)
            if child is None:
                require(msg[0] == "start", "start")
                child, reply = Shift(msg[1]), True
            else:
                try:
                    reply = child.rpc(msg)
                except PermissionError:
                    child.drop()
                    reply = "denied"
            print(json.dumps(reply, separators=(",", ":")), flush=True)
            if msg[0] == "close":
                break
            del reply, msg, line
    finally:
        if child:
            child.gate.close()
