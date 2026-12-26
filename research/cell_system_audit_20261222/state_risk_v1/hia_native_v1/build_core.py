"""Build explicit checked HIA Core for the frozen Q24 state-risk primitives.

This generator emits HIA operations directly. It is not a source compiler or
an implementation of the arithmetic evaluated by the native qualifier.
"""
import json
from pathlib import Path

Q = 1 << 24


class Function:
    def __init__(self, name, names, bounds):
        self.name, self.names, self.bounds = name, names, bounds
        self.ops = []
        self.serial = 0
        self.params = [{"name": n, "type": "i64"} for n in names]

    def op(self, operation, *args, value=None, result_type="i64"):
        self.serial += 1
        name = "v" + str(self.serial)
        self.ops.append({"op": operation, "args": list(args),
                         "out": [{"name": name, "type": result_type}],
                         "attrs": {"value": value} if operation == "const" else {}})
        return name

    def constant(self, value):
        return self.op("const", value=value)

    def add(self, x, y):
        return self.op("int.add.checked", x, y)

    def sub(self, x, y):
        return self.op("int.sub.checked", x, y)

    def mul(self, x, y):
        return self.op("int.mul.checked", x, y)

    def div(self, x, y):
        return self.op("int.div.checked", x, y)

    def finish(self, answer):
        arithmetic = self.ops
        self.ops = []
        valid = None
        for name, (lower, upper) in zip(self.names, self.bounds):
            lo = self.op("compare.ge", name, self.constant(lower), result_type="bool")
            hi = self.op("compare.le", name, self.constant(upper), result_type="bool")
            within = self.op("bool.and", lo, hi, result_type="bool")
            valid = within if valid is None else self.op("bool.and", valid, within, result_type="bool")
        if "h" in self.names and "w" in self.names:
            simplex = self.op("compare.le", self.add("h", "w"), self.constant(Q), result_type="bool")
            valid = self.op("bool.and", valid, simplex, result_type="bool")
        # Block-local parameter names must be unique across the function.
        rename = {name: "b_" + name for name in self.names}
        for operation in arithmetic:
            operation["args"] = [rename.get(a, a) for a in operation["args"]]
        return {"name": self.name, "params": self.params, "returns": ["i64"],
                "effects": ["trap"], "entry": "entry", "blocks": [
                    {"id": "entry", "params": self.params, "ops": self.ops,
                     "term": {"op": "branch", "cond": valid,
                              "then": {"target": "calculate", "args": self.names},
                              "else": {"target": "invalid", "args": []}}},
                    {"id": "calculate", "params": [{"name": rename[n], "type": "i64"} for n in self.names],
                     "ops": arithmetic, "term": {"op": "ret", "values": [rename.get(answer, answer)]}},
                    {"id": "invalid", "params": [], "ops": [],
                     "term": {"op": "trap", "code": "bounds"}}]}


def valid_function():
    f = Function("moment_valid", ["v", "h", "w"], [(0, 2 * Q), (0, Q), (0, Q)])
    answer = f.add(f.div(f.mul("h", "v"), f.constant(Q)), "w")
    return f.finish(answer)


def moment_function(first, second):
    names = (["v"] if first else []) + ["moment", "h", "w", "code"]
    bounds = ([(0, 2 * Q)] if first else []) + [(0 if second else -2 * Q, 2 * Q), (0, Q), (0, Q), (-2048, 2048)]
    name = "moment_" + ("first_" if first else "latest_") + ("second" if second else "mean")
    f = Function(name, names, bounds)
    scale = f.constant(Q)
    payload = f.mul(f.mul("code", "code"), f.constant(4)) if second else f.mul("code", f.constant(8192))
    weight, retained = "w", "h"
    if first:
        weight = f.div(f.mul("w", f.sub(scale, "v")), scale)
        retained = f.add("h", "w")
    answer = f.div(f.add(f.mul(retained, "moment"), f.mul(weight, payload)), scale)
    return f.finish(answer)


def loss_function():
    names = ["v", "mean", "second", "code", "valid"]
    f = Function("slot_loss", names, [(0, 2 * Q), (-2 * Q, 2 * Q), (0, 2 * Q), (-2048, 2048), (0, 1)])
    scale, two = f.constant(Q), f.constant(2)
    x = f.mul("code", f.constant(8192))
    x2 = f.mul(f.mul("code", "code"), f.constant(4))
    mixed = f.div(f.mul(f.mul("valid", x), "mean"), scale)
    numeric = f.add(f.sub(f.mul("valid", x2), f.mul(two, mixed)), "second")
    validity = f.sub(f.add(f.mul("valid", scale), "v"), f.mul(f.mul(two, "valid"), "v"))
    return f.finish(f.add(numeric, validity))


def risk_function():
    f = Function("total_risk", ["first_loss", "latest_loss", "calls"], [(-16 * Q, 16 * Q), (-16 * Q, 16 * Q), (2, 5)])
    data = f.div(f.add("first_loss", "latest_loss"), f.constant(10))
    cost = f.div(f.mul(f.constant(167772), "calls"), f.constant(5))
    return f.finish(f.add(data, cost))


def select_function():
    f = Function("select_action", ["hold", "write", "reset"], [(-4 * Q, 4 * Q)] * 3)
    prefer_write = f.op("compare.lt", "write", "hold", result_type="bool")
    first_score = f.op("select", prefer_write, "write", "hold")
    first_action = f.op("select", prefer_write, f.constant(1), f.constant(0))
    prefer_reset = f.op("compare.lt", "reset", first_score, result_type="bool")
    answer = f.op("select", prefer_reset, f.constant(2), first_action)
    return f.finish(answer)


def program():
    functions = [valid_function()]
    functions.extend(moment_function(first, second) for first in (True, False) for second in (False, True))
    functions += [loss_function(), risk_function(), select_function()]
    return {"schema": "hepta.hia.program.v8", "module": "hepta_state_risk_q24_v1",
            "exports": [f["name"] for f in functions], "functions": functions}


if __name__ == "__main__":
    destination = Path(__file__).with_name('state_risk_q24.core.json')
    destination.write_text(json.dumps(program(), sort_keys=True, separators=(',', ':')) + '\n')
    print(destination)
