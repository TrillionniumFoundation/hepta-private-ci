"""Explicit acyclic Core builder reused verbatim from the qualified F64 primitives."""
import json

class Core:
    def __init__(self, name, params):
        self.name, self.params, self.ops, self.cache = name, params, [], {}

    def op(self, opcode, typ, *args, **attrs):
        name = "v" + str(len(self.ops))
        self.ops.append({"op": opcode, "args": list(args), "out": [{"name": name, "type": typ}], "attrs": attrs})
        return name

    def constant(self, value, typ="u32"):
        key = typ, value
        if key not in self.cache:
            self.cache[key] = self.op("const", typ, value=value)
        return self.cache[key]

    def compare(self, which, a, b):
        return self.op("compare." + which, "bool", a, b)

    def any(self, *values):
        result = values[0]
        for value in values[1:]:
            result = self.op("bool.or", "bool", result, value)
        return result

    def mask(self, failures):
        zero = self.constant(0)
        parts = [self.op("select", "u32", fail, self.constant(bit), zero) for bit, fail in failures]
        result = parts[0]
        for part in parts[1:]:
            result = self.op("bit.or", "u32", result, part)
        return result

    def finish(self, result):
        params = [{"name": name, "type": "u32"} for name in self.params]
        function = {"name": self.name, "params": params, "returns": ["u32"], "effects": [], "entry": "entry",
                    "blocks": [{"id": "entry", "params": params, "ops": self.ops, "term": {"op": "ret", "values": [result]}}]}
        program = {"schema": "hepta.hia.program.v8", "module": self.name, "exports": [self.name], "functions": [function]}
        assert len(self.ops) <= 64 and len(params) == 6
        signature = ",".join(name + ":u32" for name in self.params)
        lines = ["hia-asm.v1 hepta.hia.program.v8 " + self.name, "exports(" + self.name + ")",
                 "fn " + self.name + "(" + signature + ") -> (u32) effects() entry(entry)", "block entry(" + signature + ")"]
        for op in self.ops:
            out = op["out"][0]
            line = "  " + out["name"] + ":" + out["type"] + " = " + op["op"] + "(" + ",".join(op["args"]) + ")"
            if op["attrs"]:
                line += " " + json.dumps(op["attrs"], separators=(",", ":"))
            lines.append(line)
        lines += ["  ret(" + result + ")", "end", ""]
        return program, "\n".join(lines)

