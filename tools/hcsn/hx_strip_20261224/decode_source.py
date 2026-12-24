"""Generate a fixed 16-byte / eight-sign HIA integer demodulator."""

from pathlib import Path


def program():
    body = [
        "hia-asm.v1 hepta.hia.program.v6 hcsn_memory",
        "exports(walsh16)",
        "fn walsh16(a:u64,b:u64) -> (u64) effects(trap) entry(entry)",
        "block entry(a:u64,b:u64)",
    ]

    def emit(s):
        name = "v" + str(len(body))
        body.append(f"  {name}:u64 = {s}")
        return name

    def const(value):
        return emit('const() {"value":' + str(value) + "}")

    def op(k, x, y):
        return emit(f"int.{k}.checked({x},{y})")

    def total(words):
        y = words[0]
        for x in words[1:]:
            y = op("add", y, x)
        return y

    byte = const(8)
    one = const(1)
    two = const(2)
    bias = const(2048)
    shift = const(11)
    values = []
    for x in ("a", "b"):
        for _ in range(7):
            next_word = op("shr", x, byte)
            values.append(op("sub", x, op("shl", next_word, byte)))
            x = next_word
        values.append(x)
    result = None
    for j in range(8, 0, -1):
        pos = [v for i, v in enumerate(values) if (i & j).bit_count() % 2 == 0]
        neg = [v for i, v in enumerate(values) if (i & j).bit_count() % 2]
        diff = op("sub", total([bias] + neg), total(pos))
        code = op("add", op("shr", diff, shift), op("shr", op("sub", diff, one), shift))
        result = code if result is None else op("add", op("shl", result, two), code)
    body.extend([f"  ret({result})", "end"])
    return "\n".join(body) + "\n"


if __name__ == "__main__":
    Path(__file__).with_name("walsh.hepta").write_text(program())
