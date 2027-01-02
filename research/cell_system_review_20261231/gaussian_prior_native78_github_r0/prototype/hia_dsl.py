"""Small text emitter. It is not an official HIA parser or verifier."""

import json


class Function:
    def __init__(self, name, arguments, result, effects="read,write,trap"):
        self.lines = [
            f"fn {name}({self.arguments('entry', arguments)}) -> ({result}) "
            f"effects({effects}) entry(entry)"
        ]
        self.counter = 0
        self.context = {}
        self.block("entry", arguments)

    @staticmethod
    def arguments(prefix, arguments):
        return ",".join(f"{prefix}_{key}:{kind}" for key, kind in arguments)

    def block(self, name, arguments=()):
        self.lines.append(f"block {name}({self.arguments(name, arguments)})")
        self.context = {key: f"{name}_{key}" for key, _ in arguments}
        return self.context

    def op(self, kind, operation, *arguments, annotation=None):
        self.counter += 1
        name = f"v{self.counter}" if kind else "_"
        suffix = "" if annotation is None else " " + json.dumps(
            annotation, separators=(",", ":")
        )
        typed = f"{name}:{kind}" if kind else name
        self.lines.append(f"  {typed} = {operation}({','.join(arguments)}){suffix}")
        return name

    def constant(self, value, kind="u64"):
        return self.op(kind, "const", annotation={"value": value})

    def offset(self, value):
        return self.constant(value, "usize")

    def load(self, buffer, offset):
        return self.op("u64", "buffer.load.u64.le", buffer, self.offset(offset))

    def store(self, buffer, offset, value):
        self.op(None, "buffer.store.u64.le", buffer, self.offset(offset), value)

    def call(self, kind, name, *arguments):
        return self.op(kind, "call", *arguments, annotation={"function": name})

    def compare(self, relation, left, right):
        return self.op("bool", f"compare.{relation}", left, right)

    def all(self, *values):
        if not values:
            return self.constant(True, "bool")
        result = values[0]
        for value in values[1:]:
            result = self.op("bool", "bool.and", result, value)
        return result

    def within(self, value, lower, upper):
        return self.all(
            self.compare("ge", value, self.constant(lower)),
            self.compare("le", value, self.constant(upper)),
        )

    def jump(self, label, *arguments):
        self.lines.append(f"  jump {label}({','.join(arguments)})")

    def branch(self, condition, yes, yes_arguments, no, no_arguments=()):
        self.lines.append(
            f"  branch {condition} {yes}({','.join(yes_arguments)}) "
            f"{no}({','.join(no_arguments)})"
        )

    def ret(self, *arguments):
        self.lines.append(f"  ret({','.join(arguments)})")

    def finish(self):
        return "\n".join(self.lines + ["end"]) + "\n"


def copied_owner(function, source, source_offset, size):
    length = function.offset(size)
    owner = function.op("buffer", "buffer.new", length)
    mutable = function.op("mutbuf", "borrow.mut", owner)
    function.call(
        None, "gp_copy_words", source, mutable,
        function.offset(source_offset), function.offset(0),
        function.offset(size // 8),
    )
    readable = function.op("readbuf", "borrow.read", mutable)
    return owner, mutable, readable


def close_owner(function, owner, mutable, readable=None):
    if readable is not None:
        function.op(None, "loan.end", readable)
    function.op(None, "loan.end", mutable)
    function.op(None, "owner.drop", owner)
