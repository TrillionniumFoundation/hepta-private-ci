"""Generate a scalar finite binary32 product in the v6 integer HIA instruction set."""

from pathlib import Path


def source():
    lines = [
        "hia-asm.v1 hepta.hia.program.v6 hcsn_reverse",
        "exports(mul_f32)",
        "fn mul_f32(a:u64,b:u64) -> (u64) effects(trap) entry(entry)",
        "block entry(a:u64,b:u64)",
    ]

    def emit(expr, ty="u64"):
        name = "v" + str(len(lines))
        lines.append(f"  {name}:{ty} = {expr}")
        return name

    literals = {}

    def ref(n):
        if isinstance(n, str):
            return n
        if n not in literals:
            literals[n] = emit('const() {"value":' + str(n) + "}")
        return literals[n]

    def op(kind, *args):
        return emit(
            f"{kind}(" + ",".join(ref(n) for n in args) + ")",
            "bool" if kind.startswith(("compare.", "bool.")) else "u64",
        )

    def add(a, b):
        return op("int.add.checked", a, b)

    def sub(a, b):
        return op("int.sub.checked", a, b)

    def shl(a, b):
        return op("int.shl.checked", a, b)

    def shr(a, b):
        return op("int.shr.checked", a, b)

    def lt(a, b):
        return op("compare.lt", a, b)

    def choose(cond, yes, no):
        return op("select", cond, yes, no)

    def mask(a, b):
        return op("bit.and", a, b)

    def unpack(bits):
        exp = mask(shr(bits, 23), 255)
        norm = lt(0, exp)
        e = add(32, choose(norm, exp, 1))
        m = add(mask(bits, 2**23 - 1), choose(norm, 2**23, 0))
        # Shift the leading one to bit 23. Even zero has a safe exponent path.
        for k in (16, 8, 4, 2, 1):
            delta = choose(lt(m, 2 ** (24 - k)), k, 0)
            m = shl(m, delta)
            e = sub(e, delta)
        return e, m

    sign = mask(op("bit.xor", "a", "b"), 2**31)
    a, m = unpack("a")
    b, n = unpack("b")
    product = op("int.mul.checked", m, n)
    carry = shr(product, 47)
    e = add(add(a, b), carry)
    low = lt(e, 192)
    extra = sub(192, choose(low, e, 192))
    shift = add(add(23, carry), extra)
    shift = choose(lt(shift, 49), shift, 49)
    value = shr(product, shift)
    # The LSB of the retained word resolves an exact halfway case to even.
    bias = add(sub(shl(1, sub(shift, 1)), 1), mask(value, 1))
    rounded = shr(add(product, bias), shift)
    prefix = shl(sub(choose(low, 192, e), 192), 23)
    absolute = add(prefix, rounded)
    normal = choose(lt(absolute, 0x7F800000), absolute, 0x7F800000)
    magnitude = choose(lt(0, product), normal, 0)

    # Exponent 255 and words outside 32 bits are outside the finite input contract.
    def valid(x):
        return op("bool.and", lt(x, 2**32), lt(mask(x, 2**31 - 1), 0x7F800000))

    one, two = valid("a"), valid("b")
    legal = emit(f"bool.and({one},{two})", "bool")
    result = op("bit.or", sign, magnitude)
    lines.extend(
        [
            f"  branch {legal} send({result}) invalid()",
            "block send(x:u64)",
            "  ret(x)",
            "block invalid()",
            "  trap bounds",
            "end",
        ]
    )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    Path(__file__).with_name("mul_f32.hepta").write_text(source())
