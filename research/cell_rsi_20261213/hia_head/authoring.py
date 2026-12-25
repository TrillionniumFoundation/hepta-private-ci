"""Authoring-only emitter for the finite Q24 HIA arithmetic kernel."""
from pathlib import Path


class Function:
    def __init__(self, name, parameters, result="u64"):
        self.name, self.result, self.next = name, result, 0
        self.lines, self.vars = [], {}
        self.block("start", parameters)
        self.parameters = self.lines[0][len("block start("):-1]

    def block(self, name, parameters=()):
        self.vars = {}
        args = []
        for local, kind in parameters:
            reg = f"v{self.next}"
            self.next += 1
            self.vars[local] = reg
            args.append(f"{reg}:{kind}")
        self.lines.append(f"block {name}({','.join(args)})")

    def op(self, name, kind, opcode, args=(), metadata=""):
        reg = f"v{self.next}"
        self.next += 1
        values = ','.join(self.vars[a] for a in args)
        self.lines.append(f"  {reg}:{kind} = {opcode}({values}){metadata}")
        self.vars[name] = reg

    def const(self, name, value, kind="u64"):
        self.op(name, kind, "const", metadata=' {"value":' + str(value) + '}')

    def call(self, name, kind, target, *args):
        self.op(name, kind, "call", args, ' {"function":"' + target + '"}')

    def cast(self, name, kind, source):
        self.op(name, kind, "int.cast", [source], ' {"mode":"wrap"}')

    def jump(self, name, *args):
        self.lines.append(f"  jump {name}({','.join(self.vars[a] for a in args)})")

    def branch(self, condition, yes, no):
        def target(t):
            return f"{t[0]}({','.join(self.vars[a] for a in t[1:])})"
        self.lines.append(f"  branch {self.vars[condition]} {target(yes)} {target(no)}")

    def ret(self, value):
        self.lines.append(f"  ret({self.vars[value]})")

    def source(self):
        return (f"fn {self.name}({self.parameters}) -> ({self.result}) "
                "effects(read,write,trap) entry(start)\n" + '\n'.join(self.lines) + "\nend\n")


def p(names, kinds):
    return list(zip(names.split(), kinds.split()))
