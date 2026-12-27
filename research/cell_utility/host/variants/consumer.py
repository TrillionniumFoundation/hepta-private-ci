"""One cooperating consumer. It receives no archive path or reference target."""
import json
import sys
from .access import Gate
from .contract import BUDGETS, METHODS
from .model import Model
from stream_owner import require


class Client:
    def __init__(self, path):
        self.gate = Gate(path)
        self.model = self.pending = self.grants = None
        self.version = 0

    def rpc(self, msg):
        op, *args = msg
        if op == "close":
            self.model = self.pending = self.grants = None
            return True
        if op == "fit":
            grants, tables = args
            self.gate.check(grants)
            require(self.pending is None and set(tables) == (set(grants) & {"G", "C"}), "support")
            self.version += 1
            self.grants = grants
            self.model = Model(tables)
            return self.version
        require(self.model is not None and args[0] == self.version, "stale")
        self.gate.check(self.grants)
        if op == "quote":
            require(not self.pending, "overlap")
            _, method, limit, fields = args
            require(method in METHODS and limit in BUDGETS, "menu")
            scores, selected = self.model.order(method, fields, limit)
            self.pending = method, fields, scores, selected
            return [scores, selected]
        require(op == "final" and self.pending is not None, "no order")
        method, fields, scores, selected = self.pending
        options = args[1]
        want = [i for pid in selected for i, x in enumerate(fields) if x[0] == pid]
        require([index for index, _ in options] == want, "correspondence")
        result = self.model.finish(method, fields, scores, options)
        self.pending = None
        self.gate.check(self.grants)
        return result


def run():
    service = None
    try:
        for row in sys.stdin.buffer:
            msg = json.loads(row)
            if service is None:
                require(msg[0] == "start", "start")
                service = Client(msg[1])
                out = True
            else:
                try:
                    out = service.rpc(msg)
                except PermissionError:
                    service.model = service.pending = service.grants = None
                    out = "denied"
            print(json.dumps(out, separators=(",", ":")), flush=True)
            if msg[0] == "close":
                break
            del row, msg, out
    finally:
        if service:
            service.gate.close()


if __name__ == "__main__":
    run()
