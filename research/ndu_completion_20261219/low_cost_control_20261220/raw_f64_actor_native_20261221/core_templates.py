"""Core construction only: whole-vector validation precedes any output store."""
ARMS = ("confidence", "state", "blind")
SCALES = (20, 24)
WIDTH, INPUT_BYTES = 96, 768
MAGNITUDE = (1 << 63) - 1
EXPONENT = 0x7FF0000000000000
ONE_BITS = 0x3FF0000000000000
LIMIT_BITS = 0x4090000000000000


def require(condition, message):
    if not condition:
        raise ValueError(message)


def values(pairs):
    return [{"name": name, "type": kind} for name, kind in pairs]


def block(name, params, ops, term):
    return dict(id=name, params=values(params), ops=ops, term=term)


def jump(target, *args):
    return dict(op="jump", target=target, args=list(args))


def branch(condition, yes, no):
    return dict(op="branch", cond=condition,
                then=dict(target=yes[0], args=list(yes[1:])),
                **{"else": dict(target=no[0], args=list(no[1:]))})


def ret(value):
    return dict(op="ret", values=[value])


def function(name, params, returns, effects, blocks):
    return dict(name=name, params=values(params), returns=returns,
                effects=effects, entry="entry", blocks=blocks)


class Ops:
    def __init__(self, prefix):
        self.prefix, self.ops, self.serial = prefix, [], 0

    def emit(self, opcode, args, kind, **attrs):
        name = self.prefix + str(self.serial)
        self.serial += 1
        self.ops.append(dict(op=opcode, args=list(args), out=values([(name, kind)]), attrs=attrs))
        return name

    def constant(self, kind, value):
        return self.emit("const", [], kind, value=value)

    def load(self, source, index):
        offset = self.constant("usize", index * 8)
        return self.emit("buffer.load.u64.le", [source, offset], "u64")

    def store(self, destination, index, value):
        bits = self.emit("int.cast", [value], "u64", mode="wrap")
        offset = self.constant("usize", index * 8)
        self.ops.append(dict(op="buffer.store.u64.le", args=[destination, offset, bits], out=[], attrs={}))


def _discrete(ops, source, indices, relation):
    mask, zero, one = (ops.constant("u64", v) for v in (MAGNITUDE, 0, 1))
    one_bits = ops.constant("u64", ONE_BITS)
    valid, count = ops.constant("bool", True), zero
    for index in indices:
        raw = ops.load(source, index)
        magnitude = ops.emit("bit.and", [raw, mask], "u64")
        is_zero = ops.emit("compare.eq", [magnitude, zero], "bool")
        is_one = ops.emit("compare.eq", [raw, one_bits], "bool")
        discrete = ops.emit("bool.or", [is_zero, is_one], "bool")
        valid = ops.emit("bool.and", [valid, discrete], "bool")
        increment = ops.emit("select", [is_one, one, zero], "u64")
        count = ops.emit("int.add.checked", [count, increment], "u64")
    count_ok = ops.emit("compare." + relation, [count, one], "bool")
    return ops.emit("bool.and", [valid, count_ok], "bool")


def validation_blocks(arm, output_bytes):
    """Private immutable input is read in ordered passes; reject 10..16, no stores."""
    require(arm in ARMS and type(output_bytes) is int and output_bytes in (24, 768), "Raw ABI domain")
    blocks = []
    for label, prefix, source, destination, which, expected, target, status in (
        ("entry", "in", "source", "destination", "source", INPUT_BYTES, "output", 10),
        ("output", "out", "os", "od", "od", output_bytes, "finite", 11),
    ):
        ops = Ops(prefix)
        length = ops.emit("buffer.len", [which], "usize")
        valid = ops.emit("compare.eq", [length, ops.constant("usize", expected)], "bool")
        blocks.append(block(label, [(source, "readbuf"), (destination, "mutbuf")], ops.ops,
                            branch(valid, (target, source, destination), ("reject_" + str(status),))))
    ops = Ops("fi")
    mask, valid = ops.constant("u64", EXPONENT), ops.constant("bool", True)
    for index in range(WIDTH):
        exponent = ops.emit("bit.and", [ops.load("fs", index), mask], "u64")
        finite = ops.emit("compare.ne", [exponent, mask], "bool")
        valid = ops.emit("bool.and", [valid, finite], "bool")
    blocks.append(block("finite", [("fs", "readbuf"), ("fd", "mutbuf")], ops.ops,
                        branch(valid, ("continuous", "fs", "fd"), ("reject_12",))))
    ops = Ops("do")
    mask, zero, one = (ops.constant("u64", v) for v in (MAGNITUDE, 0, ONE_BITS))
    valid = ops.constant("bool", True)
    for index in range(WIDTH):
        if index == 92:
            continue
        raw = ops.load("ds", index)
        magnitude = ops.emit("bit.and", [raw, mask], "u64")
        is_zero = ops.emit("compare.eq", [magnitude, zero], "bool")
        hidden = (arm == "blind" and index < 90) or (arm != "confidence" and index >= 93)
        if hidden:
            allowed = is_zero
        else:
            allowed = ops.emit("compare.le", [magnitude, one], "bool")
            if index >= 16:
                nonnegative = ops.emit("compare.eq", [raw, magnitude], "bool")
                sign_ok = ops.emit("bool.or", [nonnegative, is_zero], "bool")
                allowed = ops.emit("bool.and", [allowed, sign_ok], "bool")
        valid = ops.emit("bool.and", [valid, allowed], "bool")
    blocks.append(block("continuous", [("ds", "readbuf"), ("dd", "mutbuf")], ops.ops,
                        branch(valid, ("used", "ds", "dd"), ("reject_13",))))
    ops = Ops("us")
    valid = _discrete(ops, "usrc", (90, 91), "le")
    blocks.append(block("used", [("usrc", "readbuf"), ("udst", "mutbuf")], ops.ops,
                        branch(valid, ("onehot", "usrc", "udst"), ("reject_14",))))
    ops = Ops("oh")
    term = jump("remaining", "ts", "td")
    if arm != "blind":
        valid = _discrete(ops, "ts", range(16, 26), "eq")
        term = branch(valid, ("remaining", "ts", "td"), ("reject_15",))
    blocks.append(block("onehot", [("ts", "readbuf"), ("td", "mutbuf")], ops.ops, term))
    ops = Ops("re")
    magnitude = ops.emit("bit.and", [ops.load("rs", 92), ops.constant("u64", MAGNITUDE)], "u64")
    valid = ops.emit("compare.le", [magnitude, ops.constant("u64", LIMIT_BITS)], "bool")
    blocks.append(block("remaining", [("rs", "readbuf"), ("rd", "mutbuf")], ops.ops,
                        branch(valid, ("compute", "rs", "rd"), ("reject_16",))))
    for status in range(10, 17):
        if arm == "blind" and status == 15:
            continue
        ops = Ops("err" + str(status) + "_")
        result = ops.constant("u32", status)
        blocks.append(block("reject_" + str(status), [], ops.ops, ret(result)))
    return blocks
