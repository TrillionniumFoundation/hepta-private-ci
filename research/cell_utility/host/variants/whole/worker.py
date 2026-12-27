"""One strictly ordered interaction per labeled counterfactual."""
import json
import sys

from stream_owner import require
from ..access import PRESENT
from .approval import Waiting
from .policy import ARMS, choose, pick, select


class Recipient:
    def __init__(self, path):
        self.gate = Waiting(path)
        self.version = 0
        self.drop()

    def drop(self):
        self.phase, self.fit, self.grants = "off", None, None
        self.rows = self.roster = self.action = None

    def rpc(self, request):
        command, *args = request
        if command == "close":
            self.drop()
            return True
        if command == "fit":
            require(self.phase in ("off", "idle"), "busy")
            grants, table = args
            self.gate.check_wait(grants, PRESENT)
            require(set(table) == {"G", "C"} and set(grants) == {"G", "C", PRESENT}, "sources")
            require(all(len(block) == 8 and all(len(v) == len(ARMS) for v in block)
                        for block in table.values()), "layout")
            self.fit, self.grants, self.phase = table, grants, "idle"
            self.version += 1
            return self.version
        require(self.phase != "off" and args[0] == self.version, "fit version")
        self.gate.check_wait(self.grants, PRESENT)
        result = self.transition(command, *args[1:])
        self.gate.check_wait(self.grants, PRESENT)
        return result

    def transition(self, command, *data):
        if command == "screen":
            require(self.phase == "idle", "offer pending")
            self.action = choose(self.fit, *data)
            if self.action != "N":
                self.phase = "read"
            return self.action
        if command == "products":
            require(self.phase == "read", "before screening")
            self.rows = data[0]
            slots = select(self.action, self.rows)
            self.roster = [i for slot in slots for i, (p, _) in enumerate(self.rows) if p == slot]
            self.phase = "decide"
            return slots
        require(command == "view" and self.phase in ("decide", "waiting"), "state")
        [view] = data
        if view is None:
            require(self.phase == "waiting", "absent prefix")
            result = []
        else:
            rows, options = view
            require([i for i, _ in options] == self.roster, "scope")
            sizes = [len(x) for _, x in options]
            if self.phase == "decide":
                require(self.rows == rows, "initial state changed")
                if self.action[-1] == "1" and any(sizes):
                    self.sizes = sizes
                    self.phase = "waiting"
                    return "ask"
            else:
                require(self.sizes == sizes and [p for p, _ in rows] == [p for p, _ in self.rows],
                        "new inventory")
            result = pick(self.action[0], rows, options)
        self.rows = self.roster = self.action = None
        self.phase = "idle"
        return result


if __name__ == "__main__":
    child = None
    try:
        for line in sys.stdin.buffer:
            msg = json.loads(line)
            if child is None:
                require(msg[0] == "start", "start")
                child, reply = Recipient(msg[1]), True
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
