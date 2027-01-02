"""Source builder reused byte-for-byte from the qualified D5 generator class."""
import json

class Function:
    def __init__(self, name, params, returns, effects=("read", "write", "trap")):
        self.name, self.params, self.returns, self.effects = name, params, returns, effects
        self.lines, self.blocks, self.types, self.counter = [], [], {}, 0
        self.env = self.block("entry", params)

    def block(self, name, params):
        values = {key: name + "_" + key for key, _ in params}
        self.lines.append("block " + name + "(" + ",".join(values[k] + ":" + t for k, t in params) + ")")
        self.blocks.append({"name": name, "params": params, "ops": [], "term": None})
        self.local = set(values.values())
        for key, typ in params:
            self.types[values[key]] = typ
        self.env = values
        return values

    def op(self, opcode, args=(), typ=None, **attrs):
        if any(arg not in self.local for arg in args):
            raise ValueError((self.name, self.blocks[-1]["name"], "out-of-block reference", args))
        self.counter += 1
        name = "v" + str(self.counter)
        self.lines.append("  " + (name + ":" + typ if typ else "_") + " = " + opcode + "(" +
                          ",".join(args) + ")" +
                          (" " + json.dumps(attrs, separators=(",", ":")) if attrs else ""))
        self.blocks[-1]["ops"].append({"op": opcode, "args": list(args), "type": typ, "attrs": attrs})
        if typ:
            self.types[name] = typ
            self.local.add(name)
            return name

    def c(self, value, typ="u64"):
        return self.op("const", typ=typ, value=value)

    def calc(self, opcode, *args, typ="u64"):
        return self.op(opcode, args, typ)

    def add(self, a, b, typ="u64"):
        return self.calc("int.add.checked", a, b, typ=typ)

    def sub(self, a, b, typ="u64"):
        return self.calc("int.sub.checked", a, b, typ=typ)

    def mul(self, a, b, typ="u64"):
        return self.calc("int.mul.checked", a, b, typ=typ)

    def cast(self, value, typ):
        return self.op("int.cast", (value,), typ, mode="checked")

    def cmp(self, operation, a, b):
        return self.calc("compare." + operation, a, b, typ="bool")

    def both(self, *values):
        result = values[0]
        for value in values[1:]:
            result = self.calc("bool.and", result, value, typ="bool")
        return result

    def choose(self, condition, yes, no, typ="u64"):
        return self.op("select", (condition, yes, no), typ)

    def call(self, name, args, typ="u64"):
        return self.op("call", args, typ, function=name)

    def at(self, base, index=None):
        if type(base) is int:
            base = self.c(base, "usize")
        if index is not None:
            base = self.add(base, index, "usize")
        return self.mul(base, self.c(8, "usize"), "usize")

    def load(self, buf, offset):
        if type(offset) is int:
            offset = self.c(offset, "usize")
        return self.op("buffer.load.u64.le", (buf, offset), "u64")

    def store(self, buf, offset, value):
        if type(offset) is int:
            offset = self.c(offset, "usize")
        self.op("buffer.store.u64.le", (buf, offset, value))

    def jump(self, label, values=()):
        self.term("jump", [(label, list(values))])
        self.lines.append("  jump " + label + "(" + ",".join(values) + ")")

    def branch(self, condition, yes, yargs, no, nargs=()):
        if condition not in self.local or self.types[condition] != "bool":
            raise ValueError("nonlocal/nonbool branch")
        self.term("branch", [(yes, list(yargs)), (no, list(nargs))])
        self.lines.append("  branch " + condition + " " + yes + "(" + ",".join(yargs) +
                          ") " + no + "(" + ",".join(nargs) + ")")

    def term(self, kind, edges):
        if self.blocks[-1]["term"] is not None:
            raise ValueError("duplicate terminator")
        for _, args in edges:
            if any(arg not in self.local for arg in args):
                raise ValueError((self.name, "nonlocal edge", args))
        self.blocks[-1]["term"] = {"kind": kind, "edges": edges}

    def ret(self, *values):
        if [self.types[v] for v in values] != self.returns:
            raise ValueError((self.name, "return types"))
        self.term("ret", [("", list(values))])
        self.lines.append("  ret(" + ",".join(values) + ")")

    def guard(self, condition):
        saved = dict(self.env)
        label = "guard_" + str(self.counter)
        self.branch(condition, label, list(saved.values()), "bad")
        return self.block(label, [(key, self.types[value]) for key, value in saved.items()])

    def finish(self):
        labels = {b["name"]: b for b in self.blocks}
        if len(labels) != len(self.blocks):
            raise ValueError("duplicate block")
        for block in self.blocks:
            if block["term"] is None:
                raise ValueError("unterminated block")
            for target, args in block["term"]["edges"]:
                if target:
                    if target not in labels or [self.types[x] for x in args] != [t for _, t in labels[target]["params"]]:
                        raise ValueError((self.name, block["name"], target, "edge types"))
        head = ("fn " + self.name + "(" + ",".join("entry_" + k + ":" + t for k, t in self.params) +
                ") -> (" + ",".join(self.returns) + ") effects(" + ",".join(self.effects) + ") entry(entry)")
        return head + "\n" + "\n".join(self.lines) + "\nend\n"
